#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""run.py DATA RIFTGREP OUT.json [--rounds N] [--only WORKLOAD,..] [--seconds N] [--cold] [--label TEXT]

Times whole commands, from the start of a process to its end. Each workload first has every tool's output compared with the
right one (see verify_outputs.py), and a tool that differs isn't timed. Then all tools run in turn, in a new random order in each
round, so that a slow phase of the machine hits all of them. A run that ends with another status than the one that was checked,
or prints other lines, or a message, is an error. If a workload couldn't be measured for RiftGrep, this ends with status 1.

Output goes to a file in memory (/dev/shm), and not to /dev/null: GNU grep and ugrep recognize that, and stop at the first
match, which would make them look very fast. Memory is measured in runs of its own, under GNU time, since a process that Python
starts begins its life with Python's memory on its account.
"""
import argparse, hashlib, json, os, pathlib, platform, random, shlex, shutil, statistics, subprocess, sys, time

# A pipeline's status says little, so the loops look at both programs' ones. grep's is 1 if a file has no match.
CHECKED = 'case "${PIPESTATUS[*]}" in "0 0"|"0 1") ;; *) exit 9;; esac'

# Name: (folder, pattern, options that all tools know, what it shows)
WORKLOADS = {
    "small-sparse": ("small", "NEEDLE_7f3a", "", "thousands of small files, few matches"),
    "small-none": ("small", "NOT_THERE_AT_ALL", "", "thousands of small files, no match"),
    "rotated-sparse": ("rotated", "NEEDLE_7f3a", "", "32 rotated logs, few matches"),
    "rotated-count": ("rotated", "ERROR", "-c", "32 rotated logs, count of 1 in 100 lines"),
    "large-none": ("large", "NOT_THERE_AT_ALL", "", "one large log, no match"),
    "large-sparse": ("large", "NEEDLE_7f3a", "", "one large log, few matches"),
    "large-dense": ("large", "request", "", "one large log, every line matches"),
    "large-numbers": ("large", "ERROR", "-n", "one large log, line numbers"),
    "large-nocase": ("large", "upstream TIMEOUT", "-i", "one large log, ignoring case"),
    "large-fast-sparse": ("large-fast", "NEEDLE_7f3a", "", "one large log compressed with level 1"),
    "mixed-sparse": ("mixed", "NEEDLE_7f3a", "", "8 compressed and 8 plain logs"),
    "plain-sparse": ("plain", "NEEDLE_7f3a", "", "one large log that isn't compressed"),
    "long-lines": ("long-lines", '"level":"ERROR"', "-c", "lines of 1 MB"),
    "utf8": ("utf8", "şifre güncellendi", "-c", "Turkish and Chinese text"),
    "nasa": ("nasa", "shuttle/missions/sts-71", "-c", "NASA's web server log of July 1995"),
    "wikipedia": ("wikipedia", "İstanbul", "", "an hour of Wikipedia's page views"),
    "github": ("github", "segmentation fault", "-c", "an hour of GitHub's public events, in JSON"),
}


def tools(riftgrep, cores):
    """Name: (threads, command with {o} options, {p} pattern, {f} files and {n} files for a process, the program that it needs)."""
    each = "for f in {f}; do %s \"$f\" | grep -F {o} --label=\"$f\" -H -e {p}; " + CHECKED + "; done"
    several = f"printf '%s\\0' {{f}} | xargs -0 -P {cores} -n {{n}} "
    r = shlex.quote(riftgrep)
    return {
        "riftgrep -j1": (1, f"{r} -F -H {{o}} -j1 -e {{p}} {{f}}", riftgrep),
        f"riftgrep -j{cores}": (cores, f"{r} -F -H {{o}} -j{cores} -e {{p}} {{f}}", riftgrep),
        "zgrep": (1, "zgrep -F -H {o} -e {p} {f}", "zgrep"),
        "gzip | grep": (1, each % "gzip -dcf", "gzip"),
        "igzip | grep": (1, each % "igzip -dc", "igzip"),
        f"xargs -P{cores} zgrep": (cores, several + "zgrep -F -H {o} -e {p}", "zgrep"),
        f"xargs -P{cores} igzip | grep":
            (cores, several + "bash -c 'for f; do igzip -dc \"$f\" | grep -F {o} --label=\"$f\" -H -e \"$0\"; "
             + CHECKED.replace("'", "") + "; done' {p}", "igzip"),
        f"rapidgzip -P{cores} | grep": (cores, each % f"rapidgzip -dc -P {cores}", "rapidgzip"),
        "rg -z -j1": (1, "rg -z -F -H --no-heading --no-ignore -N {o} -j1 -e {p} {f}", "rg"),
        f"rg -z -j{cores}": (cores, f"rg -z -F -H --no-heading --no-ignore -N {{o}} -j{cores} -e {{p}} {{f}}", "rg"),
        "ugrep -z -J1": (1, "ugrep -z -F -H {o} -J1 -e {p} {f}", "ugrep"),
        f"ugrep -z -J{cores}": (cores, f"ugrep -z -F -H {{o}} -J{cores} -e {{p}} {{f}}", "ugrep"),
        # What one would use for text that isn't compressed.
        "grep": (1, "grep -F -H {o} -e {p} {f}", "grep"),
        "rg": (1, "rg -F -H --no-heading --no-ignore -N {o} -j1 -e {p} {f}", "rg"),
        "ugrep": (1, "ugrep -F -H {o} -J1 -e {p} {f}", "ugrep"),
    }


def load(data):
    """The data's manifest, after a look at whether the files are still those that it names."""
    manifest = json.loads((data / "manifest.json").read_text())
    for path, it in manifest["files"].items():
        if hashlib.sha256((data / path).read_bytes()).hexdigest() != it["sha256"]:
            raise SystemExit(f"{path} isn't the file that the manifest names")
    return manifest


def files_of(manifest, folder):
    return sorted(path for path in manifest["files"] if path.startswith(folder + "/"))


def share_of(files):
    """How many files xargs gives a process: few enough for all to end at about the same time, and enough for few processes."""
    return max(1, len(files) // (8 * os.cpu_count()))


def command_for(template, workload, files, shown=False):
    """The command, or None if it makes no sense. `shown` leaves out the names of the files."""
    folder, pattern, options, _ = WORKLOADS[workload]
    if folder in ("mixed", "plain") and ("igzip" in template or "rapidgzip" in template):
        return None
    if "xargs" in template and len(files) == 1:
        return None
    if folder != "plain" and template.startswith(("grep ", "rg -F", "ugrep -F")):
        return None
    return template.replace("{n}", str(share_of(files))).replace("{o}", options).replace("{p}", shlex.quote(pattern)).replace("{f}", "FILES" if shown else " ".join(map(shlex.quote, files)))


OUTPUT = f"/dev/shm/benchmark-output-{os.getpid()}"


def script_of(command):
    return ["bash", "-c", command if command.startswith(("for ", "printf ")) else "exec " + command]


def once(command, data):
    """Seconds, seconds of all its processors, its status, and how many bytes of messages it wrote. Its output is in OUTPUT."""
    with open(OUTPUT, "wb") as output, open(OUTPUT + ".messages", "wb") as messages:
        start = time.perf_counter()
        child = subprocess.Popen(script_of(command), cwd=data, stdout=output, stderr=messages)
        _, status, usage = os.wait4(child.pid, 0)
        seconds = time.perf_counter() - start
    child.returncode = os.waitstatus_to_exitcode(status)
    return seconds, usage.ru_utime + usage.ru_stime, child.returncode, os.path.getsize(OUTPUT + ".messages")


class Printed:
    """What the run that was checked printed. Some tools print files in another order each time, so then the sorted lines count."""

    def __init__(self):
        self.bytes, self.raw, self.lines = os.path.getsize(OUTPUT), self.hash(), self.digest()

    @staticmethod
    def hash():
        with open(OUTPUT, "rb") as file:
            return hashlib.file_digest(file, "sha256").hexdigest()

    @staticmethod
    def digest():
        from verify_outputs import digest
        return digest(pathlib.Path(OUTPUT).read_bytes().split(b"\n"))

    def again(self):
        """Whether OUTPUT has the same lines now."""
        return os.path.getsize(OUTPUT) == self.bytes and (self.hash() == self.raw or self.digest() == self.lines)


def check(name, command, data, files, options, right):
    """What is wrong with a tool's status, output or messages, or None, and the status and output of the run that this is about."""
    from verify_outputs import right_status, trouble
    lines, matched = right
    ended = once(command, data)[2]
    status = right_status(command, matched, share_of(files))
    why = trouble(name, ended, pathlib.Path(OUTPUT).read_bytes(), pathlib.Path(OUTPUT + ".messages").read_bytes(), status, files, options, lines)
    return why, status, None if why else Printed()


def same_again(workload, name, run, checked):
    """Ends it all if a run, given by its status and bytes of messages, isn't like the one that was checked."""
    _, status, printed = checked
    if tuple(run) != (status, 0) or not printed.again():
        raise SystemExit(f"{workload}: {name} ended with {run[0]}, {run[1]} bytes of messages and {os.path.getsize(OUTPUT)} of output, "
                         f"or with other lines, and not like the run that was checked: {status} and {printed.bytes}")


def clean_up():
    for end in ("", ".messages", ".time"):
        pathlib.Path(OUTPUT + end).unlink(missing_ok=True)


def timed(command):
    """The command under GNU time. A shell that ran before the program would count with its own memory, so it is there only for a pipeline."""
    timer = ["/usr/bin/time", "-f", "%M", "-o", OUTPUT + ".time"]
    return [*timer, *script_of(command)] if " | " in command else ["bash", "-c", f"exec {shlex.join(timer)} {command}"]


def largest_process(workload, name, command, data, checked):
    """KiB of its largest process, the most of three runs."""
    most = 0
    for _ in range(3):
        with open(OUTPUT, "wb") as output, open(OUTPUT + ".messages", "wb") as messages:
            run = subprocess.run(timed(command), cwd=data, stdout=output, stderr=messages)
        same_again(workload, name, (run.returncode, os.path.getsize(OUTPUT + ".messages")), checked)
        most = max(most, int(open(OUTPUT + ".time").read().split()[-1]))
    return most


def least_memory():
    """KiB of a program that only loads the C library, and of a shell that runs a pipeline of such, to compare with."""
    found = {}
    for name, command in {"program": "true", "pipeline": "true | true"}.items():
        subprocess.run(timed(command), check=True)
        found[name] = int(open(OUTPUT + ".time").read().split()[-1])
    return found


def first_line(command):
    try:
        return subprocess.run(command, shell=True, capture_output=True, text=True).stdout.splitlines()[0]
    except IndexError:
        return "unknown"


def machine():
    info = dict(line.split(":", 1) for line in open("/proc/cpuinfo") if ":" in line)
    info = {key.strip(): value.strip() for key, value in info.items()}
    memory = int(open("/proc/meminfo").readline().split()[1])
    return {"cpu": info.get("model name"), "processors": os.cpu_count(), "memory_mib": memory >> 10, "kernel": platform.release(),
            "system": first_line("grep PRETTY_NAME /etc/os-release | cut -d'\"' -f2"),
            "versions": {name: first_line(name + " --version") for name in ["grep", "gzip", "rg", "ugrep", "igzip", "rapidgzip", "bash", "python3"]
                         if shutil.which(name)}}


def main():
    from verify_outputs import expected
    parser = argparse.ArgumentParser(); parser.add_argument("data", type=pathlib.Path); parser.add_argument("riftgrep")
    parser.add_argument("out", type=pathlib.Path); parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--only", default=""); parser.add_argument("--seconds", type=float, default=0)
    parser.add_argument("--cold", action="store_true", help="drop the page cache before each run; needs sudo")
    parser.add_argument("--label", default="")
    options = parser.parse_args()
    cores = os.cpu_count()
    riftgrep = str(pathlib.Path(options.riftgrep).resolve())
    available = {name: it for name, it in tools(riftgrep, cores).items() if shutil.which(it[2])}
    manifest = load(options.data)
    chosen = [it for it in WORKLOADS if files_of(manifest, WORKLOADS[it][0]) and (not options.only or it in options.only.split(","))]
    result = {"label": options.label, "machine": machine(), "riftgrep": first_line(shlex.quote(riftgrep) + " --version"),
              "riftgrep_sha256": hashlib.sha256(pathlib.Path(riftgrep).read_bytes()).hexdigest(),
              "cache": "cold" if options.cold else "warm", "load_before": os.getloadavg(), "least_process_kib": least_memory(),
              "data": {**{key: value for key, value in manifest.items() if key != "files"},
                       "manifest_sha256": hashlib.sha256((options.data / "manifest.json").read_bytes()).hexdigest()}, "workloads": {}}
    rng, incomplete = random.Random(1), False
    for workload in chosen:
        folder, pattern, extra, what = WORKLOADS[workload]
        files = files_of(manifest, folder)
        about = [manifest["files"][path] for path in files]
        commands = {name: command_for(it[1], workload, files) for name, it in available.items()}
        commands = {name: it for name, it in commands.items() if it}
        right = expected(options.data, files, pattern, extra)
        checked = {name: check(name, it, options.data, files, extra, right) for name, it in commands.items()}
        wrong = {name: it[0] for name, it in checked.items() if it[0]}
        incomplete |= any(name.startswith("riftgrep") for name in wrong)
        # All files together have one checksum here, and a file on its own has the one of its contents too.
        entry = {"what": what, "files": len(files), "bytes": sum(it["bytes"] for it in about), "contents": sum(it["contents"] for it in about),
                 "sha256": hashlib.sha256("".join(it["sha256"] for it in about).encode()).hexdigest() if len(files) > 1 else about[0]["sha256"],
                 **({"contents_sha256": about[0]["contents_sha256"]} if len(files) == 1 else {}),
                 "lines": len(right[0]), "excluded": wrong, "tools": {}}
        del right
        runs = {name: [] for name in commands if name not in wrong}
        start, rounds = time.time(), 0
        while rounds < options.rounds and (rounds < 3 or not options.seconds or time.time() - start < options.seconds):
            for name in rng.sample(sorted(runs), len(runs)):
                if options.cold:
                    subprocess.run("sync; echo 3 | sudo tee /proc/sys/vm/drop_caches", shell=True, check=True, stdout=subprocess.DEVNULL)
                runs[name].append(once(commands[name], options.data))
                same_again(workload, name, runs[name][-1][2:], checked[name])
            rounds += 1
        for name, samples in runs.items():
            walls = [it[0] for it in samples]
            middle = statistics.median(walls)
            entry["tools"][name] = {
                "threads": available[name][0], "command": command_for(available[name][1], workload, files, shown=True),
                "status": checked[name][1], "output_bytes": checked[name][2].bytes, "wall": walls, "cpu_all": [it[1] for it in samples], "median": middle, "least": min(walls),
                "mad": statistics.median(abs(it - middle) for it in walls), "cpu": statistics.median(it[1] for it in samples),
                "largest_process_kib": largest_process(workload, name, commands[name], options.data, checked[name]), "contents_mb_per_s": entry["contents"] / 1e6 / middle}
        result["workloads"][workload] = entry
        print(f"\n{workload}: {entry['what']} ({entry['files']} files, {entry['contents'] / 1e6:.0f} MB, {rounds} rounds)")
        for name, it in sorted(entry["tools"].items(), key=lambda pair: pair[1]["median"]):
            print(f"  {name:16} {it['median'] * 1000:9.1f} ms ±{it['mad'] * 1000:6.1f}  cpu {it['cpu'] * 1000:9.1f} ms "
                  f"{it['largest_process_kib'] / 1024:7.1f} MiB {it['contents_mb_per_s']:7.0f} MB/s")
        for name, reason in wrong.items():
            print(f"  {name:16} not timed: {reason}")
        sys.stdout.flush()
    result["load_after"] = os.getloadavg()
    clean_up()
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(json.dumps(result, indent=1) + "\n")
    sys.exit(incomplete)


if __name__ == "__main__":
    main()

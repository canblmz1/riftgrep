#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""verify_outputs.py DATA RIFTGREP: whether every tool prints what it should for each workload of run.py.

What it should print is worked out here from the files' contents, with Python's zlib and nothing of the tools. Only the order of
the lines is left open, since not every tool keeps the order of files.
"""
import gzip, hashlib, json, os, pathlib, shutil, subprocess, sys

# A pipeline of grep and a loop ends with the status of the last grep, and xargs with 123 if any process had another than 0.
GOOD = {0, 1, 123}


def digest(lines):
    return hashlib.sha256(b"\n".join(sorted(lines))).hexdigest()


def selected(contents, pattern, folds):
    """The numbers and places of the lines with a match."""
    subject = contents.lower() if folds else contents
    at, counted, number = 0, 0, 1
    while (place := subject.find(pattern, at)) >= 0:
        start = contents.rfind(b"\n", 0, place) + 1
        end = contents.find(b"\n", place)
        end = len(contents) if end < 0 else end
        number += contents.count(b"\n", counted, start)
        counted = start
        yield number, start, end
        at = end + 1


def expected(data, files, pattern, options):
    """The lines that a tool should print."""
    pattern, lines = pattern.encode(), []
    folds, counts, numbers = (it in options.split() for it in ("-i", "-c", "-n"))
    for path in files:
        contents = (data / path).read_bytes()
        contents = gzip.decompress(contents) if path.endswith(".gz") else contents
        name, found = path.encode() + b":", selected(contents, pattern.lower() if folds else pattern, folds)
        if counts:
            lines.append(name + b"%d" % sum(1 for _ in found))
        else:
            lines += [name + (b"%d:" % number if numbers else b"") + contents[start:end] for number, start, end in found]
    return lines


def trouble(name, command, data, files, options, lines):
    """Why a tool's run isn't as it should be, or None."""
    run = subprocess.run(["bash", "-c", command], cwd=data, capture_output=True)
    if run.returncode not in GOOD or run.stderr:
        return f"It ended with status {run.returncode} and said: {run.stderr[:200].decode(errors='replace').strip()}"
    got = run.stdout.split(b"\n")[:-1]
    if "-c" in options.split() and name.startswith("rg"):
        # ripgrep doesn't print counts of 0.
        named = {it.rpartition(b":")[0] for it in got}
        got += [path.encode() + b":0" for path in files if path.encode() not in named]
    if digest(got) != digest(lines):
        return f"It printed {len(got)} lines where {len(lines)} are right, or other ones."
    return None


def main():
    from run import WORKLOADS, command_for, files_of, load, tools
    data, riftgrep = pathlib.Path(sys.argv[1]), str(pathlib.Path(sys.argv[2]).resolve())
    manifest, failed = load(data), False
    for workload, (folder, pattern, options, _) in WORKLOADS.items():
        files = files_of(manifest, folder)
        if not files:
            continue
        lines, wrong = expected(data, files, pattern, options), {}
        for name, it in tools(riftgrep, os.cpu_count()).items():
            command = command_for(it[1], workload, files) if shutil.which(it[2]) else None
            if command and (why := trouble(name, command, data, files, options, lines)):
                wrong[name] = why
        print(f"{workload}: {len(lines)} lines, " + ("all right" if not wrong else "; ".join(f"{name}: {why}" for name, why in wrong.items())))
        failed |= any(name.startswith("riftgrep") for name in wrong)
    sys.exit(failed)


if __name__ == "__main__":
    main()

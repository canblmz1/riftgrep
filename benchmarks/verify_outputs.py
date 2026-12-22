#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""verify_outputs.py DATA RIFTGREP: whether all tools print the same for each workload of run.py.

What counts is the set of printed lines with their file names. Their order may differ, since not every tool keeps the
order of files. Counts of 0 are left out, as ripgrep doesn't print them.
"""
import collections, hashlib, os, pathlib, shutil, subprocess, sys


def summary(command, data):
    run = subprocess.run(["bash", "-c", command], cwd=data, capture_output=True)
    is_count = " -c " in command
    lines = sorted(it for it in run.stdout.split(b"\n") if it and not (is_count and it.endswith(b":0")))
    return hashlib.sha256(b"\n".join(lines)).hexdigest(), len(lines), run.stderr[:200].decode(errors="replace")


def differences(commands, data):
    """The tools whose output isn't what most of them print, with a reason."""
    results = {name: summary(command, data) for name, command in commands.items()}
    usual = collections.Counter(it[0] for it in results.values()).most_common(1)[0][0]
    lines = next(it[1] for it in results.values() if it[0] == usual)
    return {name: f"{it[1]} lines where most tools print {lines}, or other ones. {it[2]}".strip()
            for name, it in results.items() if it[0] != usual}


def main():
    from run import WORKLOADS, command_for, tools
    data, riftgrep = pathlib.Path(sys.argv[1]), str(pathlib.Path(sys.argv[2]).resolve())
    failed = False
    for workload, (folder, *_) in WORKLOADS.items():
        if not (data / folder).exists():
            continue
        commands = {name: command_for(it[1], workload, data) for name, it in tools(riftgrep, os.cpu_count()).items() if shutil.which(it[2])}
        wrong = differences({name: it for name, it in commands.items() if it}, data)
        print(f"{workload}: " + ("all agree" if not wrong else "; ".join(f"{name}: {why}" for name, why in wrong.items())))
        failed |= any(name.startswith("riftgrep") for name in wrong)
    sys.exit(failed)


if __name__ == "__main__":
    main()

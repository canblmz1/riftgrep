#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""compare_builds.py DATA NAME=BINARY.. [--rounds N]

Compares builds of RiftGrep with each other: another compiler, or the same code without its run-time checks. All builds run on one
thread, in turn and in a new random order in each round. Prints a table of medians, with the first build as the measure.
"""
import argparse, pathlib, random, statistics, subprocess, time

WORKLOADS = {
    "large": ("large", ["-c", "NEEDLE_7f3a"]),
    "large, every line": ("large", ["request"]),
    "large, no case": ("large", ["-i", "upstream TIMEOUT"]),
    "large, level 1": ("large-fast", ["-c", "NEEDLE_7f3a"]),
    "plain": ("plain", ["-c", "NEEDLE_7f3a"]),
}
parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("data", type=pathlib.Path)
parser.add_argument("builds", nargs="+", metavar="NAME=BINARY")
parser.add_argument("--rounds", type=int, default=15)
arguments = parser.parse_args()
builds = [it.split("=", 1) for it in arguments.builds]
print("| Workload | " + " | ".join(name for name, _ in builds) + " |\n|" + "---|" * (len(builds) + 1))
for title, (folder, options) in WORKLOADS.items():
    files = sorted(str(it) for it in (arguments.data / folder).iterdir())
    times, outputs = {name: [] for name, _ in builds}, set()
    for _ in range(arguments.rounds + 1):  # The first round only warms up.
        for name, binary in random.sample(builds, len(builds)):
            with open("/dev/shm/compare-output", "w+b") as output:
                start = time.perf_counter()
                subprocess.run([binary, "-j1", *options, *files], stdout=output, check=True)
                times[name].append(time.perf_counter() - start)
                outputs.add((output.seek(0), output.read())[1])
    if len(outputs) != 1:
        raise SystemExit(f"{title}: the builds print different things")
    medians = {name: statistics.median(it[1:]) for name, it in times.items()}
    first = medians[builds[0][0]]
    print(f"| {title} | " + " | ".join(f"{1000 * it:.1f} ms ({it / first:.2f})" for it in medians.values()) + " |", flush=True)

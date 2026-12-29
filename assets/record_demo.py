#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""record_demo.py DATA OUT.cast: records the README's demo, with riftgrep and zgrep in PATH.

DATA is a folder that benchmarks/generate_datasets.py wrote. The commands really run, and their output and the time that
passes are as they were. Only the typing is made up. The GIF comes from https://github.com/asciinema/agg:

    agg --theme github-dark --font-family "Cascadia Mono" --font-size 18 --idle-time-limit 60 --last-frame-duration 5 demo.cast demo.gif

Without --idle-time-limit, agg cuts waits of more than 5 seconds short.
"""
import json, os, subprocess, sys, time

COMMANDS = [
    "ls logs/*/*.gz | wc -l",
    "time zgrep NEEDLE_7f3a logs/*/*.gz | wc -l",
    "time riftgrep NEEDLE_7f3a logs | wc -l",
    "riftgrep NEEDLE_7f3a logs | head -n 3",
]


def main():
    data, out = sys.argv[1:]
    link = os.path.join(data, "logs")
    if not os.path.exists(link):
        os.symlink("small", link)
    events, clock = [], 0.5

    def put(text, wait):
        nonlocal clock
        events.append([round(clock, 3), "o", text.replace("\n", "\r\n")])
        clock += wait

    environment = os.environ | {"TIMEFORMAT": "%3R seconds"}
    # Once without recording, so that no tool has to wait for the disk.
    for command in COMMANDS:
        subprocess.run(["bash", "-c", command], cwd=data, env=environment, capture_output=True, check=True)
    for command in COMMANDS:
        put("\x1b[1;32m$\x1b[0m ", 0.5)
        for letter in command:
            put(letter, 0.035)
        put("\n", 0)
        start = time.monotonic()
        done = subprocess.run(["bash", "-c", command], cwd=data, env=environment, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, check=True)
        clock += time.monotonic() - start
        put(done.stdout + "\n", 1.4)
    with open(out, "w", encoding="utf-8", newline="\n") as file:
        for line in [{"version": 2, "width": 92, "height": 20, "title": "riftgrep 0.1.0"}, *events]:
            file.write(json.dumps(line) + "\n")


if __name__ == "__main__":
    main()

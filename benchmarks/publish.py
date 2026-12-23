#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""publish.py: writes what the documents show of the results in benchmarks/results: tables, charts and machines.

It fills the part of README.md and BENCHMARKS.md between <!-- results --> and <!-- /results -->, so that no number there is typed by hand.
Each machine has a file NAME-warm.json and may have a NAME-cold.json. The README shows the first one.
"""
import contextlib, io, json, pathlib, re, sys

import report

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "benchmarks" / "results"
CHARTS = ROOT / "benchmarks" / "charts"
SHOWN = ["small-sparse", "rotated-sparse", "large-sparse", "plain-sparse"]
# The bars of the small files are hard to see beside those of tools that take a hundred times as long.
IN_README = SHOWN[1:]


def fill(path, text):
    old = path.read_text(encoding="utf-8")
    new, count = re.subn(r"(?s)(<!-- results -->\n).*(<!-- /results -->)", lambda it: it[1] + text + it[2], old)
    if count != 1:
        raise SystemExit(f"{path} has no place for the results")
    path.write_text(new, encoding="utf-8", newline="\n")


def picture(name, folder):
    return (f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="{folder}/{name}-dark.svg">\n'
            f'  <img src="{folder}/{name}-light.svg" alt="Median times of the fastest configuration of each tool" width="776">\n</picture>\n\n')


def about(result):
    machine = result["machine"]
    return f"{machine['cpu']}, {machine['processors']} threads, {machine['memory_mib'] / 1024:.0f} GiB, {machine['system']}"


def versions(result):
    known = {name: re.search(r"\d+(\.\d+)+", text) for name, text in result["machine"]["versions"].items()}
    return ", ".join(f"{name} {found[0]}" for name, found in known.items() if found and name not in ("bash", "python3"))


def main():
    names = sorted(path.name.removesuffix("-warm.json") for path in RESULTS.glob("*-warm.json"))
    if len(sys.argv) > 1:
        names.sort(key=lambda it: it != sys.argv[1])
    CHARTS.mkdir(exist_ok=True)
    whole = ""
    workloads = {it for name in names for it in json.loads((RESULTS / f"{name}-warm.json").read_text(encoding="utf-8"))["workloads"]}
    for number, name in enumerate(names):
        warm = json.loads((RESULTS / f"{name}-warm.json").read_text(encoding="utf-8"))
        for theme in report.THEMES:
            for file, shown in ((name, SHOWN), *([("readme", IN_README)] if number == 0 else [])):
                (CHARTS / f"{file}-{theme}.svg").write_text(report.chart(warm, shown, theme, True), encoding="utf-8", newline="\n")
        if number == 0:
            fill(ROOT / "README.md", picture("readme", "benchmarks/charts") + report.summary(warm, SHOWN) + "\n"
                 f"Medians of {len(next(iter(warm['workloads']['small-sparse']['tools'].values()))['wall'])} runs of the whole command, each tool with its fastest number "
                 f"of threads, files in the page cache. {about(warm)}. Versions: {versions(warm)}.\n\n"
                 f"[BENCHMARKS.md](BENCHMARKS.md) has all {len(workloads)} workloads on {len(names)} machines, and what these numbers can't say.\n")
        whole += f"## {about(warm)}\n\n{picture(name, 'benchmarks/charts')}### Files in the page cache\n\n{report.summary(warm, list(warm['workloads']))}\n"
        files = [f"{name}-warm"]
        cold = RESULTS / f"{name}-cold.json"
        if cold.exists():
            files.append(f"{name}-cold")
            result = json.loads(cold.read_text(encoding="utf-8"))
            whole += f"### Files read from the disk\n\n{report.summary(result, list(result['workloads']))}\n"
        for file in files:
            text = io.StringIO()
            with contextlib.redirect_stdout(text):
                sys.argv = ["report.py", str(RESULTS / f"{file}.json")]
                report.main()
            (RESULTS / f"{file}.md").write_text(f"# {file}\n\nMade from [{file}.json]({file}.json) by `benchmarks/publish.py`.\n\n{text.getvalue()}", encoding="utf-8", newline="\n")
        whole += "All tools, with their spread, processor time and memory: " + " and ".join(f"[{it}](benchmarks/results/{it}.md)" for it in files)
        whole += ". The raw data is beside them. Versions: " + versions(warm) + ".\n\n"
    fill(ROOT / "BENCHMARKS.md", whole.rstrip("\n") + "\n")


if __name__ == "__main__":
    main()

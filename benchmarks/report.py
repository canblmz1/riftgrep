#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""report.py RESULT.json [--summary] [--charts FOLDER] [--workloads A,B,..] [--best]: a result of run.py in Markdown, and its charts.

Every number in a table or a chart comes from the file. Nothing is typed by hand.
"""
import argparse, json, pathlib, re
from xml.sax.saxutils import escape

STYLE = """
    text {{ font: 13px system-ui, -apple-system, 'Segoe UI', sans-serif; fill: {quiet} }}
    .title {{ font-size: 15px; font-weight: 600; fill: {ink} }} .name, .value {{ fill: {ink} }}
    .value {{ font-variant-numeric: tabular-nums }} .ours {{ fill: {ours} }} .other {{ fill: {other} }} .base {{ stroke: {base} }}
    .strong {{ font-weight: 600 }}"""
# GitHub picks the file for its theme with <picture>. A media query inside an SVG would follow the system's instead.
THEMES = {
    "light": {"quiet": "#666666", "ink": "#191919", "ours": "#257de0", "other": "#a3a3a3", "base": "#c2c2c2"},
    "dark": {"quiet": "#9c9c9c", "ink": "#efefef", "ours": "#338ced", "other": "#6b6b6b", "base": "#474747"},
}


def duration(seconds):
    return f"{seconds:.2f} s" if seconds >= 1 else f"{seconds * 1000:.0f} ms" if seconds >= 0.1 else f"{seconds * 1000:.1f} ms"


def workers(tool, threads):
    """How many of a tool's threads and processes can be busy at the same time: those that it was told to use, and what comes with each."""
    if tool.startswith("rapidgzip"):
        return f"{threads} + 1"
    if "|" in tool or "zgrep" in tool or tool.startswith("rg -z"):
        return "1 + 1" if threads == 1 else f"{threads} × (1 + 1)"
    return str(threads)


def ranked(entry):
    return sorted(entry["tools"].items(), key=lambda pair: pair[1]["median"])


def table(name, entry):
    ours = {it["threads"]: it["median"] for tool, it in entry["tools"].items() if tool.startswith("riftgrep")}
    lines = [f"### `{name}`: {entry['what']}", "",
             f"{entry['files']} file{'s' * (entry['files'] != 1)}, {entry['bytes'] / 1e6:.1f} MB on disk, {entry['contents'] / 1e6:.0f} MB of text.", "",
             "| Tool | Can be busy at once | Median | ± MAD | Processor time | Largest process | Text per second | Time relative to riftgrep with the same `-j` |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for tool, it in ranked(entry):
        ratio = it["median"] / ours[it["threads"]] if it["threads"] in ours else None
        cells = [tool.replace("|", "\\|"), workers(tool, it["threads"]), duration(it["median"]), duration(it["mad"]), duration(it["cpu"]),
                 f"{it['largest_process_kib'] / 1024:.1f} MiB", f"{it['contents_mb_per_s']:,.0f} MB",
                 "" if ratio is None or tool.startswith("riftgrep") else f"{ratio:.2f}"]
        mark = "**" if tool.startswith("riftgrep") else ""
        lines.append("| " + " | ".join(f"{mark}{cell}{mark}" if cell != "" else "" for cell in cells) + " |")
    for tool, reason in entry["excluded"].items():
        lines.append(f"\nNot timed: {tool}. {reason}")
    return "\n".join(lines) + "\n"


def fastest(rows):
    """Each tool's fastest number of threads."""
    seen = set()
    return [(tool, it) for tool, it in rows if not ((name := re.sub(r" -[jJP]\s?\d+", "", tool)) in seen or seen.add(name))]


def summary(result, names):
    """One line for each workload: RiftGrep, the fastest of all others, and zgrep, each with its fastest number of threads."""
    lines = ["| Workload | RiftGrep | Fastest other tool | RiftGrep's speed relative to it | Fastest zgrep |", "|---|---:|---:|---:|---:|"]
    for name in names:
        entry = result["workloads"][name]
        rows = ranked(entry)
        ours = next(it["median"] for tool, it in rows if tool.startswith("riftgrep"))
        other, best = next((tool, it["median"]) for tool, it in rows if not tool.startswith("riftgrep"))
        zgrep = next((duration(it["median"]) for tool, it in rows if "zgrep" in tool), "")
        lines.append(f"| {entry['what'][0].upper() + entry['what'][1:]} | {duration(ours)} | `{other.replace('|', chr(92) + '|')}`: {duration(best)} | {best / ours:.2f}× | {zgrep} |")
    return "\n".join(lines) + "\n"


def chart(result, names, theme, best):
    """One panel for each workload, with its own scale from 0. Shorter is better."""
    row, left, width, right = 24, 176, 776, 74
    parts, y = [], 24
    for name in names:
        entry = result["workloads"][name]
        rows = fastest(ranked(entry)) if best else ranked(entry)
        longest = rows[-1][1]["median"]
        parts.append(f'<text class="title" x="0" y="{y}">{escape(entry["what"][0].upper() + entry["what"][1:])}</text>')
        y += 14
        top = y
        for tool, it in rows:
            ours = tool.startswith("riftgrep")
            size = max(4, it["median"] / longest * (width - left - right))
            parts.append(f'<text class="name{" strong" * ours}" x="{left - 10}" y="{y + 16}" text-anchor="end">{escape(tool)}</text>')
            parts.append(f'<path class="{"ours" if ours else "other"}" d="M{left} {y + 4}h{size - 4:.1f}a4 4 0 0 1 4 4v8a4 4 0 0 1 -4 4H{left}z"/>')
            parts.append(f'<text class="value{" strong" * ours}" x="{left + size + 8:.1f}" y="{y + 16}">{duration(it["median"])}</text>')
            y += row
        parts.append(f'<path class="base" d="M{left} {top}V{y}"/>')
        y += 38
    machine = result["machine"]
    notes = [f"Median time of the whole command, {result['cache']} cache, {machine['cpu']}, {machine['processors']} threads.",
             "Each tool with its fastest number of threads. " * best + "Shorter is better."]
    for note in notes:
        parts.append(f'<text x="0" y="{y - 8}">{escape(note)}</text>')
        y += 18
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {y}" width="{width}" height="{y}" role="img">\n'
            f"  <title>{escape(" ".join(notes))}</title>\n  <style>{STYLE.format(**THEMES[theme])}\n  </style>\n  " + "\n  ".join(parts) + "\n</svg>\n")


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("result", type=pathlib.Path)
    parser.add_argument("--charts", type=pathlib.Path); parser.add_argument("--workloads", default="small-sparse,rotated-sparse,large-sparse,large-dense")
    parser.add_argument("--summary", action="store_true", help="only one table, with a line for each workload")
    parser.add_argument("--best", action="store_true", help="in charts, show each tool only with its fastest number of threads")
    options = parser.parse_args()
    result = json.loads(options.result.read_text())
    machine = result["machine"]
    if options.summary:
        return print(summary(result, options.workloads.split(",") if options.workloads != "all" else list(result["workloads"])))
    print(f"- **Machine:** {machine['cpu']}, {machine['processors']} threads, {machine['memory_mib'] / 1024:.1f} GiB, {machine['system']}, Linux {machine['kernel']}")
    print("- **Versions:** " + result["riftgrep"] + "; " + "; ".join(machine["versions"].values()))
    print(f"- **Cache:** {result['cache']}. **Load before and after:** {result['load_before'][0]:.2f}, {result['load_after'][0]:.2f}")
    least = {name: f"{kib / 1024:.1f} MiB" for name, kib in result["least_process_kib"].items()}
    print(f"- **Memory:** `true`, which does nothing but load the C library, has {least['program']} here. For a pipeline, the shell that runs it counts too, with at least {least['pipeline']}.")
    print(f"- **Data:** seed {result['data']['seed']}, scale {result['data']['scale']}, zlib {result['data']['zlib']}\n")
    for name, entry in result["workloads"].items():
        print(table(name, entry))
    names = [it for it in options.workloads.split(",") if it in result["workloads"]]
    if options.charts and names:
        options.charts.mkdir(parents=True, exist_ok=True)
        for theme in THEMES:
            drawing = chart(result, names, theme, options.best)
            (options.charts / f"{options.result.stem}{'-best' * options.best}-{theme}.svg").write_text(drawing, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""check_results.py RIFTGREP: whether the published results are of this program, and have a time of it for each workload."""
import hashlib, json, pathlib, sys

from run import WORKLOADS

program = hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest()
problems, measured = [], set()
for path in sorted((pathlib.Path(__file__).parent / "results").glob("*.json")):
    result = json.loads(path.read_text(encoding="utf-8"))
    if result.get("riftgrep_sha256") != program:
        problems.append(f"{path.name} is about {result.get('riftgrep_sha256')}, and not {program}")
    for name, entry in result["workloads"].items():
        times = [it["wall"] for tool, it in entry["tools"].items() if tool.startswith("riftgrep")]
        if len(times) != 2 or not all(times) or any(tool.startswith("riftgrep") for tool in entry["excluded"]):
            problems.append(f"{path.name} has no complete measurement of {name}")
        measured |= {name} if result["cache"] == "warm" else set()
if missing := set(WORKLOADS) - measured - {"nasa"}:  # NASA's log is on a host that doesn't always answer.
    problems.append(f"no result for {', '.join(sorted(missing))}")
print("\n".join(problems) or f"The results are of {program}")
sys.exit(bool(problems))

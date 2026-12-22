#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""What riftgrep should print and return, written for clarity and with nothing in common with its code."""
import json


def lines_of(contents):
    lines = contents.split(b"\n")
    return lines[:-1] if lines[-1] == b"" else lines


def places(line, patterns, folds):
    """Where the matches in a line are, without overlaps. The first pattern wins at each place."""
    subject = line.lower() if folds else line
    found, at = [], 0
    while at <= len(line):
        best = None
        for pattern in patterns:
            place = subject.find(pattern.lower() if folds else pattern, at)
            if place >= 0 and (best is None or place < best[0]):
                best = (place, len(pattern))
        if best is None:
            break
        found.append((best[0], best[0] + best[1]))
        at = best[0] + max(best[1], 1)
    return found


def data(value):
    try:
        return {"text": value.decode("utf-8")}
    except UnicodeDecodeError:
        import base64
        return {"bytes": base64.b64encode(value).decode()}


class Case:
    """One run: `files` has (name, contents or None if it can't be read, whether it ends in an error)."""

    def __init__(self, files, patterns, flags=(), most=None, names=None):
        self.files, self.patterns, self.flags, self.most, self.names = files, patterns, set(flags), most, names

    def expected(self):
        flags, output, matched, failed = self.flags, [], False, False
        json_total = {"searches": 0, "searches_with_match": 0, "bytes_searched": 0, "bytes_printed": None, "matched_lines": 0, "matches": 0}
        if (self.most == 0 or "-v" in flags and b"" in self.patterns and "--json" not in flags) and "-L" not in flags:
            return b"", 1
        for name, contents, is_bad in self.files:
            failed |= is_bad
            if contents is None:
                continue
            chosen, offset = [], 0
            for number, line in enumerate(lines_of(contents), 1):
                found = places(line, self.patterns, "-i" in flags)
                if bool(found) != ("-v" in flags):
                    chosen.append((number, offset, line, found))
                offset += len(line) + 1
            if self.most is not None:
                chosen = chosen[:self.most]
            matched |= bool(chosen)
            shows_name = self.names if self.names is not None else len(self.files) > 1
            zero = b"\0" if "-Z" in flags else None
            prefix = name + (zero or b":") if shows_name else b""
            if "-q" in flags:
                continue
            if "--json" in flags:
                output.append(self.json(name, contents, chosen, json_total))
            elif "-l" in flags or "-L" in flags:
                if bool(chosen) == ("-l" in flags):
                    output.append(name + (zero or b"\n"))
            elif "-c" in flags:
                output.append(prefix + b"%d\n" % len(chosen))
            else:
                for number, _, line, _ in chosen:
                    output.append(prefix + (b"%d:" % number if "-n" in flags else b"") + line + b"\n")
        if "--json" in flags and "-q" not in flags:
            output.append(json.dumps({"type": "summary", "data": {"stats": json_total}}).encode() + b"\n")
        status = 0 if matched and "-q" in flags else 2 if failed else 0 if matched else 1
        return b"".join(output), status

    def json(self, name, contents, chosen, totals):
        # After the last line that -m allows, the rest isn't searched.
        searched = len(contents)
        if self.most is not None and len(chosen) == self.most:
            _, offset, line, _ = chosen[-1]
            searched = min(offset + len(line) + 1, len(contents))
        totals["searches"] += 1
        totals["bytes_searched"] += searched
        if not chosen:
            return b""
        path = data(name)
        events, total = [{"type": "begin", "data": {"path": path}}], 0
        for number, offset, line, found in chosen:
            whole = line + (b"\n" if offset + len(line) < len(contents) else b"")
            # An empty match counts only before the line's end, newline included, and not right after another match.
            found = [(a, b) for i, (a, b) in enumerate(found) if a < b or a < len(whole) and (i == 0 or found[i - 1][1] != a)]
            total += len(found)
            events.append({"type": "match", "data": {
                "path": path, "lines": data(whole), "line_number": number, "absolute_offset": offset,
                "submatches": [{"match": data(line[a:b]), "start": a, "end": b} for a, b in found]}})
        events.append({"type": "end", "data": {"path": path, "binary_offset": None, "stats": {
            "searches": 1, "searches_with_match": 1, "bytes_searched": searched, "bytes_printed": None, "matched_lines": len(chosen), "matches": total}}})
        totals["searches_with_match"] += 1
        totals["matched_lines"] += len(chosen)
        totals["matches"] += total
        return b"".join(json.dumps(event).encode() + b"\n" for event in events)


def same(got, want, flags):
    """Two spellings of the same JSON are equal. `bytes_printed` depends on the spelling, so it has to be what `got` has."""
    if "--json" not in flags or "-q" in flags:
        return got == want
    try:
        events, wanted = ([json.loads(line) for line in it.splitlines()] for it in (got, want))
        file = total = 0
        for line, other in zip(got.splitlines(), wanted):
            if other["type"] in ("begin", "match"):
                file += len(line) + 1
            elif other["type"] == "end":
                other["data"]["stats"]["bytes_printed"] = file
                total, file = total + file, 0
            else:
                other["data"]["stats"]["bytes_printed"] = total
        return events == wanted
    except (ValueError, KeyError):
        return False

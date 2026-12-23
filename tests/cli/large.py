#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""large.py BINARY: searches texts of more than 4 GiB, where a place or a length no longer fits into 32 bits.

gzip stores a text's length modulo 2^32, so the length has to be compared modulo 2^32 too. If there is a /usr/bin/time, this
also checks that no search takes more than 16 MiB of memory. Then it searches lines of nearly 1 GiB, and one that is longer.
"""
import json, os, pathlib, subprocess, sys, tempfile, zlib
from concurrent.futures import ThreadPoolExecutor

LINE = b"2026-12-22T00:00:00Z INFO request served in 12 ms, all is well here\n"
LAST = b"2026-12-22T00:00:01Z ERROR the last line, past 4 GiB\n"
BLOCK = LINE * ((1 << 24) // len(LINE))
BLOCKS = (9 << 29) // len(BLOCK) + 1
LINES = BLOCKS * (len(BLOCK) // len(LINE)) + 1
START = BLOCKS * len(BLOCK)
MOST_KIB = 16 << 10
TIME = pathlib.Path("/usr/bin/time")


def long_lines(binary, folder):
    """Lines may be up to 1 GiB long, wherever they start. The files have holes, so they take no space."""
    failures = 0
    for name, lengths, status in (("fits", (600, 500, 700, 700), 0), ("too-long", (600, 1100, 10), 2)):
        with open(folder / name, "wb") as file:
            for length in lengths:
                file.seek((length << 20) - 1, os.SEEK_CUR)
                file.write(b"\n")
        run = subprocess.run([binary, "-c", "-a", "", name], cwd=folder, capture_output=True)
        # Of a line that is too long, the start is searched, as of a damaged file.
        right = b"%d\n" % (len(lengths) if status == 0 else 2)
        if (run.returncode, run.stdout) != (status, right) or (b"longer than 1 GiB" in run.stderr) != (status == 2):
            failures += 1
            print(f"FAILED: lines of {lengths} MiB: status {run.returncode}, {run.stdout!r}, {run.stderr[-300:]!r}")
    return failures


def main():
    binary = str(pathlib.Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory() as name:
        folder = pathlib.Path(name)
        packer = zlib.compressobj(1, zlib.DEFLATED, 31)
        with open(folder / "big.gz", "wb") as file:
            for _ in range(BLOCKS):
                file.write(packer.compress(BLOCK))
            file.write(packer.compress(LAST) + packer.flush())
        good = (folder / "big.gz").read_bytes()
        for path, place in (("length.gz", -1), ("checksum.gz", -5)):
            damaged = bytearray(good)
            damaged[place] ^= 1
            (folder / path).write_bytes(damaged)

        def search(case, words, stdin):
            """The run, and its memory in KiB."""
            source = open(folder / stdin, "rb") if stdin else subprocess.DEVNULL
            note = folder / f"{case}.time"
            # Python can't measure this itself, since its children start with its own memory.
            timed = [TIME, "-f", "%M", "-o", note] if TIME.exists() else []
            run = subprocess.run([*timed, binary, *words], cwd=folder, stdin=source, capture_output=True)
            return run, int(note.read_text().split()[-1]) if timed else 0

        def number(run):
            return run.returncode == 0 and run.stdout == b"%d:" % LINES + LAST and not run.stderr

        def offset(run):
            lines = [json.loads(line) for line in run.stdout.splitlines()]
            return (run.returncode == 0 and lines[1]["data"]["absolute_offset"] == START
                    and lines[-1]["data"]["stats"]["bytes_searched"] == START + len(LAST))

        def refused(run):
            return run.returncode == 2 and run.stdout == b"1\n" and b"doesn't match" in run.stderr

        cases = {
            "line number": (("-n", "ERROR", "big.gz"), None, number),
            "count": (("-c", "INFO", "big.gz"), None, lambda run: run.stdout == b"%d\n" % (LINES - 1)),
            "standard input": (("-n", "ERROR"), "big.gz", number),
            "JSON": (("--json", "ERROR", "big.gz"), None, offset),
            "wrong length": (("-c", "ERROR", "length.gz"), None, refused),
            "wrong checksum": (("-c", "ERROR", "checksum.gz"), None, refused),
        }
        failures = peak = 0
        with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
            runs = {case: pool.submit(search, case, words, stdin) for case, (words, stdin, _) in cases.items()}
            for case, future in runs.items():
                run, memory = future.result()
                peak = max(peak, memory)
                if not cases[case][2](run) or memory > MOST_KIB:
                    failures += 1
                    print(f"FAILED: {case}: status {run.returncode}, {memory} KiB, {run.stdout[-300:]!r}, {run.stderr[-300:]!r}")
        if os.name != "nt" and os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") > 3 << 30:
            failures += long_lines(binary, folder)
        print(f"{len(cases) - failures} of {len(cases)} right, with {START + len(LAST):,} bytes each and at most {peak or '?'} KiB of memory")
        return failures


if __name__ == "__main__":
    sys.exit(main() != 0)

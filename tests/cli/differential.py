#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""differential.py BINARY [--seed N] [--rounds N] [--jobs N] [--zgrep | --rg]

Runs riftgrep on random gzip and plain files with random options, and compares its output and status with
model.py's. With --zgrep, it also compares those that zgrep supports with zgrep. With --rg, all runs print JSON, and are
also compared with ripgrep, which has to be 15 or newer. Older ones left files without a match out of the summary.
"""
import argparse, concurrent.futures, gzip, json, os, pathlib, random, subprocess, sys, tempfile, zlib
from model import Case, same

WORDS = [b"error", b"ERROR", b"Error", b"timeout", b"time", b"warn", b"x", b"ab", b"aab", b"\xc4\xb1stanbul", b"\xff\xfe",
         b"connection reset by peer", b"GET /index.html", b"[1.2]", b"a+b", b"\t", b"\\", b'"']


def member(rng, data):
    kind = rng.randrange(5)
    level = rng.choice([1, 6, 9]) if kind else 0
    strategy = [zlib.Z_DEFAULT_STRATEGY, zlib.Z_DEFAULT_STRATEGY, zlib.Z_FIXED, zlib.Z_HUFFMAN_ONLY, zlib.Z_RLE][kind]
    packer = zlib.compressobj(level, zlib.DEFLATED, 31, 8, strategy)
    return packer.compress(data) + packer.flush()


def contents(rng, returns):
    shape = rng.randrange(10)
    lines = rng.choice([0, 1, 3, 40]) if shape < 6 else rng.randrange(2000, 12000) if shape < 9 else 4
    parts = []
    for _ in range(lines):
        count = rng.randrange(0, 9)
        if shape == 9 and rng.randrange(2):
            count = rng.randrange(30_000, 90_000)
        line = b" ".join(rng.choices(WORDS, k=count))
        parts.append(line + (b"\r" if returns and rng.randrange(8) == 0 else b""))
    data = b"\n".join(parts)
    return data + (b"\n" if rng.randrange(4) else b"")


def events_of(output, flags, most):
    """The events of --json, without the times that only ripgrep has."""
    events = [json.loads(line) for line in output.splitlines()]
    for event in events:
        event["data"].pop("elapsed_total", None)
        event["data"].get("stats", {}).pop("elapsed", None)
        if "-v" in flags and most is not None:
            # Here ripgrep's number depends on its buffers. The model has checked ours.
            event["data"].get("stats", {}).pop("bytes_searched", None)
    return events


def round_of(seed, folder, binary, against):
    with_zgrep = against == "zgrep"
    rng = random.Random(seed)
    files, names = [], []
    for index in range(rng.choice([1, 1, 2, 5])):
        data = contents(rng, not with_zgrep)
        name = b"f%d-%d" % (seed, index)
        packed = data
        if rng.randrange(5):
            cuts = sorted(rng.choices(range(len(data) + 1), k=rng.choice([0, 0, 1, 4])))
            packed = b"".join(member(rng, data[a:b]) for a, b in zip([0, *cuts], [*cuts, len(data)]))
            name += b".gz"
        (folder / name.decode()).write_bytes(packed)
        files.append((name, data, False)); names.append(name)
    # ripgrep takes no pattern that isn't UTF-8.
    words = [word for word in WORDS if word != b"\xff\xfe"] if os.name == "nt" or against else WORDS
    patterns = []
    for _ in range(rng.choice([1, 1, 1, 2, 3])):
        word = rng.choice(words)
        if not against and os.name != "nt" or word.isascii():
            word = word[rng.randrange(len(word)):] if rng.randrange(3) == 0 else word
        patterns.append(word + b" " + rng.choice(words) if rng.randrange(6) == 0 else word)
    if rng.randrange(40) == 0:
        patterns = [b""]
    flags = [flag for flag in ["-i", "-v", "-n"] if rng.randrange(3) == 0]
    mode = rng.choice([None, None, "-c", "-l", "-L", "-q", "--json"])
    if with_zgrep and mode == "--json":
        mode = None
    if against == "rg":
        mode = "--json"
    if mode:
        flags.append(mode)
    if mode in ("-l", "-L") and rng.randrange(4) == 0:
        flags.append("-c")
    # What zgrep doesn't know, grep does, if no file is compressed.
    other = "zgrep" if any(name.endswith(b".gz") for name in names) else "grep"
    if rng.randrange(6) == 0 and (not with_zgrep or other == "grep"):
        flags.append("-Z")
    most = rng.choice([0, 1, 2, 7]) if rng.randrange(6) == 0 else None
    shows = rng.choice([None, None, True, False])
    words = [*flags]
    if most is not None:
        words.append(f"-m{most}")
    if shows is not None:
        words.append("-H" if shows else "-h")
    for pattern in patterns:
        words += ["-e", os.fsdecode(pattern)]
    paths = [name.decode() for name in names]
    case = Case(files, patterns, flags, most, True if mode == "--json" and shows is None else shows)
    want, status = case.expected()
    command = [binary, "-F", "-a", "-j", str(rng.choice([1, 2, 4])), *words, *paths]
    run = subprocess.run(command, cwd=folder, capture_output=True)
    trouble = None
    if run.returncode != status or not same(run.stdout, want, flags) or run.stderr:
        trouble = f"seed {seed}: {command}\n  status {run.returncode}, expected {status}\n  {run.stderr[:300]}\n  " \
                  f"{len(run.stdout)} bytes, expected {len(want)}\n  {run.stdout[:200]}\n  {want[:200]}"
    if with_zgrep and not trouble:
        name = other
        other = subprocess.run([name, "-F", "-a", *words, *paths], cwd=folder, capture_output=True,
                               env={**os.environ, "LC_ALL": "C"})
        if (other.returncode, other.stdout) != (status, want):
            trouble = f"seed {seed}: {name} differs on {command}: {other.returncode} {other.stdout[:200]} {other.stderr[:200]}"
    if against == "rg" and not trouble:
        words = [word for word in words if word not in ("-H", "-h", "-Z")]
        other = subprocess.run(["rg", "--no-config", "-E", "none", "-z", "-F", "-a", "-j1", *words, *paths], cwd=folder, capture_output=True)
        if other.returncode != status or events_of(other.stdout, flags, most) != events_of(run.stdout, flags, most):
            trouble = f"seed {seed}: rg differs on {command}: {other.returncode} {other.stdout[-300:]} {run.stdout[-300:]} {other.stderr[:200]}"
    if not trouble:
        for name in paths:
            (folder / name).unlink()
    return trouble


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary"); parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--rounds", type=int, default=400); parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--zgrep", dest="against", action="store_const", const="zgrep")
    parser.add_argument("--rg", dest="against", action="store_const", const="rg")
    options = parser.parse_args()
    binary = str(pathlib.Path(options.binary).resolve())
    with tempfile.TemporaryDirectory() as folder, concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
        seeds = range(options.seed * 1_000_000, options.seed * 1_000_000 + options.rounds)
        troubles = [it for it in pool.map(lambda seed: round_of(seed, pathlib.Path(folder), binary, options.against), seeds) if it]
    print("\n".join(troubles[:5]))
    print(f"{options.rounds - len(troubles)} of {options.rounds} runs agree")
    sys.exit(bool(troubles))


main()

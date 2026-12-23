#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""cases.py BINARY: fixed cases of riftgrep's command line: errors, statuses, standard input, directories and limits."""
import gzip, json, os, pathlib, struct, subprocess, sys, tempfile, threading, time, zlib

TEXT = b"one ERROR here\ntwo\nthree error\nfour ERROR ERROR"
checks = failures = 0


def main():
    binary = str(pathlib.Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory() as name:
        folder = pathlib.Path(name)
        packed = gzip.compress(TEXT, mtime=0)
        wrong = bytearray(packed); wrong[-6] ^= 1
        short = bytearray(packed); short[-1] ^= 1
        big = b"".join(b"line %d ERROR\n" % i for i in range(60_000))
        # Every optional field: an extra field, a name, a comment and the header's own checksum.
        full = b"\x1f\x8b\x08\x1e" + bytes(6) + struct.pack("<H", 40_000) + b"e" * 40_000 + b"name\0" + b"comment\0"
        full += struct.pack("<H", zlib.crc32(full) & 0xffff) + packed[10:]
        files = {
            "a.gz": packed, "plain.log": TEXT, "crc.gz": bytes(wrong), "length.gz": bytes(short),
            "cut.gz": gzip.compress(big)[:-5000], "trailer.gz": packed[:-3], "garbage.gz": packed + b"not gzip",
            "zeros.gz": packed + bytes(1000), "two.gz": packed + packed, "empty": b"", "empty.gz": gzip.compress(b""),
            "one": b"E", "header.gz": b"\x1f\x8b\x08", "method.gz": b"\x1f\x8b\x07" + packed[3:],
            "misnamed.txt": packed, "misnamed.gz": TEXT, "binary.gz": gzip.compress(b"ERROR one\n\0\nERROR two\n"),
            "invalid.gz": packed[:10] + b"\xff" * 50, "zlib.gz": zlib.compress(TEXT),
            "binary-start": b"\0" + b"a" * 262142 + b"\nERROR\n", "binary-line": b"b\n" * 200_000 + b"an ERROR\n\0 ERROR\nERROR\n",
            "binary-late": b"b\n" * 200_000 + b"\0\nan ERROR\n",
            "crlf": b"an ERROR\r\nok\r\n", "late-damage.gz": gzip.compress(b"an ERROR\n" + b"x\n" * 150_000)[:-8] + bytes(8), "utf8": "ğüş İstanbul ERROR 🙂\n".encode(), "latin": b"caf\xe9 ERROR\n",
            "long.gz": gzip.compress(b"x" * 3_000_000 + b"ERROR" + b"y" * 2_000_000 + b"\nshort ERROR\n"),
            "name.gz": b"\x1f\x8b\x08\x08" + bytes(6) + b"n" * 300_000 + b"\0" + packed[10:],
            "header-crc.gz": full, "wrong-header-crc.gz": full[:-len(packed) + 10 - 2] + b"??" + packed[10:],
            "tree/b/deep.gz": packed, "tree/a.log": TEXT, "tree/c/none.gz": gzip.compress(b"nothing\n"), "tree/B.gz": packed,
        }
        for path, contents in files.items():
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_bytes(contents)

        def check(words, output=None, status=0, error=b"", stdin=b"", test=None):
            global checks, failures
            checks += 1
            run = subprocess.run([binary, *words.split("|")], cwd=folder, input=stdin, capture_output=True)
            good = run.returncode == status and (output is None or run.stdout == output)
            good = good and (error in run.stderr if error else not run.stderr) and (test is None or test(run.stdout))
            if not good:
                failures += 1
                print(f"FAILED: riftgrep {words}\n  status {run.returncode}, expected {status}\n  output {run.stdout[:200]}"
                      f"\n  expected {(output or b'')[:200]}\n  messages {run.stderr[:300]}, expected {error}")

        def stays_open(words, stdin, status, output=b""):
            """Runs it with a standard input that has this much and doesn't end."""
            global checks, failures
            checks += 1
            run = subprocess.Popen([binary, *words], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            guard = threading.Timer(10, run.kill); guard.start()
            try:
                run.stdin.write(stdin); run.stdin.flush()
            except OSError:
                pass  # It may be done already.
            got = run.stdout.read(); ended = run.wait(); guard.cancel()
            try:
                run.stdin.close()
            except OSError:
                pass
            if (ended, got) != (status, output):
                failures += 1
                print(f"FAILED: {words} on a stream that stays open: status {ended}, expected {status}, output {got[:200]}")

        three = b"one ERROR here\nfour ERROR ERROR\n"
        for path in ["a.gz", "plain.log", "misnamed.txt", "misnamed.gz", "zeros.gz", "name.gz", "header-crc.gz"]:
            check(f"ERROR|{path}", three)
        check("ERROR|-", three, stdin=packed)
        check("-n|x|-|-", b"".join(b"(standard input):%d:x\n" % i for i in range(1, 70_001)), stdin=b"x\n" * 70_000)
        check("-c|x|-|-", b"(standard input):3\n(standard input):0\n", stdin=b"x\n" * 3)
        check("ERROR|", b"", 2, b"No such file") if os.name != "nt" else None
        check("ERROR|-|a.gz", b"(standard input):has ERROR\na.gz:one ERROR here\na.gz:four ERROR ERROR\n", stdin=b"has ERROR")
        check("ERROR", three, stdin=packed)
        check("ERROR", three, stdin=TEXT)
        check("ERROR", b"", 1)
        check("-n|ERROR|two.gz", b"1:one ERROR here\n4:four ERROR ERRORone ERROR here\n7:four ERROR ERROR\n")

        # Damage: what comes before it is searched, and the status tells.
        check("ERROR|crc.gz", three, 2, b"crc.gz: invalid compressed data: checksum")
        check("ERROR|wrong-header-crc.gz", b"", 2, b"header's checksum")
        check("ERROR|length.gz", three, 2, b"length.gz: invalid compressed data: length")
        check("ERROR|trailer.gz", three, 2, b"trailer.gz: unexpected end")
        check("ERROR|cut.gz", None, 2, b"cut.gz: unexpected end", test=lambda it: len(it) > 100_000 and big.startswith(it[:-1]))
        check("ERROR|header.gz", b"", 2, b"unexpected end")
        check("ERROR|method.gz", b"", 2, b"unsupported gzip method")
        check("ERROR|invalid.gz", b"", 2, b"invalid compressed data")
        check("ERROR|garbage.gz", three, 0, b"garbage.gz: trailing garbage")
        check("-s|ERROR|garbage.gz", three)
        check("-s|ERROR|crc.gz", three, 2)
        check("ERROR|zlib.gz", b"", 1)
        # A search that ends early doesn't get to the damage, whatever the same thread searched before.
        check("-m1|ERROR|late-damage.gz", b"an ERROR\n")
        check("-m1|-j1|-h|ERROR|long.gz|late-damage.gz", b"x" * 3_000_000 + b"ERROR" + b"y" * 2_000_000 + b"\nan ERROR\n")
        check("-c|ERROR|late-damage.gz", b"1\n", 2, b"checksum")
        check("ERROR|missing|one", b"", 2, b"missing: ")
        check("-s|ERROR|missing|a.gz", b"a.gz:one ERROR here\na.gz:four ERROR ERROR\n", 2)
        check("-j1|-q|ERROR|missing|a.gz", b"", 0, b"missing")
        check("ERROR|empty|empty.gz|one", b"", 1)
        check("-c|E|empty|empty.gz|one", b"empty:0\nempty.gz:0\none:1\n")

        # Kinds of text.
        check("ERROR|crlf", b"an ERROR\r\n")
        check("İstanbul|utf8", files["utf8"])
        check("ERROR|latin", files["latin"])
        check("ERROR|binary.gz", b"", 0, b"riftgrep: binary.gz: binary file matches\n")
        check("ERROR|binary-start", b"", 0, b"binary-start: binary file matches")
        check("ERROR|binary-line", b"an ERROR\n", 0, b"binary-line: binary file matches")
        check("ERROR|binary-late", b"an ERROR\n")
        check("ERROR", b"ERROR one\nERROR two\n", stdin=files["binary.gz"])
        check("ERROR", b"ERROR one\n", 0, b"(standard input): binary file matches", stdin=b"ERROR one\n\0 ERROR\nERROR two\n")
        check("-l|ERROR|binary.gz", b"binary.gz\n")
        check("-a|ERROR|binary.gz", b"ERROR one\nERROR two\n")
        check("-c|ERROR|binary.gz", b"2\n")
        check("-c|ERROR|long.gz", b"2\n")
        check("-n|short|long.gz", b"2:short ERROR\n")
        check("y ERROR|long.gz", b"", 1)
        check("yERROR|long.gz", b"", 1)
        check("xERRORy|long.gz", b"x" * 3_000_000 + b"ERROR" + b"y" * 2_000_000 + b"\n")

        # Directories, by name, with their files named.
        tree = [b"tree/B.gz", b"tree/a.log", b"tree/b/deep.gz"]
        check("-c|ERROR|tree", b"".join(it + b":2\n" for it in tree) + b"tree/c/none.gz:0\n")
        check("-l|ERROR|tree/", b"".join(it + b"\n" for it in tree))
        check("-lZ|ERROR|tree", b"".join(it + b"\0" for it in tree))
        check("-L|ERROR|tree", b"tree/c/none.gz\n")
        check("-L|ERROR|tree/c", b"tree/c/none.gz\n", 1)
        check("-L|ERROR|a.gz", b"")
        check("-qL|ERROR|tree/c", b"", 1)
        check("-lc|ERROR|a.gz", b"a.gz\n")
        check("-rh|two|tree/b", b"two\n")
        check("two|tree/b", b"tree/b/deep.gz:two\n")
        for threads in [1, 2, 7, 64]:
            check(f"-j|{threads}|ERROR|tree|a.gz", b"".join(it + b":" + line + b"\n" for it in tree + [b"a.gz"]
                                                           for line in three.splitlines()))
        # Options.
        check("-ic|ERROR|a.gz", b"3\n")
        check("-vn|ERROR|a.gz", b"2:two\n3:three error\n")
        check("-m1|ERROR|a.gz", b"one ERROR here\n")
        check("-m|0|ERROR|a.gz", b"", 1)
        check("-m|0|-c|ERROR|a.gz", b"", 1)
        check("-vc||a.gz", b"", 1)
        check("-m|0|ERROR|a.gz|missing", b"", 1)
        check("--json|-m|0|ERROR|a.gz|missing", b"", 1)
        check("-L|-m|0|ERROR|a.gz|missing", b"a.gz\n", 2, b"missing")
        check("--json|-v||a.gz", None, 1, test=lambda it: json.loads(it)["data"]["stats"]["bytes_searched"] == len(TEXT))
        check("-q|--json|ERROR|a.gz", b"")
        check("-q|--json|NOWHERE|a.gz", b"", 1)
        check("--json|-c|x|a.gz", b"", 2, b"can't be used with")
        check("--max-count=1|--count|ERROR|a.gz", b"1\n")
        check("-e|two|-e|three|a.gz", b"two\nthree error\n")
        check("two\nthree|a.gz", b"two\nthree error\n")
        check("-e|-x|--|a.gz", b"", 1)
        check("-F|a.b|a.gz", b"", 1)
        check("a.b|a.gz", b"", 2, b"add -F")
        check("-F||a.gz", TEXT + b"\n")
        check("-Fc||empty.gz", b"0\n", 1)
        for words, message in {"--nope|x": b"unknown option '--nope'", "-y|x": b"unknown option '-y'", "-e": b"needs a value",
                               "-c": b"no PATTERN", "-j|0|x": b"from 1 to 1024", "-m|-3|x": b"takes a number",
                               "-m|99999999999999999999|x": b"too large", "--count=3|x": b"takes no value",
                               "--threads": b"needs a value"}.items():
            check(words, b"", 2, message)
        check("--help", None, test=lambda it: it.startswith(b"Usage: riftgrep"))
        check("--version", None, test=lambda it: it.startswith(b"riftgrep "))
        check("--json|ERROR|latin", None, test=lambda it: [json.loads(line)["type"] for line in it.splitlines()] ==
              ["begin", "match", "end", "summary"] and json.loads(it.splitlines()[1])["data"]["lines"] == {"bytes": "Y2Fm6SBFUlJPUgo="})

        check("--json|ERROR|missing|one", None, 2, b"missing", test=lambda it: json.loads(it)["data"]["stats"]["searches"] == 1)

        # What a stream has so far is searched before the rest comes.
        global checks, failures
        for contents in (b"an ERROR\n", gzip.compress(b"an ERROR\n"), gzip.compress(b"an ERROR\n" * 3000)):
            for words in (["-q"], ["-l"], ["-m1"]):
                checks += 1
                run = subprocess.Popen([binary, *words, "ERROR"], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                run.stdin.write(contents); run.stdin.flush()
                try:
                    good = run.wait(10) == 0
                except subprocess.TimeoutExpired:
                    run.kill(); good = False
                run.stdout.close()
                try:
                    run.stdin.close()
                except OSError:
                    pass
                if not good:
                    failures += 1
                    print(f"FAILED: {words} waits for the end of a stream")
        # So is what it has so far of its lines written, and it doesn't matter how a stream comes in parts.
        for parts in ([b"an ERROR\n", b"\0\n", b"two ERROR\n"], [gzip.compress(b"an ERROR\n"), gzip.compress(b"\0\ntwo ERROR\n")]):
            checks += 1
            run = subprocess.Popen([binary, "ERROR"], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            guard = threading.Timer(10, run.kill); guard.start()
            run.stdin.write(parts[0]); run.stdin.flush()
            first = run.stdout.readline()
            for part in parts[1:]:
                run.stdin.write(part); run.stdin.flush()
            rest, message = run.communicate(); guard.cancel()
            if (run.returncode, first, rest, message) != (0, b"an ERROR\n", b"two ERROR\n", b""):
                failures += 1
                print(f"FAILED: a stream in parts: status {run.returncode}, {first}, {rest}, {message}")
        # Every line that is all there is found while the stream stays open, down to the last bit. These codes have one bit for a
        # newline, so the decoder takes two at a time.
        packer = zlib.compressobj(9, zlib.DEFLATED, 31, 9, zlib.Z_HUFFMAN_ONLY)
        skewed = packer.compress(b"\n" * 5_000 + bytes(range(97, 123)) * 4) + packer.flush()
        for count in [*range(100, 109), 300, 301]:
            lines = len(zlib.decompressobj(31).decompress(skewed[:count]))
            stays_open(["-m", str(lines), "-c", ""], skewed[:count], 0, b"%d\n" % lines)
        # Nor does it wait for a second byte, or for anything that can't change the answer.
        stays_open(["-q", ""], b"\n", 0)
        stays_open(["-L", "-m0", "x"], b"", 1, b"(standard input)\n")
        stays_open(["-L", "-v", ""], b"", 1, b"(standard input)\n")
        stays_open(["-q", "--json", "-v", ""], b"", 1)
        if os.name != "nt":
            # Lines of a stream that isn't next are written once it is, even if the stream has no more for now.
            os.mkfifo(folder / "slow")
            for words in (["-j2"], ["-j2", "--json"]):
                checks += 1
                run = subprocess.Popen([binary, *words, "x", "slow", "-"], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                guard = threading.Timer(10, run.kill); guard.start()
                with open(folder / "slow", "wb") as slow:
                    for part in (b"x1\n", b"x2\n", b"x3\n"):
                        run.stdin.write(part); run.stdin.flush(); time.sleep(0.05)
                    slow.write(b"x0\n")
                lines = [run.stdout.readline() for _ in range(4 if len(words) == 1 else 7)]
                run.stdin.write(b"x4\n"); run.stdin.close()
                lines += run.stdout.read().splitlines(True); status = run.wait(); guard.cancel()
                if len(words) == 1:
                    good = lines == [b"slow:x0\n"] + [b"(standard input):x%d\n" % i for i in (1, 2, 3, 4)]
                else:
                    ends = [(i, json.loads(it)["data"]["stats"]["bytes_printed"]) for i, it in enumerate(lines) if b'"type":"end"' in it]
                    good = len(ends) == 2 and ends[0][1] == len(b"".join(lines[:ends[0][0]])) and \
                        ends[1][1] == len(b"".join(lines[ends[0][0] + 1:ends[1][0]]))
                if not good or status != 0:
                    failures += 1
                    print(f"FAILED: a stream behind a slow one: {words}, status {status}, {lines}")
            for words, stdin in ((["x", "log"], None), (["x"], "log")):
                checks += 1
                (folder / "log").write_bytes(b"x\n" * 200_000)
                with open(folder / "log", "ab") as out, open(folder / (stdin or "a.gz"), "rb") as source:
                    run = subprocess.run([binary, *words], cwd=folder, stdin=source, stdout=out, stderr=subprocess.PIPE, timeout=10)
                if run.returncode != 2 or b"also the output" not in run.stderr or (folder / "log").stat().st_size != 400_000:
                    failures += 1
                    print(f"FAILED: input is the output: {words}, {run.returncode} {run.stderr[:200]}")

        # A reader that stops early ends it, without a message.
        checks += 1
        (folder / "big").write_bytes(big * 8)
        run = subprocess.Popen([binary, "ERROR", "big"], cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        run.stdout.read(10); run.stdout.close()
        message = run.stderr.read(); status = run.wait(20)
        if status not in (141, -13) or message:
            failures += 1
            print(f"FAILED: closed pipe: status {status}, {message[:200]}")
    print(f"{checks - failures} of {checks} cases pass")
    sys.exit(bool(failures))


main()

#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""cases.py BINARY: fixed cases of riftgrep's command line: errors, statuses, standard input, directories and limits."""
import gzip, json, os, pathlib, struct, subprocess, sys, tempfile, zlib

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
            "crlf": b"an ERROR\r\nok\r\n", "utf8": "ğüş İstanbul ERROR 🙂\n".encode(), "latin": b"caf\xe9 ERROR\n",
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

        three = b"one ERROR here\nfour ERROR ERROR\n"
        for path in ["a.gz", "plain.log", "misnamed.txt", "misnamed.gz", "zeros.gz", "name.gz", "header-crc.gz"]:
            check(f"ERROR|{path}", three)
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
        check("ERROR|missing|one", b"", 2, b"missing: ")
        check("-s|ERROR|missing|a.gz", b"a.gz:one ERROR here\na.gz:four ERROR ERROR\n", 2)
        check("-q|ERROR|missing|a.gz", b"", 0, b"missing")
        check("ERROR|empty|empty.gz|one", b"", 1)
        check("-c|E|empty|empty.gz|one", b"empty:0\nempty.gz:0\none:1\n")

        # Kinds of text.
        check("ERROR|crlf", b"an ERROR\r\n")
        check("İstanbul|utf8", files["utf8"])
        check("ERROR|latin", files["latin"])
        check("ERROR|binary.gz", b"riftgrep: binary.gz: binary file matches\n")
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
              ["begin", "match", "end"] and json.loads(it.splitlines()[1])["data"]["lines"] == {"bytes": "Y2Fm6SBFUlJPUgo="})

        # A reader that stops early ends it, without a message.
        global checks, failures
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

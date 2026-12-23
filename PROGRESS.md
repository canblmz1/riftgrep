# Progress

The state of the work, newest first. What was decided and why is in [DECISIONS.md](DECISIONS.md).

## State

| Part | State |
|---|---|
| Compiler built from pinned sources | [Done](https://github.com/canblmz1/riftgrep/actions/runs/51104816153), in about four and a half hours on GitHub's runners. Its last two stages are equal, and its hash is the one in `toolchain/SHA256SUMS` |
| Decoder, search kernels, command line | Done; built by Rattle with proofs and at `-O3`, and tested |
| Proofs | No undefined behaviour in the whole program; the kernels for strings and lines meet their contracts. [docs/verification.md](docs/verification.md) has what isn't proved |
| Benchmarks | The proved program is measured, on two machines: [BENCHMARKS.md](BENCHMARKS.md) |
| Release | [0.1.0](https://github.com/canblmz1/riftgrep/releases/tag/v0.1.0), proved twice with equal bytes, tested, packaged and installed by release.yml |

## 2026-12-23

- The compiler was finished in the night. Everything compiled with it without a change, and all tests pass.
- Proved the kernels for lines, whose 17 open goals the lemmas of the day before answered at the first try.
- Gave the search for a string a contract, "the first place, or none", and proved it. It had 6 open goals.
- Found that tests, benchmark and release used a build without proofs, for which Rattle promises nothing. They use the proved program now, and
  a release is proved twice.
- A third review by Codex had 20 findings, and nearly all were right. In the program: a line of a compressed stream could wait for the next bits although it
  was complete, a first line of one byte waited too, a stream's lines could stay in memory while its thread waited, `-L -m0` read what it didn't
  need, and a line after one of 600 MB could count as too long. The first four are about streams that pause, which the random tests never do; there are tests for
  each now. In the proofs: the contract of the search said nothing about ending, and allowed a match past the end of the text. It says more now, down to how
  `new` prepares the string, with 11 answers by hand instead of 6. In the benchmark: a wrong status or an unfinished line could count as right.
- Codex looked at the fixes too, with 9 findings. In the program, `-q --json -v ''` waited for input that couldn't change the answer. In the benchmark, a run could
  have printed other lines of the same length. All are fixed or written down.
- Measured the proved program. In the first complete run, RiftGrep, grep and zgrep had the same 3.4 MiB of memory, which were those of the shell that started
  them. The times weren't affected, but memory is now measured without the shell, and all of it was measured again.
- The first try of the release workflow found that our own check of the verdict failed if the whole build came from the cache. It looks for the file in
  another way now.
- Codex recomputed all 414 published measurements from the raw data, and every table was right. It had 19 findings about sentences around them, such as a folder of
  half plain files that counted as compressed ones, and all are corrected.
- Released 0.1.0. The commands of the README installed it from there on Ubuntu 24.04, and the package on Ubuntu 22.04, 24.04 and Debian 12.

## 2026-12-22

- Read Rattle's documents and library, and the sources of ripgrep, ugrep and zgrep: [docs/research.md](docs/research.md),
  [docs/competitors.md](docs/competitors.md).
- Started the bootstrap of the compiler.
- Made the zlib example's decoder stream, and wrote gzip framing on top of it. Fuzzing found one bug, a stale position between
  members, which is fixed.
- Wrote the search kernels and compared them with naive loops on 600,000 random texts.
- Replaced the CRC's tables with folding.
- Wrote the command line, a reference model in Python, and tests against the model and against zgrep. All agree, but for the
  differences that docs/competitors.md lists.
- Our own review found that a header with an endless name took endless memory. Headers are now parsed piece by piece.
- A review by another model (OpenAI's Codex CLI) had 26 findings. Most were real: a wrong status for `-L`, a rule for binary files that
  depended on the window, searches of a pipe that waited longer than needed, and an endless loop if the input was also the output.
  All were fixed or are listed in docs/competitors.md as differences.
- A second review by Codex had 25 findings, and nearly all were right. In the program: `riftgrep x < log >> log` searched its own output, a short gzip
  stream waited for more although its match was there, a damaged file's status could depend on the file before it, and `--json` counted
  too many bytes. In the benchmark: a tool that failed could count as right. The right output is now worked out from the files, and not
  by a majority. Each has a test that fails on the old code.
- The first development benchmark was wrong, since GNU grep and ugrep stop early when they write to /dev/null. Its results were
  thrown away.

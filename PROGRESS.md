# Progress

The state of the work, newest first. What was decided and why is in [DECISIONS.md](DECISIONS.md).

## State

| Part | State |
|---|---|
| Compiler built from pinned sources | Stage 1 of 5 is done, after 3 hours and 14 minutes on GitHub's runners |
| Decoder, search kernels, command line | Written; tested under rustc |
| The same, compiled by Rattle | [Compiled by the stage 1 compiler](https://github.com/canblmz1/riftgrep/actions/runs/51151471341), which has no optimizer, and the tests pass. The final compiler comes later |
| Proofs | The lemmas for the line kernels and for the string search are checked. None of the code is yet, which needs the compiler |
| Benchmark suite | Written; results wait for the Rattle build |
| Release | Nothing published |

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

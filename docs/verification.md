# What is verified, and what isn't

**RiftGrep as a whole is not verified.** No proof has been checked yet. This page says what each part rests on, and it changes only when a
checked proof does. Six words are used, always in these senses:

| Word | Meaning |
|---|---|
| Compiled | The Rattle compiler accepts it: types and borrows. |
| Tested | Tests in this repository run it. |
| Checked | Arithmetic and indices are checked when it runs. A mistake ends the program and can't corrupt memory. |
| Verified | AnTT, Rattle's proof checker, has checked a proof of the stated contract. |
| Trusted | Nobody proved it, and a mistake there could break the rest. |
| Unverified | None of the above gives a guarantee. |

## State

| Part | Contract | State |
|---|---|---|
| `scan/lines.rt`: `newlines`, `count_newlines`, `line_start`, `line_end` | Written, in `crates/scan/src/lines.rt` | Tested; the proof is in progress. This is the only plain Rattle here, so **its bounds are not checked at run time** |
| `scan/needle.rt`: the search for a string | None yet | Checked and tested |
| DEFLATE decoder (`third_party/rattle-zlib`) | None. Upstream's proofs are about a decoder of whole streams, and don't carry over to our streaming one, so they were left out | Checked and tested |
| `gunzip`: framing and CRC-32 | None | Checked and tested |
| `riftgrep`: options, files, threads, output | None | Checked and tested |
| Foreign code | There is none, and no `unsafe` | |

## What the contracts say

For `line_end(text, at, to)` with `at ≤ to ≤ length text`: the result is between `at` and `to`, there is no newline from `at` up to it,
and there is a newline at it unless it is `to`. `line_start` is the mirror image. `count_newlines(text, from, to)` is the number of elements of
`text[from..to]` that are 10. The words that they use are defined in [`Lib.antt`](../crates/scan/specs/Lib.antt), without vectors
or bit masks.

The contracts don't say how fast the functions are. A proof of them says nothing about the code that calls them, which could still
search the wrong lines.

## How a claim gets here

A line in the table says "verified" only if a build with proofs on passes in CI, with no axioms and no holes. `tools/check_lemmas.sh` is less than that: it
runs the proof checker over the mathematics in `crates/scan/proofs/Masks.antt`, without the code that the lemmas are for.

## What stays trusted even then

Rattle's [threat model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) has the full list. In short:
the kernel of AnTT, the front end that turns source into what is proved, the models of x86 and Linux, the standard library's contracts, the bootstrap of the compiler, and the
hardware. Upstream calls Rattle a research preview, knows of open bugs in its front end, and advises against production use. We do too.

RiftGrep's releases are built with `--unproved`, which means that proofs are checked in a separate run and not by the build that makes the binary.

## What the tests cover

| Test | Compares with |
|---|---|
| `tests/cli/cases.py` | Expected output, written by hand |
| `tests/cli/differential.py` | A model in Python, GNU grep on the unpacked files, and zgrep, with random files and options |
| `tests/kernels`, `find`, `lines`, `crc` | Simple loops, on random inputs of all alignments |
| `tests/kernels/decoder.sh` | Python's zlib, with inputs and windows of several sizes down to one byte; then randomly damaged files |

They run under rustc on each push, and under Rattle on each push once its compiler is built.

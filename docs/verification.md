# What is verified, and what isn't

**RiftGrep as a whole is not verified,** and neither is any of its code yet. What has been checked is the mathematics that proofs of the
search kernels can use: [51 definitions and lemmas](https://github.com/canblmz1/riftgrep/actions/runs/51125133991), a few of them copied from Rattle's library, with no holes. This page says what each part rests on, and it
changes only when a checked proof does. Six words are used, always in these senses:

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
| `scan/needle.rt`: the search for a string | None yet. The lemmas for one are in `Strings.antt` | Checked and tested |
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

A line in the table says "verified" only if a build with proofs on passes in CI, with no axioms and no holes. That is the job "prove" of
[proofs.yml](../.github/workflows/proofs.yml), whose summary names the commit and the targets. If "prove" was skipped, nothing was proved, even though the run is green. `tools/check_lemmas.sh` is less than that: it
runs the proof checker over the mathematics in `Masks.antt`, `Loops.antt` and `Strings.antt` in `crates/scan/proofs`, without the code that the lemmas are for.

## What stays trusted even then

Rattle's [threat model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) has the full list. In short:
the kernel of AnTT, the front end that turns source into what is proved, the models of x86 and Linux, the standard library's contracts, the bootstrap of the compiler, and the
hardware. Upstream calls Rattle a research preview, knows of open bugs in its front end, and advises against production use. We do too.

RiftGrep's releases are built with `--unproved`, which means that the build that makes the binary checks no proofs. `release.yml` therefore runs `proofs.yml`
on the same commit, and makes no draft if that fails.

## What the tests cover

| Test | Compares with |
|---|---|
| `tests/cli/cases.py` | Expected output, written by hand |
| `tests/cli/large.py` | Known places and counts in gzip streams of more than 4 GiB of text, damaged trailers after them, and a limit of 16 MiB of memory |
| `tests/cli/differential.py` | A model in Python, with random files and options. In separate runs also zgrep, GNU grep if no file is compressed, and ripgrep for `--json` |
| `tests/kernels`, `find`, `lines`, `crc` | Simple loops, on random inputs of all alignments |
| `tests/kernels/decoder.sh` | Python's zlib: the length, CRC-32 and outcome for files of many kinds and for 1,000 damaged ones, with the input in parts of 1 byte up to all of it, and windows from 33,090 bytes. Then many more damaged files, for which only crashes count |

[checks.yml](../.github/workflows/checks.yml) runs them with a rustc build for each pull request and each push to `main`, unless only documents changed.
[rattle.yml](../.github/workflows/rattle.yml) runs them with a build of Rattle's compiler when code, tests or the compiler's revision change. As long as
there is no compiler, it builds nothing and says so in a warning.

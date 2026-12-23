# What is verified, and what isn't

Two things are verified, and they are different in kind:

1. **The whole program has no undefined behaviour**, for any input and any order of its threads. What is in a file can't make it read or
   write out of bounds, use memory after it was freed, or race. That is what Rattle promises of any program that is built with proofs, on
   [some assumptions](#what-stays-trusted-even-so).
2. **The search kernels are right.** `find` returns the first place of the string or says rightly that there is none, and
   the functions for lines find the right lines and count them. All of them end, and don't panic, if they are called as their contracts say.

**That isn't the same as "RiftGrep is verified".** That the decoder unpacks correctly, that options do what they say, and that the right lines are printed is
tested, and not proved. The program may also stop with an error message, such as after a failed run-time check, and the proofs allow that.

Six words are used on this page, always in these senses:

| Word | Meaning |
|---|---|
| Compiled | The Rattle compiler accepts it: types and borrows. |
| Tested | Tests in this repository run it. |
| Checked | Arithmetic and indices are checked when it runs. A mistake ends the program. |
| Safe | AnTT, Rattle's proof checker, has checked a proof that it has no undefined behaviour. |
| Verified | AnTT has checked a proof of the stated contract, too. |
| Trusted | Nobody proved it, and a mistake there could break the rest. |

## State

| Part | Contract | State |
|---|---|---|
| `scan/lines.rt`: `newlines`, `count_newlines`, `line_start`, `line_end` | In `lines.rt` | **Verified**, safe, tested. This is plain Rattle: its bounds are proved, and nothing checks them again when it runs |
| `scan/needle.rt`: `find` and `is_at` | In `needle.rt` | **Verified**, safe, checked, tested |
| `scan/needle.rt`: `Needle::new`, which prepares the string and its folds for `-i` | In `needle.rt` | **Verified** whenever it returns, safe, checked, tested. That it returns isn't proved |
| DEFLATE decoder (`third_party/rattle-zlib`) | None. Upstream's proofs are about a decoder of whole streams, and don't carry over to our streaming one, so they were left out | Safe, checked, tested |
| `gunzip`: framing and CRC-32 | None | Safe, checked, tested |
| `riftgrep`: options, files, threads, output | None | Safe, checked, tested |
| Foreign code, `unsafe`, axioms, holes | There are none in this repository. The standard library has `unsafe` code, with proofs of its own | |

The verdict on this state of the code, for commit [`397bbc9`](https://github.com/canblmz1/riftgrep/commit/397bbc9) and all three targets, is in
[run 51304614103](https://github.com/canblmz1/riftgrep/actions/runs/51304614103) of [proofs.yml](../.github/workflows/proofs.yml). The program that it
built has the SHA-256 `2014bdbfdf4e51a2203b6dc37f623f3eea60dc85989e516f054ba64b0bb73606`.

## What the contracts say

The words that they use are defined in [`Lib.antt`](../crates/scan/specs/Lib.antt). `Free`, `count`, `IsAt`, `IsFirst` and what they use are about lists of
bytes; `lanes` and `marks`, which are about vectors, occur only in the contract of a helper and in proofs. If you want to check our claims, read that file and
the contracts in the two source files. Nobody has to read the proofs, since the compiler does.

- `line_end(text, at, to)`, for `at ≤ to ≤ length text`: the result is between `at` and `to`, there is no newline from `at` up to
  it, and there is a newline at it unless it is `to`. `line_start` is the mirror image.
- `count_newlines(text, from, to)`: the number of elements of `text[from..to]` that are 10.
- `find(text, from, to)`: if the result is a place, then the string is there, from `from` on and ending at `to` or before, and it is at no earlier place
  from `from` on. If the result is `None`, it is at no such place at all. "The string is there" means that all of it is within the text, and
  that each byte of the text, combined with its fold, equals the prepared byte. `find` ends and doesn't panic if `to ≤ length text` and the string was made by `new`.
- `new(text, ignores_case)`: the fold of a byte is 32 if the case doesn't matter and the byte is an ASCII letter, and otherwise 0. The prepared byte is the
  byte combined with its fold. "Combined" is a bitwise or, which makes the two cases of a letter equal and no other byte equal to them.

They leave out:

- The code that calls the kernels. It could search the wrong part of the window or print the wrong line.
- How fast anything is, and how much memory it takes.

## How a claim gets here

A line in the table says "verified" or "safe" only if a build with proofs passes in CI, with no axioms and no holes. That is the job "prove"
of [proofs.yml](../.github/workflows/proofs.yml), whose summary names the commit and the targets. The program that comes out of that build is the one that [rattle.yml](../.github/workflows/rattle.yml) tests and measures and
that [release.yml](../.github/workflows/release.yml) packages. For a release, everything is proved a second time without any stored result, and both programs have to be equal.

`tools/build.sh` builds with `--unproved`. That is quicker to set up, but **the result has no guarantee**, not even that its safe code is
safe. `tools/check_lemmas.sh` is less than a proof, too: it checks the mathematics in `crates/scan/proofs` without the code that it is for.

## What stays trusted even so

Rattle's [threat model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) has the full list. In short:
the kernel of AnTT, the front end that turns source into what is proved, the models of x86 and Linux, the standard library's contracts, the bootstrap of the compiler, and the
hardware. It also assumes that nothing else changes the program's memory, such as a debugger, that descriptors 0, 1 and 2 are open when it starts, and that **the program
never opens a special file that reaches its own memory**, such as `/proc/self/mem`, directly or through a symbolic link. RiftGrep opens what it is
told to, so that is up to you: don't name such a file, and don't search `/proc`. Inside other folders it skips symbolic links and everything that isn't a regular
file. Upstream calls Rattle a research
preview, knows of open bugs in its front end, and advises against production use. We do too.

## What the tests cover

| Test | Compares with |
|---|---|
| `tests/cli/cases.py` | Expected output, written by hand |
| `tests/cli/large.py` | Known places and counts in gzip streams of more than 4 GiB of text, damaged trailers after them, and a limit of 16 MiB of memory |
| `tests/cli/differential.py` | A model in Python, with random files and options. In separate runs also zgrep, GNU grep if no file is compressed, and ripgrep for `--json` |
| `tests/kernels`, `find`, `lines`, `crc` | Simple loops, on random inputs of all alignments |
| `tests/kernels/decoder.sh` | Python's zlib: the length, CRC-32 and outcome for files of many kinds, with the input in parts of 1 byte up to all of it, and windows from 33,090 bytes. For 1,000 files with random damage, whether they are refused, and the length and CRC-32 of those that aren't. Then many more damaged files, for which only crashes count |

[checks.yml](../.github/workflows/checks.yml) runs them with a rustc build for each pull request and each push to `main`, unless only documents changed.
[rattle.yml](../.github/workflows/rattle.yml) runs them with the proved program when code, tests or the compiler's revision change, and release.yml before it packages
anything. The tests in `tests/kernels` need a driver, `kernels`, which is built from the same sources but isn't proved.

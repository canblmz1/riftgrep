# Performance strategy

Rules: measure before changing, change one thing, keep what a measurement supports, and write down what didn't work.
Numbers here are from development builds and guide the work. Published results are in [BENCHMARKS.md](../BENCHMARKS.md).

## Where the time can go

| Part | Expected share | Lever |
|---|---|---|
| Starting processes | Most of it, for small files with zgrep or `rg -z` | One process, reused buffers |
| DEFLATE | Most of it otherwise | Tables that decode several symbols at once, vector copies |
| CRC-32 | A third, with tables | Folding with vectors |
| Searching | Small | Two rare bytes, 32 places at a time |
| Counting newlines | Small, only with `-n` | Vectors |
| Output | Large only if most lines match | One write for many lines |

## Reference implementation

`tests/cli/model.py` says what the output has to be, in the simplest way we know. It shares no code with RiftGrep. The
kernels are compared with naive loops in `tests/kernels`. An optimization has to pass both before it is timed.

## A second compiler

`tools/as_rust.py` takes contracts and ghost code out of the sources, which are then valid Rust. This gives a second compiler
with checked arithmetic to test and fuzz with, a profiler that knows the symbols, and an idea of how much of a result is due to
the code and how much to Rattle's compiler. No release is built this way, and no result of it is presented as RiftGrep's.

## Log

Development machine: Intel i5-11300H, Windows 11, rustc 1.98.1 for x86-64-v3, best of 7 runs on a log of 3 MB.

| Date | Change | Before | After |
|---|---|---|---|
| 2026-12-22 | CRC-32: folding with vectors in place of tables of 16 bytes | 2.4 to 2.7 GB/s | 5.1 to 10.5 GB/s |
| 2026-12-22 | The same, as seen by the whole decoder on `gzip -6` data | 1086 MB/s | 1241 MB/s |

On `gzip -1` data the whole decoder didn't get faster beyond noise (891 and 912 MB/s).

## One large file on several threads: not now

The question was whether decoding on one thread and searching on another would pay. Whole commands on a GitHub runner with 4 threads of an AMD EPYC 7763,
a rustc build, newest versions of the other tools, 128 MB of generated log and two public files:

| File | riftgrep, 1 thread | igzip \| grep, 2 processes | rapidgzip -P4 \| grep |
|---|---:|---:|---:|
| `large` | 105 ms | 189 ms | 161 ms |
| `wikipedia` | 238 ms | 410 ms | 285 ms |
| `github` | 505 ms | 823 ms | 585 ms |
| Processor time for `github` | 505 ms | 969 ms | 2,020 ms |

A second run landed on another processor, an EPYC 9V45. The order is the same, and the gaps are wider:

| File | riftgrep, 1 thread | igzip \| grep, 2 processes | rapidgzip -P4 \| grep |
|---|---:|---:|---:|
| `large` | 53 ms | 126 ms | 104 ms |
| `wikipedia` | 132 ms | 299 ms | 199 ms |
| `github` | 297 ms | 596 ms | 399 ms |

Decoding takes most of the one thread's time, so a second thread for the rest could save a quarter at best, and would cost a copy between caches. It
isn't worth its complexity. rapidgzip decodes one file on many threads, and with more than these four it should win. That is on the roadmap, and
in the README's limitations.

## Plain text: ripgrep wins

One log of 128 MB that isn't compressed, few matches, on a runner with an EPYC 9V74, again a rustc build:

| Tool | Median | Largest process |
|---|---:|---:|
| `rg` | 8.2 ms | 127.4 MiB, most of it the file itself |
| riftgrep | 15.9 ms | at most 3.4 MiB |
| `ugrep` | 16.1 ms | 6.3 MiB |
| `rg -z` | 16.4 ms | 5.3 MiB |
| `grep` | 51.7 ms | at most 3.4 MiB |

(The 3.4 MiB are those of the shell that started the program. The published measurements leave it out.)

ripgrep maps the file into its memory, so the kernel copies nothing. Rattle's library can't map files. The copy of 128 MB is what separates `rg` from
`rg -z` here, and RiftGrep has it too. For compressed files, this copy is of the few compressed bytes and doesn't matter.

## What the compiler makes of it

The same sources, compiled by Rattle and by rustc, on one thread, with 256 MB of generated log. Rattle's code checks its arithmetic, as its Rust dialect wants. rustc's
code is shown without and with `-Coverflow-checks`, and both check indices. None of these builds is proved, so none is the program of
[BENCHMARKS.md](../BENCHMARKS.md), and the sources are a little older. Medians, and the time relative to Rattle's:

| Processor | Workload | Rattle | rustc | rustc, checked |
|---|---|---:|---:|---:|
| [EPYC 9V45](https://github.com/canblmz1/riftgrep/actions/runs/51296550730) | Few matches | 105.8 ms | 106.9 ms (1.01) | 106.1 ms (1.00) |
| | Every line matches | 240.4 ms | 242.6 ms (1.01) | 243.7 ms (1.01) |
| | Ignoring case | 112.3 ms | 113.2 ms (1.01) | 113.8 ms (1.01) |
| | Compressed with level 1 | 105.5 ms | 106.9 ms (1.01) | 105.9 ms (1.00) |
| | Not compressed | 15.6 ms | 15.6 ms (1.00) | 17.8 ms (1.14) |
| [Xeon 6975P-C](https://github.com/canblmz1/riftgrep/actions/runs/51296961158) | Few matches | 144.9 ms | 134.1 ms (0.93) | 146.0 ms (1.01) |
| | Every line matches | 269.6 ms | 257.0 ms (0.95) | 272.9 ms (1.01) |
| | Ignoring case | 154.7 ms | 144.1 ms (0.93) | 159.1 ms (1.03) |
| | Compressed with level 1 | 146.4 ms | 136.4 ms (0.93) | 147.8 ms (1.01) |
| | Not compressed | 32.1 ms | 31.2 ms (0.97) | 33.5 ms (1.04) |
| [Xeon Platinum 8573C](https://github.com/canblmz1/riftgrep/actions/runs/51297468389) | Few matches | 157.6 ms | 154.8 ms (0.98) | 162.2 ms (1.03) |
| | Every line matches | 312.5 ms | 307.5 ms (0.98) | 321.1 ms (1.03) |
| | Ignoring case | 170.2 ms | 164.4 ms (0.97) | 177.0 ms (1.04) |
| | Compressed with level 1 | 159.4 ms | 154.4 ms (0.97) | 165.1 ms (1.04) |
| | Not compressed | 36.7 ms | 33.8 ms (0.92) | 36.4 ms (0.99) |

So on compressed files, Rattle's program is as fast as rustc's on the AMD processor, and 2 to 8% slower on the two from Intel. With the same checks as Rattle's, rustc's is as fast or up to 4% slower.

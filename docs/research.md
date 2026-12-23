# Research

What was known before the design, where it comes from, and how sure it is. **Verified** means that it was read in the
source named, or measured here. **Hypothesis** means that nothing here has shown it yet.

## Rattle

All of this was read in [anthropics/rattle](https://github.com/anthropics/rattle) at revision
[`3237c14`](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56), the only one there is
and the one that `toolchain/REVISION` pins.

| Finding | Source | Status |
|---|---|---|
| It is a research preview: not maintained, not security audited, not meant for production. | [README](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/README.md) | Verified |
| It makes static executables for x86-64 Linux only, and needs AVX2 (x86-64-v3). | [rattle/README.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md) | Verified |
| There are no binaries of the compiler. Building it takes 4 to 6 hours on 12 cores with 32 GiB. | The same | Verified; our own build on GitHub's runners is in [PROGRESS.md](../PROGRESS.md) |
| There is no package registry. Dependencies are Bazel modules or files. | The same | Verified |
| In plain Rattle, `a + b`, `xs[i]` and `as` are proof obligations. A build without proofs doesn't check them at run time, so a mistake is undefined behaviour. | [GUIDE.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/GUIDE.md) and the README's "Building without proofs" | Verified |
| In the Rust dialect (`#![dialect(Rust)]`), arithmetic and indices are checked at run time and panic. | GUIDE.md | Verified |
| `Simd<T, N>` works in portable code. There are no `core::arch` intrinsics, and none for carry-less multiplication. | `library/core/src/simd` | Verified |
| The library has files, threads, mutexes and condition variables, but no `mmap`, no `io_uring` and no way to start processes. | `library/std/src`, `library/os/src` | Verified |
| Its zlib example decodes faster than libdeflate on Zen 5 (about 1.5 times). | `examples/zlib/README.md` | Upstream's claim, which it calls preliminary. Not reproduced here. |

What this means for the design:

- "No external gzip processes" isn't only a goal. Rattle can't start one.
- The CRC-32 that other fast tools compute with `PCLMULQDQ` has to be computed in another way.
- The decoder in the zlib example is one-shot: it wants the whole output in one buffer, and knows the zlib format but not
  gzip. A search tool needs bounded memory, so it needs a decoder that can stop and go on.

## Formats

- [RFC 1951](https://www.rfc-editor.org/rfc/rfc1951) (DEFLATE), [RFC 1950](https://www.rfc-editor.org/rfc/rfc1950) (zlib)
  and [RFC 1952](https://www.rfc-editor.org/rfc/rfc1952) (gzip) are three formats: a raw stream, and two different frames
  around one. A `.gz` file is a sequence of one or more gzip members. RiftGrep recognizes gzip by its first two bytes,
  and treats raw DEFLATE and zlib streams as plain bytes, since neither can be told from other data reliably.
- A match reaches back at most 32 KiB, so that much output has to stay in memory. Nothing else does.
- The trailer has a CRC-32 and the length modulo 2^32. The optional header checksum (FHCRC) is the low half of a CRC-32.

## Checksums without carry-less multiplication

[Chorba](https://arxiv.org/abs/2412.16398) (Sam Russell, 2024) folds the message with sparse multiples of the CRC's
polynomial, which takes only exclusive ors and shifts. `tools/sparse.py` looks for multiples whose terms are all whole
bytes apart, which take no shifts at all. The one that RiftGrep uses,
`1 + x^(8*2215) + x^(8*2866) + x^(8*3006)`, was found that way. Verified: 3,000 random inputs agree with a bitwise CRC.

## Throughput of decoders

Published numbers were taken on different processors, files and versions, and can't be compared with each other or with
ours. They only suggest an order: ISA-L and libdeflate lead on x86-64, zlib-ng follows, and zlib is last.

- [zlib-ng issue 1486](https://github.com/zlib-ng/zlib-ng/issues/1486): igzip near 1.0 GB/s, libdeflate 1.0 to 1.1 GB/s, zlib-ng at most 0.74 GB/s
- [lzbench](https://github.com/inikep/lzbench): libdeflate 1.23 at 0.86 to 0.92 GB/s

## Public data

- [Wikipedia page views](https://dumps.wikimedia.org/other/pageviews/readme.html): hourly gzip files, CC0
- [GH Archive](https://www.gharchive.org/): hourly gzip files of GitHub's public events, in JSON lines
- [NASA's web server log, July 1995](https://ita.ee.lbl.gov/html/contrib/NASA-HTTP.html): its host doesn't
  always answer GitHub's runners, so some results don't have it
- [Loghub](https://github.com/logpai/loghub) wasn't used, because its terms weren't clear enough to us

## The name

On 2026-12-22 there was no `riftgrep` on crates.io, npm, PyPI, Homebrew, Debian or the AUR, and no such repository on
GitHub. This isn't a trademark search.

## Hypotheses to test

1. For thousands of small files, most of a pipeline's time goes to starting processes, so one process wins by a large
   factor. ugrep already works in one process and will be the hard case.
2. For one large file, the decoder decides. RiftGrep can only win there if its decoder beats zlib by a clear margin.
3. If the storage is slow, all tools take the same time.

[BENCHMARKS.md](../BENCHMARKS.md) has what came out. The first two held: ugrep was next with small files, and for one large file the decoder decided. The third wasn't tested
with slow storage. With an empty page cache on the runners' disks, the lead shrank to 1.4 to 2.0 times.

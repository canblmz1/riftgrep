# Hacker News

*Draft. Lines with RESULTS wait for measurements.*

**Title:** Show HN: RiftGrep – search .gz logs without starting gzip for each file

**URL:** https://github.com/canblmz1/riftgrep

**First comment:**

zgrep starts a gzip and a grep for every file, which adds up if you have a folder of rotated logs. RiftGrep decodes and searches in one process, on several
threads, and prints files in a fixed order.

RESULTS: small files, one large file, and where it loses, each with the tool and version that it is compared with.

It is written in Rattle, a research language that looks like Rust and can check proofs. Some things that came out of that:

- There is no carry-less multiplication in Rattle, so the CRC-32 is folded with exclusive ors over a sparse multiple of the polynomial, an idea from the
  Chorba paper. I found one whose terms are all whole bytes apart, so it needs no shifts.
- My first benchmark was wrong. ugrep and GNU grep stop at the first match if their output is /dev/null.
- The whole program is proved to have no undefined behaviour, and the search kernels are proved to find the right places. That the decoder unpacks correctly
  is only tested. docs/verification.md says exactly what is proved, and what has to be trusted.

What it can't do: regular expressions, formats other than gzip, and anything but x86-64 Linux with AVX2. Rattle is an unmaintained research preview,
so please don't use this in production. If you need more than fixed strings, ugrep -z is very good.

Much of the code was written with an AI coding agent. The tests compare it with zgrep, grep, Python's zlib and a small model on random inputs, and I'd be glad
about any file on which it disagrees with zgrep.

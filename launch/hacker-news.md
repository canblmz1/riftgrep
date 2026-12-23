# Hacker News

*Facts for a post, and not its text: Hacker News wants no generated or AI-edited text. Write it yourself. The numbers come from BENCHMARKS.md.*

**Title:** Show HN: RiftGrep – search .gz logs without starting gzip for each file

**URL:** https://github.com/canblmz1/riftgrep

**First comment:**

zgrep starts a gzip and a grep for every file, which adds up if you have a folder of rotated logs. RiftGrep decodes and searches in one process, on several
threads, and prints files in a fixed order.

On an Intel Xeon 6975P-C with 4 threads, with files in the page cache: 5,000 small files take 33 ms, ugrep -z 7.8.5 76 ms, rg -z 16.0.0 805 ms, and zgrep 5.9 s, or 2.5 s under xargs -P4. One log of 256 MB, compressed to 53.5 MB, takes 153 ms, and rapidgzip | grep with four threads 212 ms. It loses on plain text: on a log that isn't compressed, ripgrep takes 16 ms and RiftGrep 36 ms.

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

# Twitter / X

*Draft. The numbers come from BENCHMARKS.md.*

1/ zgrep starts a gzip and a grep for every file. With thousands of rotated logs, that is most of the work. RiftGrep does it all in one process.
5,000 small files on 4 threads: 33 ms. ugrep 7.8.5: 76 ms. zgrep: 2.5 s with four at once, 5.9 s alone. [chart]

2/ It is written in Rattle, a research language like Rust that can check proofs. No carry-less multiplication there, so the CRC-32 is folded with nothing but
XORs over a sparse multiple of the polynomial.

3/ Best lesson: grep and ugrep stop at the first match if you send their output to /dev/null. Check your benchmarks.

4/ Much of it was written with an AI coding agent. Limits: fixed strings only, gzip only, x86-64 Linux only, and a research preview of a language, so not for production. What is proved and what isn't is
written down. https://github.com/canblmz1/riftgrep

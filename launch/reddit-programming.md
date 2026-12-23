# r/programming

*Draft. The numbers come from BENCHMARKS.md. Post the article, and not the repository.*

**Title:** Searching gzip files without starting gzip: folding a CRC without shifts, and a benchmark that was too good

**Link:** the published version of technical-blog.md

**Comment:**

Author here. The short version: for thousands of small compressed logs, what a pipeline costs per file, such as starting processes, is far more than decompressing and
searching. On an
Intel Xeon 6975P-C with 4 threads, 5,000 small files take 33 ms, `ugrep -z` 7.8.5 76 ms, `rg -z` 16.0.0 805 ms, and `zgrep` 5.9 s, or 2.5 s under `xargs -P4`.

The part that I'd most like to hear about is the checksum. Without carry-less multiplication, I folded the CRC-32 with a multiple of the polynomial that has four terms, all
whole bytes apart: 1 + x^(8·2215) + x^(8·2866) + x^(8·3006). The search for it is in tools/sparse.py. If you know a better one, tell me.

The tool only looks for fixed strings and is written in a research preview of a language, so it is an experiment, not for
production, and not a replacement for ripgrep or ugrep.
Much of the code and of the article was written with an AI coding agent.

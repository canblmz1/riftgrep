# r/programming

*Draft. Lines with RESULTS wait for measurements. Post the article, and not the repository.*

**Title:** Searching gzip files without starting gzip: a CRC without shifts, and a benchmark that was too good

**Link:** the published version of technical-blog.md

**Comment:**

Author here. The short version: for thousands of small compressed logs, starting processes costs more than decompressing and searching. RESULTS: one
sentence with numbers.

The part that I'd most like to hear about is the checksum. Without carry-less multiplication, I folded the CRC-32 with a multiple of the polynomial that has four terms, all
whole bytes apart: 1 + x^(8·2215) + x^(8·2866) + x^(8·3006). The search for it is in tools/sparse.py. If you know a better one, tell me.

The tool only looks for fixed strings and is written in a research language, so it is an experiment and not a replacement for ripgrep or ugrep.
Much of the code and of the article was written with an AI coding agent.

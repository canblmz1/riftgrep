# LinkedIn

*Draft. The numbers come from BENCHMARKS.md.*

Most old logs are compressed, and searching them is slower than it has to be: common tools start one or more processes for each file.

I built RiftGrep, an open-source command-line tool that decompresses and searches in a single process. Searching 5,000 small compressed logs takes it
33 ms on a small cloud machine. zgrep needs 5.9 s, or 2.5 s if four run at once, and ugrep, the fastest
alternative that I found, 76 ms.

What I took from it:

• Check the benchmark before you believe it. My first one made two competitors look absurdly fast, because they stop early when nobody reads their output.
• A slow, simple reference model finds more bugs than careful reading. Ours is about a hundred lines of Python.
• Write down what isn't proved. The tool is written in Rattle, a research language that can check proofs, and it is tempting to say "verified" too soon.

It is an experiment, written with an AI coding agent: fixed strings only, Linux on x86-64 only, and not for production, since
Rattle is a research preview. The code, the raw measurements and the limitations are on GitHub:
https://github.com/canblmz1/riftgrep

# Searching gzip files without starting gzip, in a language that can prove things

*Draft. The numbers come from BENCHMARKS.md.*

Old logs are usually gzip files, and most tools treat them as an afterthought. `zgrep` is a shell script that starts a `gzip` and a `grep` for each
file. `rg -z` starts a `gzip` for each file too. If you have one big file, that doesn't matter. If you have thousands of small ones, the cost per
file is nearly everything: `gzip | grep` takes 1.1 s for 256 MB in one file, and 5.5 s for 43 MB in 5,000.

RiftGrep decodes and searches in one process. It is written in Rattle, a research language from Anthropic that looks like Rust and
can check proofs about your code. I wanted to know two things: how much there is to gain, and how far one gets with such a young language when
nearly all the work is tight loops.

| Workload | RiftGrep | Fastest other tool | RiftGrep's speed relative to it | Fastest zgrep |
|---|---:|---:|---:|---:|
| Thousands of small files, few matches | 33.4 ms | `ugrep -z -J4`: 76.3 ms | 2.29× | 2.53 s |
| 32 rotated logs, few matches | 64.3 ms | `xargs -P4 igzip \| grep`: 139 ms | 2.15× | 394 ms |
| One large log, few matches | 153 ms | `rapidgzip -P4 \| grep`: 212 ms | 1.39× | 1.11 s |
| One large log that isn't compressed | 36.5 ms | `rg`: 15.6 ms | 0.43× | 152 ms |

These are medians on an Intel Xeon 6975P-C with 4 threads. The aim was twice the speed of the best alternative. It is reached with thousands of small files and in a few
other workloads, and not in most searches of one large file. On a log that isn't compressed, ripgrep takes 16 ms and RiftGrep 36 ms. [All numbers](https://github.com/canblmz1/riftgrep/blob/main/BENCHMARKS.md) are in the repository.

## The language says no

Rattle's standard library can't start a process. So "no external gzip" wasn't only a goal; there was no other way. It also has no
intrinsics: there are portable vectors, but nothing for carry-less multiplication, which is how a fast CRC-32 usually works on x86.

A gzip file has a CRC-32 of its contents, and a tool that skips it will some day search a damaged file and say "no match". So the checksum
has to be computed, and it has to be fast.

The way out is from a paper by Sam Russell, [Chorba](https://arxiv.org/abs/2412.16398). The remainder of a message doesn't change if you
add a multiple of the CRC's polynomial to it. So if you find a multiple with few terms, you can take a byte off the front and add it in
a few places further on, with exclusive ors alone. I searched for multiples whose terms are all a whole number of bytes apart, so that the folding
needs no shifts either, and found

    1 + x^(8·2215) + x^(8·2866) + x^(8·3006)

Each vector of 32 bytes is combined with those 140, 791 and 3006 bytes before it. The nearest is more than 128 bytes away, so four vectors
can be done at once. In a development build under rustc on my laptop, the checksum went from about 2.5 GB/s to between 5 and 10,
and decoding as a whole became 14% faster.

## Decoding in parts

Rattle comes with a fast DEFLATE decoder among its examples. It decodes a whole stream into one buffer, though, and a search tool
that needs as much memory as the file has contents isn't much use. Making it pause when only a part of the next symbol has arrived, and go on later, was the
hardest part of the project. The price was its contracts, which are about whole streams.

Now each thread has a window of 256 KiB, which fits into the second level of cache. The text is decoded, checksummed and searched while it is still there.

## Five bugs that I liked

**The benchmark that was too good.** ugrep searched 128 MB in 5 ms. It turned out that ugrep and GNU grep notice when their output goes to
`/dev/null`, and stop at the first match, since nobody will see the rest. Look for this in your own benchmarks. Ours write to a file in memory now.

**The endless file name.** A gzip header can have a file name, which ends at a zero byte. My first parser waited for all of the header.
A file whose name never ends took all the memory there was.

**The binary file that depended on the weather.** grep doesn't print lines of binary files. My first rule was "a zero byte before the end of what is in the
window", so for a pipe, the answer depended on how much the writer had written so far.

**The gzip file that wasn't finished.** With `tail -f`-like input, a match should be printed when it arrives. The decoder asked for more input
whenever fewer than 8 bytes were left, since it loads 8 at a time. A complete file of 22 bytes, sent through a pipe that stayed open, was never
searched. Now it decodes every symbol whose bits are there.

**The two symbols that came as one.** The decoder's table gives two symbols at once if both are short. If a stream paused after the first one's bits, the table
said "not enough", and a line that was complete had to wait. That is the same bug again, in a rarer form, and a second AI model found it in a review.

Most other mistakes were found by a model in Python, which has about a hundred lines and no idea of speed, and thousands of random files and options. I would write it
first next time.

## What about the proofs?

Plain Rattle doesn't check bounds at run time: you prove them, or a mistake is undefined behaviour. But Rattle also has a dialect that checks them, as Rust
does, and there the compiler proves by itself that memory stays intact. My fastest loops were first in plain Rattle, unproved, which gave me C's safety with
extra steps. I measured what checked arithmetic costs in rustc's build, and it was at most a tenth of the time on compressed files, and on one processor nothing. So everything moved to the dialect, but for the loops that find lines.

That made the first proof nearly free. The whole program, decoder and threads included, is proved to have no undefined behaviour, and I wrote
nothing by hand for the parts in the dialect.

The second proof was work. The functions that find the string and the lines have contracts, such as "the result is the first place of the
string, or there is none". They compare 32 bytes at a time and turn the outcome into a number with one bit for each byte, so the proofs are about bits: that the
lowest one that is set is the first place that is left to look at, and that `mask & (mask - 1)` clears just that one. I wrote these lemmas while the compiler was still being built, with
only the proof checker. When it was done, it asked 28 questions that it couldn't answer by itself, and the lemmas answered them.

What isn't proved: that the decoder unpacks correctly, and that the program prints the right lines. For that there are tests. And a proof is
worth as much as the checker that accepts it, which is young as well.

## Building a compiler that doesn't exist yet

There are no binaries of Rattle's compiler. It is written in Rattle, and the first one is made by a proof checker that evaluates the compiler's own
source, very slowly. That takes hours, and GitHub ends every job after six. So that it can't lose everything, our workflow
stops, saves its state, and goes on in the next job.

It took about four and a half hours in all. The last two stages compile the compiler with itself, and give the same file, byte for byte.

## Should you use it?

Not in production: Rattle is an unmaintained research preview, and RiftGrep only looks for fixed strings. If you need regular expressions or other
formats, use [ugrep](https://github.com/Genivia/ugrep), which also decompresses by itself and came next for many small files. If your logs aren't compressed, use
[ripgrep](https://github.com/BurntSushi/ripgrep).

But if you look through a lot of `.gz` files and want to see how fast that can be, have a look. The benchmark is a few commands, and I would
like to know where it is slower for you than it is for me.

*Much of the code, the tests and this text was written with an AI coding agent. RiftGrep is an independent project. It isn't made or endorsed by Anthropic.*

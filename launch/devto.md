# DEV

*Draft. The numbers come from BENCHMARKS.md.*

---
title: How to benchmark a grep, and five ways in which I got it wrong
published: false
tags: performance, linux, opensource, benchmarking
canonical_url: the published version of technical-blog.md
---

I wrote [RiftGrep](https://github.com/canblmz1/riftgrep), a tool that searches gzip files. Before I could say that it is fast, I had to find out what
"fast" means, and my first tries were wrong.

**1. Output to /dev/null.** GNU grep and ugrep notice it and stop at the first match. ugrep seemed to search 128 MB in 5 ms. Write to a file in memory
instead, such as one in `/dev/shm`.

**2. Memory of the wrong process.** I started each tool from Python and asked for its peak memory. A child begins its life as a copy of its parent, so I had
measured Python. Then I used `/usr/bin/time -f %M bash -c '...'`, and three tools had exactly the same 3.4 MiB. That was bash. Put `time` right before the program,
and measure `true` too, to know what nothing costs.

**3. Weak opponents.** A shell loop over `gzip -dc | grep` is easy to beat. People in a hurry use `xargs -P`, and `igzip` in place of `gzip`. So the suite has those too, and
ripgrep, ugrep and rapidgzip in newer versions than the distribution's.

**4. Comparing tools that do different things.** One tool prints counts of 0 and another doesn't, one numbers lines and another doesn't. So a tool is only
timed if its output is right.

**5. Letting the tools vote on what is right.** My first check took what most tools printed. In a tie, my own tool won, because it came first in the list. And
a tool that failed at once printed nothing, which is exactly right for a search without matches, so it would have looked very fast. An AI model that reviewed
the code found that. Now a script with none of the tools in it works out the lines, and status and error messages count too.

With all that repaired, on an Intel Xeon 6975P-C with 4 threads: 5,000 small files take 33 ms, `ugrep -z` 7.8.5 76 ms, `rg -z` 16.0.0 805 ms, and `zgrep` 5.9 s, or 2.5 s under `xargs -P4`. One log of 256 MB, compressed to 53.5 MB, takes 153 ms, and `rapidgzip | grep` with four threads 212 ms.
And on a log that isn't compressed, ripgrep takes 16 ms and RiftGrep 36 ms. The [full tables](https://github.com/canblmz1/riftgrep/blob/main/BENCHMARKS.md) have up to twelve ways to do each search, and the raw data.

To try it on your own machine, once you have [built RiftGrep](https://github.com/canblmz1/riftgrep#installation):

```sh
bash benchmarks/install_tools.sh /tmp/tools && export PATH=/tmp/tools/bin:$PATH
python3 benchmarks/generate_datasets.py /tmp/data --public
python3 benchmarks/run.py /tmp/data bazel-bin/crates/riftgrep/riftgrep result.json
```

RiftGrep looks for fixed strings only, runs on x86-64 Linux only, and is written in a language that is a research preview, so please don't use it in production. Much of it,
and of this text, was written with an AI coding agent.

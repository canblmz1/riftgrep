# Benchmarks

The results are in [BENCHMARKS.md](../BENCHMARKS.md), and the raw data in `results/`. This is how to make your own, on Linux.

```sh
bash benchmarks/install_tools.sh /tmp/tools          # Ubuntu; rg, ugrep and rapidgzip, newer than Ubuntu's
export PATH=/tmp/tools/bin:$PATH
python3 benchmarks/generate_datasets.py /tmp/data --public
python3 benchmarks/verify_outputs.py /tmp/data bazel-bin/crates/riftgrep/riftgrep
python3 benchmarks/run.py /tmp/data bazel-bin/crates/riftgrep/riftgrep result.json
python3 benchmarks/report.py result.json --charts charts
```

That program is the one that `bazel build //crates/riftgrep` proves and builds, as [docs/distribution.md](../docs/distribution.md) says. Any other can stand there.
This takes about 40 minutes and 1 GB, and there is [a version of a few minutes](../README.md#measure-it-yourself) with the released program. `--scale 20` makes the generated files a fifth as large, and `--only large-sparse,small-none` picks
workloads.

## What is measured

- **Whole commands**, from the start of a process to its end, as someone at a terminal would wait for them.
- **Every tool with the same options in effect**: fixed strings, file names in the output, no line numbers but where the workload is about
  them. The exact commands are in the raw data.
- **Parallel pipelines too.** For several files, `zgrep` and `igzip | grep` also run under `xargs -P`, as someone in a hurry would do it.
- **Right output first.** A script works out from the files what should be printed, with Python and none of the tools. A tool that
  prints anything else, writes an error or ends with the wrong status isn't timed, and the report says so. Each timed run has to
  end with the same status and the same lines as the run that was checked, and without a message.
- **Output goes to a file in memory**, and not to `/dev/null`. GNU grep and ugrep notice that one and stop at the first match.
- The order of the tools is random in each round, so that a slow phase of the machine hits all alike.
- The report has the median and the median absolute deviation (MAD). The raw data has every run, the commands, and the checksums of
  the files.
- Memory is that of the largest process, by GNU time. For a pipeline it isn't the sum, and the shell that runs the pipeline is one of the processes. The
  report says how much `true` has, which does nothing but load the C library. RiftGrep is static and can have less.
- **Threads can't be compared fairly by their number alone.** A pipeline told to use one thread has two processes that run at the same time,
  and `rg -z` has a `gzip` beside each of its threads. The tables say how many can be busy at once, and how much processor time all of
  them took together. A single file gives RiftGrep and ugrep only one thread's work, whatever `-j` says.
- With `--cold`, the page cache is dropped before each run, which needs `sudo`.

## How results are published

The workflow [rattle.yml](../.github/workflows/rattle.yml) measures the proved program. Its raw data goes to `results/` unchanged, as `NAME-warm.json` and
`NAME-cold.json`. `publish.py NAME` then writes the tables and charts of the README and of BENCHMARKS.md, so nobody types a number there. `check_results.py RIFTGREP`
says whether the results are complete and of this very program, and a release needs that.

## The files

`generate_datasets.py` makes the same files each time for the same `--seed`, `--scale` and version of zlib, and writes their checksums
to `manifest.json`. `run.py` checks them before it starts, and searches those files only.

| Folder | Contents at scale 100 |
|---|---|
| `small` | 5,000 logs of 4 to 13 KB |
| `rotated` | 32 logs of 8 MB |
| `large`, `large-fast`, `plain` | One log of 256 MB: compressed with level 6, with level 1, and not at all. The last isn't what RiftGrep is for, so it is a good place for it to lose. There, `grep`, `rg` and `ugrep` run without `-z` too. |
| `mixed` | 16 logs of 8 MB, half of them not compressed |
| `long-lines` | 128 MB of JSON in lines of about 1 MB |
| `utf8` | 64 MB of Turkish and Chinese words |
| `wikipedia` | An hour of [page views](https://dumps.wikimedia.org/other/pageviews/readme.html), which Wikimedia puts in the public domain |
| `github` | An hour of GitHub's public events, from [GH Archive](https://www.gharchive.org/) |
| `nasa` | [NASA's web server log of July 1995](https://ita.ee.lbl.gov/html/contrib/NASA-HTTP.html), if its host answers |

## What to be careful with

- The generated logs compress better than many real ones, about 5 to 1. Decoders are faster on such data.
- GitHub's runners are virtual machines with neighbours. Compare tools within a run, not runs with each other.
- `igzip` and `rapidgzip` don't search. They stand for the fastest pipelines that one can build from ready parts.

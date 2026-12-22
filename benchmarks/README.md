# Benchmarks

The results are in [BENCHMARKS.md](../BENCHMARKS.md), and the raw data in `results/`. This is how to make your own, on Linux.

```sh
bash benchmarks/install_tools.sh /tmp/tools          # Ubuntu; rg, ugrep and rapidgzip in the newest versions
export PATH=/tmp/tools/bin:$PATH
python3 benchmarks/generate_datasets.py /tmp/data --public
python3 benchmarks/verify_outputs.py /tmp/data build/riftgrep
python3 benchmarks/run.py /tmp/data build/riftgrep result.json
python3 benchmarks/report.py result.json --charts charts
```

This takes about 20 minutes and 1 GB. `--scale 20` makes the generated files a fifth as large, and `--only large-sparse,small-none` picks
workloads.

## What is measured

- **Whole commands**, from the start of a process to its end, as someone at a terminal would wait for them.
- **Every tool with the same options in effect**: fixed strings, file names in the output, no line numbers but where the workload is about
  them. The exact commands are in the raw data.
- **Parallel pipelines too.** For several files, `zgrep` and `igzip | grep` also run under `xargs -P`, as someone in a hurry would do it.
- **Equal output first.** A tool whose lines differ from what most print isn't timed, and the report says so.
- **Output goes to a file in memory**, and not to `/dev/null`. GNU grep and ugrep notice that one and stop at the first match.
- The order of the tools is random in each round, so that a slow phase of the machine hits all alike.
- The report has the median and the median absolute deviation (MAD). The raw data has every run.
- Memory is that of the largest process, by GNU time. For a pipeline it isn't the sum.
- With `--cold`, the page cache is dropped before each run, which needs `sudo`.

## The files

`generate_datasets.py` makes the same files each time for the same `--seed` and `--scale`, and writes their checksums to `manifest.json`.

| Folder | Contents at scale 100 |
|---|---|
| `small` | 5,000 logs of 4 to 13 KB |
| `rotated` | 32 logs of 8 MB |
| `large`, `large-fast` | One log of 256 MB, compressed with levels 6 and 1 |
| `mixed` | 16 logs of 8 MB, half of them not compressed |
| `long-lines` | 128 MB of JSON in lines of about 1 MB |
| `utf8` | 64 MB of Turkish and Chinese words |
| `wikipedia` | An hour of [page views](https://dumps.wikimedia.org/other/pageviews/readme.html), which Wikimedia puts in the public domain |
| `github` | An hour of GitHub's public events, from [GH Archive](https://www.gharchive.org/) |
| `nasa` | [NASA's web server log of July 1995](https://ita.ee.lbl.gov/html/contrib/NASA-HTTP.html), if its host answers |

## What to be careful with

- The generated logs compress better than many real ones, about 5 to 1. Decoders are faster on such data.
- GitHub's runners are virtual machines with neighbours. Compare tools within a run, not runs with each other.
- `igzip` and `rapidgzip` don't search. They stand for the fastest pipelines that one can build from ready parts. In a pipeline, `grep` runs
  at the same time on another processor, which the tables show as "1 + 1" threads.

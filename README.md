<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo-light.svg" alt="RiftGrep" width="420">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/canblmz1/riftgrep/actions/workflows/checks.yml"><img src="https://github.com/canblmz1/riftgrep/actions/workflows/checks.yml/badge.svg" alt="Checks"></a>
</p>

**RiftGrep searches gzip-compressed logs in place, without starting a `gzip` for each file or unpacking anything to disk.**

<p align="center">
  <img src="assets/demo.gif" alt="A terminal: zgrep and riftgrep search the same 5,000 compressed logs" width="830">
</p>

<sub>5,000 small logs on a GitHub runner (AMD EPYC 9V74, 4 threads), [recorded](assets/record_demo.py) from the released program at its real speed; only the
typing is made up. This is the case that suits RiftGrep best, and zgrep isn't the fastest rival: [ugrep](https://github.com/Genivia/ugrep) is, and the
[results](#results) have it too.</sub>

> [!IMPORTANT]
> - It runs only on **x86-64 Linux with AVX2** (Intel since Haswell, AMD since Zen).
> - It finds **fixed strings only, no regular expressions**.

It is a small command-line tool for Linux, written in [Rattle](https://github.com/anthropics/rattle), a new language in the style of Rust whose
compiler can check proofs. Rattle is a research preview, and so is this: **please don't use it in production.**

## Try it

One command, without root and without installing anything:

```sh
curl -fsSL https://raw.githubusercontent.com/canblmz1/riftgrep/main/examples/try.sh | sh
```

[The script](examples/try.sh) downloads the release to a temporary folder, checks it, makes 1,000 compressed logs, searches them with RiftGrep and
with zgrep, and deletes the folder again.

## Results

<!-- results -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benchmarks/charts/readme-dark.svg">
  <img src="benchmarks/charts/readme-light.svg" alt="Median times of the fastest configuration of each tool" width="776">
</picture>

| Workload | RiftGrep | Fastest other tool | RiftGrep's speed relative to it | Fastest zgrep |
|---|---:|---:|---:|---:|
| Thousands of small files, few matches | 33.4 ms | `ugrep -z -J4`: 76.3 ms | 2.29× | 2.53 s |
| 32 rotated logs, few matches | 64.3 ms | `xargs -P4 igzip \| grep`: 139 ms | 2.15× | 394 ms |
| One large log, few matches | 153 ms | `rapidgzip -P4 \| grep`: 212 ms | 1.39× | 1.11 s |
| One large log that isn't compressed | 36.5 ms | `rg`: 15.6 ms | 0.43× | 152 ms |

Medians of 10 runs of the whole command, each tool with its fastest number of threads, files in the page cache. Intel(R) Xeon(R) 6975P-C, 4 threads, 15 GiB, Ubuntu 24.04.5 LTS. Versions: grep 3.11, gzip 1.12, rg 16.0.0, ugrep 7.8.5, igzip 2.31.0, rapidgzip 0.17.0.

[BENCHMARKS.md](BENCHMARKS.md) has all 17 workloads on 2 machines, and what these numbers can't say.
<!-- /results -->

### Measure it yourself

On Ubuntu, with `riftgrep` [installed](#installation). The first script uses `sudo apt-get` and gets the other tools, and all of it takes a few minutes:

```sh
git clone https://github.com/canblmz1/riftgrep && cd riftgrep
bash benchmarks/install_tools.sh /tmp/tools
export PATH=/tmp/tools/bin:$PATH
python3 benchmarks/generate_datasets.py /tmp/data --scale 20
python3 benchmarks/run.py /tmp/data "$(command -v riftgrep)" result.json --only small-sparse,rotated-sparse,large-sparse,plain-sparse
```

These files are a fifth as large as those above. [benchmarks/README.md](benchmarks/README.md) has the commands for the full run.

## Installation

The binary is static, so it needs no libraries.

```sh
base=https://github.com/canblmz1/riftgrep/releases/download/v0.1.0
curl -LO $base/riftgrep-0.1.0-x86_64-linux.tar.gz -LO $base/SHA256SUMS
sha256sum -c --ignore-missing SHA256SUMS
tar xzf riftgrep-0.1.0-x86_64-linux.tar.gz
sudo install riftgrep-0.1.0-x86_64-linux/riftgrep /usr/local/bin/
```

For Debian and Ubuntu there is also [a package](https://github.com/canblmz1/riftgrep/releases/tag/v0.1.0), without dependencies: `sudo apt install ./riftgrep_0.1.0_amd64.deb`.
To build it from source, one has to build its compiler first, which takes hours: [docs/distribution.md](docs/distribution.md) has the commands.

## Quick start

```sh
riftgrep ERROR /var/log/nginx/*.gz        # some files
riftgrep ERROR /var/log/nginx             # a folder, compressed and plain files alike
kubectl logs web-0 | riftgrep timeout     # standard input, compressed or not
```

Files are recognized as gzip by their first bytes, whatever they are called.

## Examples

Count the matching lines of each file:

```console
$ riftgrep -c ERROR rotated/service.log.0[0-3].gz
rotated/service.log.00.gz:90
rotated/service.log.01.gz:97
rotated/service.log.02.gz:95
rotated/service.log.03.gz:77
```

Show line numbers, which count the lines of the unpacked text:

```console
$ riftgrep -n "deadline exceeded" rotated/service.log.00.gz
1414:2025-10-09T08:53:47.457Z web-10 ERROR request id=aa66845613ea path=/api/v1/orders status=500 took=331ms deadline exceeded
...
```

| To | Use |
|---|---|
| look for text with special characters | `riftgrep -F 'GET /a?b=[1]' access.log.gz` |
| look for one of several strings | `riftgrep -e ERROR -e FATAL logs/` |
| ignore the case of ASCII letters | `riftgrep -i "connection reset" logs/` |
| get only the names of files | `riftgrep -l OutOfMemory logs/` |
| ask in a script whether there is a match | `if riftgrep -q FATAL logs/; then ...` |
| feed another program | `riftgrep --json ERROR logs/ \| jq ...` |
| use fewer processors | `riftgrep -j 2 ERROR logs/` |

`riftgrep --help` lists the options. The status is 0 if a line was selected, 1 if none was, and 2 after an error. With `-q`, a match counts for more
than an error. If the program that reads the output stops early, the status is 141, as for grep in a shell.

## Why

Old logs are nearly always gzip files, and most tools treat them as an afterthought. `zgrep` starts three processes for each file, and `rg -z`
starts one. With thousands of small files, such costs are nearly all of the time: `gzip | grep` takes 1.1 s for 256 MB in one file, and 5.5 s for 43 MB in 5,000.
Pipelines also lose the file names. ugrep does decompress by itself, and comes next with many small files.

RiftGrep does one thing: it decodes gzip and searches the decoded text in the same thread and the same buffer, while it is still in the
processor's cache. The second reason is curiosity: how far does a language with proofs get in a program whose work is all tight loops?

## Architecture

```
 paths ─ walk ─ files ─┬─ thread 1 ─ reader ─ gunzip ─ window ─ search ─ output ─┐
                       ├─ thread 2 ─  ...                                        ├─ in order ─ stdout
                       └─ thread n ─  ...                                        ┘
```

- **Decoding**: the DEFLATE decoder of Rattle's zlib example, changed to work in parts. Its tables give several symbols for one lookup.
- **Checksums**: the CRC-32 of each member that is read to its end is checked. Rattle has no carry-less multiplication, so it is folded with exclusive ors over a sparse multiple of
  the polynomial.
- **Searching**: 32 places at a time, by the two bytes of the pattern that logs have least often.
- **Memory**: for each thread, 128 KiB of input, 256 KiB of decoded text, which grow only for longer lines, up to 1 GiB, and the decoder's tables. Output that waits
  for its turn takes at most 16 MiB. The names in the folders that are being searched come on top.
- **Output**: in the same order for any number of threads.

[docs/architecture.md](docs/architecture.md) goes further, and [DECISIONS.md](DECISIONS.md) has the reasons and what was rejected.

## Compatibility

| | RiftGrep | zgrep | ripgrep `-z` | ugrep `-z` |
|---|---|---|---|---|
| gzip, also with several members | Yes | Yes | Yes | Yes |
| bzip2, xz, zstd and others | No | No | Yes | Yes |
| Regular expressions | **No** | Yes | Yes | Yes |
| Context lines (`-A`, `-B`, `-C`) | No | Yes | Yes | Yes |
| Ignore files such as `.gitignore` | No | No | Yes | Optional |
| Several files at once | Yes | No | Yes | Yes |
| Compressed standard input | Yes | Yes | No | Yes |
| The same order for any number of threads | Yes | One thread | Only with `--sort`, on one thread | Optional |
| Systems | x86-64 Linux with AVX2 | Nearly all | Nearly all | Nearly all |

Options that exist mean what they mean in grep. That doesn't make RiftGrep a replacement for any of these.
[docs/competitors.md](docs/competitors.md) lists the differences that we know of, with links into the sources.

## How it is measured

Whole commands are timed, from start to end, with their output going to a file in memory. A tool is timed only if it prints what a separate
script works out from the files. The files are generated from a fixed seed, plus public logs. Tools run in random order, and the reports have medians and their spread.
[benchmarks/README.md](benchmarks/README.md) has the commands to do it yourself.

## What is verified

[docs/verification.md](docs/verification.md) says of each part what is proved, what is checked at run time and what is only tested. In short:

- **Proved of the whole program**: it has no undefined behaviour. The contents of a file, however damaged, can't make it corrupt memory. It can still stop with an error.
- **Proved of the search kernels**: the one for strings returns the first place or says that there is none, and those for lines find and count them correctly.
- **Only tested**: everything else, such as that the decoder unpacks correctly, that the right lines are printed, and that options do what they say. The tests compare with zgrep, grep, Python's zlib
  and a small model, on random files, random options and damaged files.

The proofs rest on Rattle's proof checker, its front end and its models of x86 and Linux, which are young, and on assumptions about the machine, such as that
nobody makes the program open its own memory in `/proc`. So this isn't a verified grep, and the warning above stands.

## Limitations

- It looks for fixed strings only. A pattern with regular expression syntax is an error without `-F`, and not a silent mismatch.
- For logs that aren't compressed, use [ripgrep](https://github.com/BurntSushi/ripgrep). For one of 256 MB, it took 16 ms, and RiftGrep 36 ms.
- It searches plain text and gzip, and unpacks no other format. Each file is searched by one thread, while rapidgzip can use all processors
  for a large one.
- It notices that a file is also its own output, as in `riftgrep x log >> log`, only if `/proc` is there.
- `-i` ignores the case of ASCII letters, and not of others such as `İ` and `ı`.
- The compiler is a research preview that isn't maintained and has known bugs. RiftGrep has had no security audit. Don't run it on hostile
  files where that matters: [SECURITY.md](SECURITY.md).

## Contributing

Most of the code can be worked on without Rattle's compiler, since a script turns it into Rust for tests. [CONTRIBUTING.md](CONTRIBUTING.md) explains
how, and [ROADMAP.md](ROADMAP.md) has what would help most. The most useful report is a file on which RiftGrep and zgrep disagree.

## License

[Apache License 2.0](LICENSE). The decoder comes from Rattle's zlib example, and [NOTICE](NOTICE) names all that RiftGrep builds on. This is an
independent project. It isn't made or endorsed by Anthropic.

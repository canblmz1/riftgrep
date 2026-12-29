# Benchmarks

What was measured is the program that comes out of the proof. `riftgrep_sha256` in the raw data is its hash, and the release workflow refuses to package another one.
Each command ran as a whole, with its output going to a file in memory, and was timed only if it printed the right lines.
[benchmarks/README.md](benchmarks/README.md) has the method, the files and the commands to repeat it, and there is
[a version of a few minutes](README.md#measure-it-yourself).

## What they show

- **On compressed files, RiftGrep was the fastest of these tools in every workload**, 1.2 to 2.7 times as fast as the next one. The aim was twice as fast. That
  was reached in 5 of 15 workloads on the AMD EPYC 7763 and 4 of 14 on the Intel Xeon 6975P-C, mostly in those with many files.
- In the folder where half of the logs are plain, it was 3.4 to 3.7 times as fast as the next one. Fewer tools compete there, since `igzip` and `rapidgzip` read
  no plain files.
- **On text that isn't compressed, ripgrep wins**, by a factor of 2.1 to 2.3. It maps the file into memory, which Rattle's library can't do.
- `zgrep` takes 3.1 to 7.8 times as long for a single file. For thousands of small ones it is 176 to 180 times, or 76 to 84 times with `xargs -P`. What counts there is
  the cost per file, such as starting processes: `gzip | grep` takes 1.1 to 1.3 s for 256 MB in one file, and 5.5 to 9.8 s for 43 MB in 5,000 files.
- A single file is searched by one thread. The next tool there is mostly `rapidgzip | grep`, which decodes on four threads and takes 3.2 to 5.5 times as
  much processor time. With more processors than these machines have, it may well win. That wasn't measured.
- When files have to come from the disk, the lead is mostly smaller: 1.4 to 2.0 times as fast as the next tool.
- The largest process of RiftGrep had 0.8 to 2.4 MiB of memory, that of `ugrep -z` 6.2 to 8.3 and that of `rg -z` 5.1 to 8.7. `true`, which does nothing but load the C
  library, has 1.2 to 1.3.

<!-- results -->
## Intel(R) Xeon(R) 6975P-C, 4 threads, 15 GiB, Ubuntu 24.04.5 LTS

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benchmarks/charts/2026-12-23-xeon-6975p-c-dark.svg">
  <img src="benchmarks/charts/2026-12-23-xeon-6975p-c-light.svg" alt="Median times of the fastest configuration of each tool" width="776">
</picture>

### Files in the page cache

| Workload | RiftGrep | Fastest other tool | RiftGrep's speed relative to it | Fastest zgrep |
|---|---:|---:|---:|---:|
| Thousands of small files, few matches | 33.4 ms | `ugrep -z -J4`: 76.3 ms | 2.29× | 2.53 s |
| Thousands of small files, no match | 33.2 ms | `ugrep -z -J4`: 77.1 ms | 2.32× | 2.54 s |
| 32 rotated logs, few matches | 64.3 ms | `xargs -P4 igzip \| grep`: 139 ms | 2.15× | 394 ms |
| 32 rotated logs, count of 1 in 100 lines | 64.3 ms | `xargs -P4 igzip \| grep`: 118 ms | 1.84× | 375 ms |
| One large log, no match | 152 ms | `rapidgzip -P4 \| grep`: 199 ms | 1.31× | 1.11 s |
| One large log, few matches | 153 ms | `rapidgzip -P4 \| grep`: 212 ms | 1.39× | 1.11 s |
| One large log, every line matches | 296 ms | `rapidgzip -P4 \| grep`: 439 ms | 1.48× | 1.12 s |
| One large log, line numbers | 170 ms | `rapidgzip -P4 \| grep`: 200 ms | 1.18× | 1.11 s |
| One large log, ignoring case | 164 ms | `rapidgzip -P4 \| grep`: 350 ms | 2.14× | 1.12 s |
| One large log compressed with level 1 | 154 ms | `rapidgzip -P4 \| grep`: 226 ms | 1.47× | 1.20 s |
| 8 compressed and 8 plain logs | 21.7 ms | `ugrep -z -J4`: 80.0 ms | 3.69× | 136 ms |
| One large log that isn't compressed | 36.5 ms | `rg`: 15.6 ms | 0.43× | 152 ms |
| Lines of 1 MB | 78.5 ms | `rapidgzip -P4 \| grep`: 136 ms | 1.74× | 594 ms |
| Turkish and Chinese text | 42.1 ms | `igzip \| grep`: 70.9 ms | 1.68× | 234 ms |
| An hour of Wikipedia's page views | 177 ms | `rapidgzip -P4 \| grep`: 228 ms | 1.29× | 1.14 s |
| An hour of GitHub's public events, in JSON | 385 ms | `rapidgzip -P4 \| grep`: 453 ms | 1.18× | 2.27 s |

### Files read from the disk

| Workload | RiftGrep | Fastest other tool | RiftGrep's speed relative to it | Fastest zgrep |
|---|---:|---:|---:|---:|
| Thousands of small files, few matches | 153 ms | `ugrep -z -J4`: 214 ms | 1.39× | 2.67 s |
| 32 rotated logs, few matches | 94.9 ms | `xargs -P4 igzip \| grep`: 176 ms | 1.85× | 436 ms |
| One large log, few matches | 186 ms | `rapidgzip -P4 \| grep`: 262 ms | 1.40× | 1.20 s |

All tools, with their spread, processor time and memory: [2026-12-23-xeon-6975p-c-warm](benchmarks/results/2026-12-23-xeon-6975p-c-warm.md) and [2026-12-23-xeon-6975p-c-cold](benchmarks/results/2026-12-23-xeon-6975p-c-cold.md). The raw data is beside them. Versions: grep 3.11, gzip 1.12, rg 16.0.0, ugrep 7.8.5, igzip 2.31.0, rapidgzip 0.17.0.

## AMD EPYC 7763 64-Core Processor, 4 threads, 16 GiB, Ubuntu 24.04.5 LTS

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benchmarks/charts/2026-12-23-epyc-7763-dark.svg">
  <img src="benchmarks/charts/2026-12-23-epyc-7763-light.svg" alt="Median times of the fastest configuration of each tool" width="776">
</picture>

### Files in the page cache

| Workload | RiftGrep | Fastest other tool | RiftGrep's speed relative to it | Fastest zgrep |
|---|---:|---:|---:|---:|
| Thousands of small files, few matches | 53.5 ms | `ugrep -z -J4`: 146 ms | 2.74× | 4.49 s |
| Thousands of small files, no match | 53.6 ms | `ugrep -z -J4`: 146 ms | 2.73× | 4.52 s |
| 32 rotated logs, few matches | 89.1 ms | `xargs -P4 igzip \| grep`: 201 ms | 2.26× | 606 ms |
| 32 rotated logs, count of 1 in 100 lines | 89.2 ms | `xargs -P4 igzip \| grep`: 181 ms | 2.03× | 584 ms |
| One large log, no match | 194 ms | `rapidgzip -P4 \| grep`: 258 ms | 1.33× | 1.29 s |
| One large log, few matches | 193 ms | `rapidgzip -P4 \| grep`: 277 ms | 1.43× | 1.30 s |
| One large log, every line matches | 430 ms | `rapidgzip -P4 \| grep`: 648 ms | 1.51× | 1.33 s |
| One large log, line numbers | 217 ms | `rapidgzip -P4 \| grep`: 258 ms | 1.19× | 1.30 s |
| One large log, ignoring case | 208 ms | `rapidgzip -P4 \| grep`: 431 ms | 2.07× | 1.31 s |
| One large log compressed with level 1 | 198 ms | `rapidgzip -P4 \| grep`: 296 ms | 1.50× | 1.41 s |
| 8 compressed and 8 plain logs | 30.1 ms | `ugrep -z -J4`: 103 ms | 3.41× | 191 ms |
| One large log that isn't compressed | 34.9 ms | `rg`: 17.0 ms | 0.49× | 139 ms |
| Lines of 1 MB | 104 ms | `rapidgzip -P4 \| grep`: 187 ms | 1.80× | 687 ms |
| Turkish and Chinese text | 53.0 ms | `igzip \| grep`: 78.5 ms | 1.48× | 277 ms |
| NASA's web server log of July 1995 | 133 ms | `igzip \| grep`: 207 ms | 1.56× | 804 ms |
| An hour of Wikipedia's page views | 229 ms | `rapidgzip -P4 \| grep`: 288 ms | 1.26× | 1.31 s |
| An hour of GitHub's public events, in JSON | 474 ms | `rapidgzip -P4 \| grep`: 597 ms | 1.26× | 2.70 s |

### Files read from the disk

| Workload | RiftGrep | Fastest other tool | RiftGrep's speed relative to it | Fastest zgrep |
|---|---:|---:|---:|---:|
| Thousands of small files, few matches | 303 ms | `ugrep -z -J4`: 421 ms | 1.39× | 4.78 s |
| 32 rotated logs, few matches | 111 ms | `xargs -P4 igzip \| grep`: 224 ms | 2.02× | 610 ms |
| One large log, few matches | 224 ms | `rapidgzip -P4 \| grep`: 311 ms | 1.39× | 1.35 s |

All tools, with their spread, processor time and memory: [2026-12-23-epyc-7763-warm](benchmarks/results/2026-12-23-epyc-7763-warm.md) and [2026-12-23-epyc-7763-cold](benchmarks/results/2026-12-23-epyc-7763-cold.md). The raw data is beside them. Versions: grep 3.11, gzip 1.12, rg 16.0.0, ugrep 7.8.5, igzip 2.31.0, rapidgzip 0.17.0.
<!-- /results -->

## What these numbers can't say

- The machines are GitHub's runners, which are virtual and share their hardware. Compare tools within a table, and not tables with each other.
- Most of the logs are generated. They compress about 5 to 1, and real logs differ.
- Several workloads have few matches or none, since that is how one searches old logs. The more lines a tool prints, the more its output costs.
- A tool is shown with its fastest number of threads. How much processor time that took is in the full tables.
- NASA's log is missing on the Intel machine, since its host didn't answer on that run.
- `zgrep`, GNU grep and gzip are the versions of Ubuntu 24.04, as most people have them. ripgrep, ugrep and rapidgzip are newer: `benchmarks/install_tools.sh` pins them.

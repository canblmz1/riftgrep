# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/). Nothing has been released yet.

## 0.1.0 (not released yet)

### Added

- Search in gzip files, plain files, directories and standard input for fixed strings, in one process
- `-e`, `-F`, `-i`, `-v`, `-c`, `-l`, `-L`, `-q`, `-n`, `-H`, `-h`, `-m`, `-a`, `-Z`, `-s`, `-j` and `--json`
- Output in the same order for any number of threads
- A gzip decoder that works in bounded memory and checks each member's checksum and length, and the header's checksum
- Proofs that the program has no undefined behaviour, and that the search kernels for strings and lines are right, end and don't panic

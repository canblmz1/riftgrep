# Roadmap

What would help most, in this order. There are no dates.

## Next

- Contracts for the parts that are proved safe but not right: the CRC-32, and then the decoder.
  [docs/verification.md](docs/verification.md) has the state.
- Regular expressions, on top of the same reader and window
- `-A`, `-B`, `-C`, `-o`, `-w`, `-x`, and `-f FILE`

## Later

- Decoding and searching one large file on two threads, and then on many, as rapidgzip does
- zstd, which newer logs use more and more
- `--include` and `--exclude`
- An index of places to start from, for repeated searches in the same large files

## Not planned

- Complete compatibility with ripgrep or GNU grep. Where an option has the same name, it means the same.
- Other systems than x86-64 Linux, until Rattle supports them

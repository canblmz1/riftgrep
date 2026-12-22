# Architecture

```
 paths ─ walk ─ files ─┬─ thread 1 ─ reader ─ gunzip ─ window ─ search ─ output ─┐
                       ├─ thread 2 ─  ...                                        ├─ in order ─ stdout
                       └─ thread n ─  ...                                        ┘
```

| Crate | What it does | Kind of Rattle |
|---|---|---|
| `third_party/rattle-zlib/{bytes,common,inflate}` | Decodes DEFLATE. From Rattle's zlib example; `stream.rt` is ours and makes it stop and go on | Rust dialect |
| `crates/gunzip` | gzip members, headers, trailers and CRC-32 | Rust dialect |
| `crates/scan` | Finds strings and newlines with vectors | `needle.rt`: Rust dialect; `lines.rt`: plain, with contracts |
| `crates/riftgrep` | Command line, files, threads and output | Rust dialect |

**Why two kinds.** In plain Rattle, a bound is either proved or not checked at all. In the dialect it is checked at run time, so a
mistake ends the program and doesn't corrupt memory. So whatever isn't proved belongs in the dialect, above all the decoder, which reads
files from anywhere. The checks cost less than the noise of our measurements. [verification.md](verification.md) says what is proved.

## A file's way

1. `reader` opens the file and reads up to 128 KiB. If it starts with `1f 8b`, it is gzip, whatever its name is.
2. `Gunzip::advance` decodes into the window until the window is full or the input runs out, and says which. It keeps its
   place in the stream, down to the bit, so that both can be any size.
3. `search` looks at the whole lines in the window. A line that isn't complete stays for the next turn.
4. The window's front is dropped, but for the unfinished line and the 32 KiB that matches may reach back to.

The window has 256 KiB: large enough to make turns rare, and small enough for the second level of cache. If a line fills
it, it doubles, up to 1 GiB. Everything else has a fixed size. A header's name, comment and extra field are skipped as
they arrive, since a file could make them endless.

Members follow each other without a gap, so a line may start in one and end in the next. A match can't reach back into an
earlier member, which the decoder ensures by giving each member a window that starts at its own output.

## Searching

A string is looked for by its two rarest bytes, by a fixed guess at how common bytes are. Two vectors of 32 bytes give the
places where both match, and only those are compared in full. Lines are found around a match, not before, so text without
matches is never split into lines. Newlines are counted only for `-n` and `--json`, and only up to what is printed.

## Threads and order

Each thread takes the next file from the walk, which lists a directory only when it gets there. So a large tree gives its first
results early, and its paths aren't all in memory. The output is in the order of the files, whatever the number of threads,
because of one rule: only the file whose turn it is may write.

- A file that is searched before its turn leaves its output in a queue of at most 16 MiB.
- One whose output grows past 1 MiB before its turn waits, and then writes directly.

The file whose turn it is always has a thread, since files are taken in order. So the wait ends, and memory is bounded by
the threads and not by the output.

One gzip stream is decoded by one thread. Decoding one stream on many cores, as rapidgzip does, is possible future work.

## Streams

From a pipe, more may take long to come. As soon as the window has a whole line, it is searched, and what was found is written
at the end of the file or after 64 KiB. With `-q`, `-l` or `-m`, a search ends at the line that decides it, even if the pipe stays open.

## Damage

A decoder's problem comes with the output so far. That is searched and printed, a message goes to standard error, and
the status is 2. The checksum comes after the contents, so lines of a damaged file may already be out when it is found.
zgrep has the same limit, and any tool that doesn't store the whole file first.

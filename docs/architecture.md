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
files from anywhere. In a first measurement with rustc, on one laptop, the checks cost less than its noise
([decision 3](../DECISIONS.md)). [verification.md](verification.md) says what is proved.

## A file's way

1. `reader` opens the file and reads up to 128 KiB. If it starts with `1f 8b`, it is gzip, whatever its name is.
2. `Gunzip::advance` decodes into the window until the window is full or the input runs out, and says which. It keeps its
   place in the stream, down to the bit, so that both can be any size.
3. `search` looks at the whole lines in the window. A line that isn't complete stays for the next turn.
4. The window's front is dropped, but for the unfinished line and the 32 KiB that matches may reach back to.

The window has 256 KiB: large enough to make turns rare, and small enough for the second level of cache. If a line fills
it, it doubles, up to 1 GiB and a few hundred bytes of room for the decoder. A longer line is an error. Everything else has a fixed size. A header's name, comment and extra field are skipped as
they arrive, since a file could make them endless.

Members follow each other without a gap, so a line may start in one and end in the next. A match can't reach back into an
earlier member, which the decoder ensures by giving each member a window that starts at its own output.

## Searching

A string is looked for by its two rarest bytes, by a fixed guess at how common bytes are. Two vectors of 32 bytes give the
places where both match, and only those are compared in full. Lines are found around a match, not before, so text without
matches is never split into lines. Newlines are counted only for `-n` and `--json`, and only up to what is printed.

## Threads and order

Each thread takes the next file from the walk, which lists a directory only when it gets there. So a large tree gives its first
results early, and its paths aren't all in memory. Those of one directory are, with those of its parents that are still to come, since they are sorted: a million
files in one directory take about as much memory as `ls` needs for them. The output is in the order of the files, whatever the number of threads,
because of one rule: only the file whose turn it is may write.

- A file that is searched before its turn leaves its output in a queue of at most 16 MiB. A file without output takes a small place there
  too, or a slow first file and a million empty ones would fill the memory.
- One that finds more than 1 MiB of output at a time before its turn waits, and then writes directly.
- A stream leaves what it has in the queue before each read that may take long, and whoever ends the file before it writes that. Only the queue's 16 MiB
  limit how much this can become.

The file whose turn it is always has a thread, since files are taken in order. So the wait ends, and the output's memory is bounded by
the threads and not by its size.

One gzip stream is decoded by one thread. Decoding one stream on many cores, as rapidgzip does, is possible future work.

## Streams

From a pipe, more may take long to come. As soon as the window has a whole line, it is searched, and what was found is written at once. The decoder
takes every symbol whose bits are there, so this holds for compressed input too. With `-q`, `-l` or `-m`, a search ends at the line that
decides it, even if the pipe stays open.

How a pipe's contents come in parts must not change the answer. So the rule that a zero byte in the first 64 KiB makes a file binary is for files
only, since for a pipe one would have to wait for that much. A zero byte in a line that would be printed counts for both.

## Its own output

`riftgrep x log >> log` would feed itself for ever. So a file is an error if it is also the standard output, which device and inode tell. With
`-c`, `-l` and `-q` it isn't, as for grep: they write a line for each file at most, so it ends. Rattle's
library gives these only for a path, so they are asked of `/proc/self/fd/1`. Without `/proc`, this protection is missing.

## Damage

A decoder's problem comes with the output so far. That is searched and printed, a message goes to standard error, and
the status is 2. The checksum comes after the contents, so lines of a damaged file may already be out when it is found.
If a search ends early, as with `-m`, damage further on in the file isn't noticed. How far on is the same for each run: the window starts at the
same size for every file.
zgrep has the same limit, and any tool that doesn't store the whole file first.

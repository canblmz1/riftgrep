# Other tools

What they do, from their sources. The passages on ripgrep, ugrep and zgrep that decide the comparison were checked
against the linked lines on 2026-12-22. Measurements are in [BENCHMARKS.md](../BENCHMARKS.md).

| Tool | Decompression | Work per compressed file | Searches files in parallel | Recognizes gzip by contents |
|---|---|---|---|---|
| **RiftGrep** | Its own decoder, in-process | Nothing but the file | Yes | Yes, also on standard input |
| [zgrep](https://www.gnu.org/software/gzip/) | `gzip` | A subshell, a `gzip` and a `grep` | No | Yes |
| [ripgrep -z](https://github.com/BurntSushi/ripgrep) | `gzip` | A `gzip` | Yes | By name, and in newer versions by contents. Not on standard input. |
| [ugrep -z](https://github.com/Genivia/ugrep) | zlib, in-process | A pipe between two threads | Yes | Yes |
| `gzip -dc \| grep` | `gzip` | A `gzip` and a `grep` | Only with `xargs -P` or alike | Yes |
| [igzip](https://github.com/intel/isa-l) `-dc \| grep` | ISA-L, very fast | An `igzip` and a `grep` | The same | Yes |
| [rapidgzip](https://github.com/mxmlnkn/rapidgzip) `-dc \| grep` | One file on many cores | Two processes | Within a file | Yes |

## ripgrep

It starts `gzip -d -c` for each file ([decompress.rs](https://github.com/BurntSushi/ripgrep/blob/3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f/crates/cli/src/decompress.rs#L597),
[process.rs](https://github.com/BurntSushi/ripgrep/blob/3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f/crates/cli/src/process.rs#L104-L117)).
Standard input isn't decompressed ([search.rs](https://github.com/BurntSushi/ripgrep/blob/3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f/crates/core/search.rs#L258)).
It has regular expressions, ignore files, file types, encodings and many output options that RiftGrep doesn't, and on
uncompressed files it is among the fastest there are. [Issue 1402](https://github.com/BurntSushi/ripgrep/issues/1402) is a
report that `find | xargs zgrep` was faster on compressed logs, which the maintainer couldn't reproduce.

## ugrep

It links zlib, and by default inflates in a second thread that writes to a pipe
([zstream.hpp](https://github.com/Genivia/ugrep/blob/f2cc252c011460f6c75b1fb591813b4b6b59c225/src/zstream.hpp#L1431-L1445),
[ugrep.cpp](https://github.com/Genivia/ugrep/blob/f2cc252c011460f6c75b1fb591813b4b6b59c225/src/ugrep.cpp#L3501-L3534)).
It also reads bzip2, xz, lz4, zstd, brotli, zip, tar and more. Of the tools here, it is the closest to RiftGrep in design
and the one that matters most in a comparison.

## GNU zgrep

A shell script that runs one `gzip | grep` after another
([zgrep.in](https://github.com/gnu-mirror-unofficial/gzip/blob/master/zgrep.in#L197-L252)). It is installed nearly
everywhere, and accepts grep's options but for `-r`, `-R`, `-Z` and a few others.

## What zgrep does and RiftGrep follows

- Status 0 for a selected line, 1 for none, 2 for an error even if lines were selected; with `-q`, a match wins.
- `file:line` for several files. The last line gets a newline if it has none. A carriage return is part of the line.
- An empty pattern matches every line. A line can go across two members.
- What comes before the damage in a broken file is still searched.

`tests/cli/differential.py --zgrep` compares both on random files and options.

## Where they differ on purpose

| Case | zgrep | RiftGrep |
|---|---|---|
| Garbage after the last member | Searches it as text | Warns and ignores it, as gzip does |
| `-v -c ''` | Prints nothing | Prints the count, 0 |
| Files with zero bytes | GNU grep's heuristics, which depend on the locale | A zero byte before the end of the part that has the match |
| A pattern with regular expression syntax | Is one | Is an error without `-F` |

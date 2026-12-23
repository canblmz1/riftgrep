# Decisions

Each has a reason, so that it can be revisited when the reason no longer holds.

## 1. Build the compiler from source, on GitHub's runners

Upstream publishes no binaries, and we don't run compilers that others built. A bootstrap needs more memory than the
development machine has free, so it runs in `.github/workflows/toolchain.yml`, in several jobs because one may take at most
six hours. `toolchain/bootstrap.sh` calls upstream's own functions in upstream's order.

## 2. Reuse the decoder of Rattle's zlib example, and make it stream

Its tables and inner loops are fast and well tested, and its license is ours. It decodes a whole stream into one buffer, though, which
for a search tool means memory as large as the largest file. `inflate/src/stream.rt` is new and keeps the place between
calls. `symbols.rt` was changed so that each loop stops between symbols. Its contracts and proofs were
left out rather than kept where nobody checks them, since they are about whole streams.

*Rejected:* writing a decoder from nothing. It would have taken longer and been slower, with nothing gained.

## 3. Plain Rattle only where there is a contract to prove

Plain Rattle has no run-time checks. First, all kernels were written in it, and the decoder relied on fuzzing alone. Then the checks were
measured with rustc on two logs, three runs each: without them the decoder made 940 to 1569 MB/s, and with them 790 to 1618. If they cost anything, it is
less than the noise of that machine. So the decoder, the checksum and the string search moved to the Rust dialect, where a mistake can't corrupt memory.

Later measurements were better, and show a small cost. On three server processors, rustc's code with checked arithmetic took 0 to 10% longer than the same without, and 14% in one case, and it
kept the checks of indices in both. Rattle without checks couldn't be measured, since plain Rattle drops no values by itself and the code would have to be
rewritten. It stays as it is: that is a fair price, and the dialect is also why the proof of memory safety needed no work by hand.

## 4. Recognize gzip by contents, never by name

Rotated logs are often misnamed, and standard input has no name. Two bytes decide. A plain text that starts with `1f 8b`
isn't realistic.

## 5. Refuse regular expressions instead of guessing

A pattern like `a.*b` without `-F` is an error with status 2. Searching for the literal text would silently give wrong results
to anyone used to grep.

## 6. Deterministic output, always

ripgrep prints files in the order in which threads finish, unless it is asked to sort, and then it uses one thread. Here a small queue
gives the same order for any number of threads, and the measurements show no cost worth an option.

## 7. Fold the CRC with a sparse multiple of whole bytes

There is no carry-less multiplication in Rattle. Of the alternatives, tables of 16 bytes reached 2.4 to 2.7 GB/s and the folding
5.1 to 10.5 GB/s on the development machine. The multiple was chosen for having no shifts and a least distance of 140 bytes, so
that four vectors can be folded at once.

## 8. Skip header fields as they arrive

The first version kept a header until it was complete, so an endless file name in a header took endless memory. Found in review
before any release. The header is now parsed field by field, and its checksum is verified on the way.

## 9. A rule for binary files that doesn't depend on buffers

First a file was binary if a zero byte came before the end of the part of the window that had the match, so the answer changed
with the size of the window and with what a pipe gave at once. Now it is binary if there is a zero byte in its first 64 KiB, or in
a line that would be printed. A second review found that the first half of this still depended on luck for a pipe, whose lines are searched as they
come. To wait for 64 KiB would make `tail -f log | riftgrep x` useless, so for pipes only the second half holds.

## 10. Benchmarks don't write to /dev/null

GNU grep and ugrep notice when their output goes there and stop at the first match. The first development measurements had ugrep
"search" 128 MB in 5 ms. Output now goes to a file in memory, for all tools alike.

## 11. rustc as a second compiler for tests

Found bugs count more than purity: the same sources under rustc, with overflow checks, found a stale position between
members on the first fuzzing run. Results of that build are never published as RiftGrep's.

## 12. Release the program that was proved, and not one like it

At first, the release workflow took a program that `tools/build.sh` builds with `--unproved`, and the proofs were checked beside it. But Rattle promises nothing for a program that is built
without proofs, where even safe code can corrupt memory if the compiler has a bug that a proof would catch. So the program that comes out of the proof is
the one that is tested, measured and packaged. A release is proved a second time without stored results, and the two have to be equal.

## 13. Contracts for the kernels only

The search and line kernels are small, use vectors and are easy to get wrong at the edges, so a contract says much with few words. It says that they end and don't panic, too. A contract for the
decoder would have to define DEFLATE in parts, with a window that moves. Upstream did that for whole streams, and it is far more text
than our program. For that, the tests have to do.

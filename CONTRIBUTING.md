# Contributing

Bug reports with a file that shows the problem are the most useful contribution. Please make a small file that has no
private data in it: `head -c 100000 app.log | gzip > small.gz` is often enough.

## Working on the code

RiftGrep is written in Rattle, whose compiler has to be built from source, which takes hours. You don't need it to work on most of
the code. `tools/as_rust.py` turns the sources into a Cargo workspace that rustc compiles, also on Windows and macOS on
x86-64:

```sh
python3 tools/as_rust.py /tmp/rs
cd /tmp/rs && RUSTC_BOOTSTRAP=1 cargo build --profile checked
```

`RUSTC_BOOTSTRAP=1` allows `portable_simd`, which stable Rust doesn't have yet. The `checked` profile panics on overflow.

Run the tests on what you built:

```sh
python3 tests/cli/cases.py /tmp/rs/target/checked/riftgrep
python3 tests/cli/differential.py /tmp/rs/target/checked/riftgrep --rounds 500
bash tests/kernels/decoder.sh /tmp/rs/target/checked/kernels 1
```

CI runs these tests for each pull request. On `main`, it builds with the Rattle compiler too, checks the proofs, and runs the same tests on that program.
To do so yourself, build the compiler once, as [docs/distribution.md](docs/distribution.md) says, and then run `bazel build //crates/riftgrep`.

## Rules

- **Code without a proof is in the Rust dialect**, with `#![dialect(Rust)]`. Plain Rattle doesn't check bounds at run time, so there an
  index or a subtraction that can go wrong corrupts memory. Only `crates/scan/src/lines.rt` is in it now.
- **A faster version needs numbers**: the command, the machine, before and after, and the spread. Slower results are welcome too.
- **A fix needs a test** that fails without it.
- Files in `third_party` keep their notices, and say so if they were changed.
- Contributions are under the Apache License 2.0, like the rest.

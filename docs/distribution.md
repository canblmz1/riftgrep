# Distribution

Nothing has been published. This says what is prepared, and what each channel would take.

| Channel | State |
|---|---|
| GitHub Releases | Prepared. `.github/workflows/release.yml` proves and builds twice, compares, packages, installs and tests. It can make a draft, which a person has to publish. |
| `.tar.gz` with a static binary | Made by `tools/package.sh`, with the licenses of everything that is in the binary |
| `.deb` for Debian and Ubuntu | Made by the same script. It has no dependencies. |
| Arch Linux (AUR) | Possible as a `-bin` package once there is a release |
| Homebrew | Only in a tap of our own, and only on x86-64 Linux. The main repository builds formulas from source, and a compiler that takes hours to bootstrap doesn't fit there. |
| Debian, Fedora and other distributions themselves | Not realistic now, for the same reason |
| crates.io, npm, PyPI | They don't fit a Rattle program. The name was free on all three on 2026-12-22. |
| macOS, Windows, ARM | Rattle has no backend for them |

A binary needs a processor with AVX2 (x86-64-v3: Intel since Haswell, AMD since Excavator and Zen) and nothing else, not even a C library.

## Building it yourself

The compiler comes first, and takes hours. It needs 12 cores and 32 GiB to take 4 to 6 hours, or 16 GiB and more patience.

```sh
git clone https://github.com/canblmz1/riftgrep && cd riftgrep
bash toolchain/fetch.sh ../rattle-src
bash toolchain/bootstrap.sh ../rattle-src antt stage1 stage2 stage3 stage4
(cd ../rattle-src/rattle/build && sha256sum -c "$OLDPWD/toolchain/SHA256SUMS")   # the compiler that others got from the same sources
bazel build //crates/riftgrep     # checks all proofs, which takes about ten minutes the first time, and builds
python3 tests/cli/cases.py bazel-bin/crates/riftgrep/riftgrep
```

`MODULE.bazel` looks for Rattle in `../rattle-src`. Without Bazel, `bash tools/build.sh ../rattle-src build/riftgrep -O3 --whole-program` builds in
under two minutes, but checks no proofs. Such a program has none of the guarantees of [verification.md](verification.md).

`toolchain/REVISION` pins the compiler. The same sources and compiler give the same bytes, which the release workflow checks.

#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
#
# packages.sh BINARY: packages a binary twice, compares the results, and installs and tests them. Needs Ubuntu or Debian,
# and `sudo` for dpkg. Don't run it on a machine that has riftgrep installed: it ends by removing the package.
set -euo pipefail
binary=$(realpath "$1")
cd "$(dirname "$(realpath "$0")")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
bash toolchain/fetch.sh "$work/source"
bash tools/package.sh "$work/source" "$binary" "$work/one"
bash tools/package.sh "$work/source" "$binary" "$work/two" > /dev/null
diff -r "$work/one" "$work/two" && echo "the same bytes twice"
(cd "$work/one" && sha256sum -c SHA256SUMS)

tar -xzf "$work"/one/riftgrep-*.tar.gz -C "$work"
cmp "$work"/riftgrep-*/riftgrep "$binary"
(cd "$work"/riftgrep-*/ && find . -type f | sort)

sudo dpkg -i "$work"/one/riftgrep_*.deb
dpkg -s riftgrep | head -n 12
cmp /usr/bin/riftgrep "$binary"
python3 tests/cli/cases.py /usr/bin/riftgrep
sudo dpkg -r riftgrep

#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
#
# packages.sh BINARY [PACKAGES]: compares the packages in PACKAGES, or new ones, with a second set made from BINARY, and
# installs and tests them. Needs Ubuntu or Debian, and `sudo` for dpkg. Don't run it on a machine that has riftgrep
# installed: it ends by removing the package.
set -euo pipefail
binary=$(realpath "$1")
packages=${2:+$(realpath "$2")}
cd "$(dirname "$(realpath "$0")")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
bash toolchain/fetch.sh "$work/source"
if [ -z "$packages" ]; then
    packages=$work/one
    bash tools/package.sh "$work/source" "$binary" "$packages"
fi
bash tools/package.sh "$work/source" "$binary" "$work/two" > /dev/null
diff -r "$packages" "$work/two"
echo "the same bytes twice"
(cd "$packages" && sha256sum -c SHA256SUMS)

tar -xzf "$packages"/riftgrep-*.tar.gz -C "$work"
cmp "$work"/riftgrep-*/riftgrep "$binary"
(cd "$work"/riftgrep-*/ && find . -type f | sort)

sudo dpkg -i "$packages"/riftgrep_*.deb
dpkg -s riftgrep | head -n 12
cmp /usr/bin/riftgrep "$binary"
python3 tests/cli/cases.py /usr/bin/riftgrep
sudo dpkg -r riftgrep

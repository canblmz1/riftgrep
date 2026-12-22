#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
#
# package.sh RATTLE BINARY OUT: puts a release's archive, Debian package and checksums into OUT.
#
# RATTLE is the checkout of anthropics/rattle whose compiler built BINARY. The binary has parts of its library, so its
# notices go along. The same inputs always give the same bytes: times are those of the last commit, and owners are root.
set -euo pipefail
rattle=$(realpath "${1:?usage: package.sh RATTLE BINARY OUT}")/rattle
binary=$(realpath "$2")
out=$(realpath -m "$3")
cd "$(dirname "$(realpath "$0")")/.."
version=$("$binary" --version | cut -d' ' -f2)
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct)}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$out"

docs() { # FOLDER
    install -m 644 -D -t "$1" LICENSE NOTICE README.md CHANGELOG.md
    install -m 644 -D -t "$1/licenses/rattle-zlib" third_party/rattle-zlib/licenses/*
    install -m 644 -D "$rattle/NOTICE" "$1/licenses/rattle/NOTICE"
    install -m 644 -D "$(ls "$rattle/LICENSE" "$rattle/../LICENSE" 2> /dev/null | head -n 1)" "$1/licenses/rattle/LICENSE"
    (cd "$rattle/library" && find . -path '*/third_party/*' \( -name 'LICENSE*' -o -name UNLICENSE -o -name COPYING \) -print0) \
        | while IFS= read -r -d '' file; do install -m 644 -D "$rattle/library/$file" "$1/licenses/rattle/library/$file"; done
}

name=riftgrep-$version-x86_64-linux
docs "$work/$name"
install -m 755 "$binary" "$work/$name/riftgrep"
tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner -C "$work" -c "$name" | gzip -9n > "$out/$name.tar.gz"

deb=$work/deb
docs "$deb/usr/share/doc/riftgrep"
install -m 755 -D "$binary" "$deb/usr/bin/riftgrep"
mkdir "$deb/DEBIAN"
cat > "$deb/DEBIAN/control" <<CONTROL
Package: riftgrep
Version: $version
Architecture: amd64
Maintainer: The RiftGrep authors <riftgrep@users.noreply.github.com>
Section: utils
Priority: optional
Installed-Size: $(find "$deb/usr" -type f -printf '%s\n' | awk '{ sum += int(($1 + 1023) / 1024) } END { print sum }')
Homepage: https://github.com/canblmz1/riftgrep
Description: search gzip-compressed logs for fixed strings
 It decompresses and searches in one process, on several threads. It needs a processor with AVX2.
 Rattle, the language that it is written in, is a research preview, so don't use it in production.
CONTROL
find "$deb" -type d -exec chmod 755 {} +
find "$deb" -exec touch --no-dereference --date="@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group -Zxz --build "$deb" "$out/riftgrep_${version}_amd64.deb" > /dev/null

(cd "$out" && sha256sum "$name.tar.gz" "riftgrep_${version}_amd64.deb" | tee SHA256SUMS)

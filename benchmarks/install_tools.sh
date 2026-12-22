#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# install_tools.sh PREFIX [TOOL..]: installs the tools that RiftGrep is compared with, on Ubuntu, and prints their versions.
# The tools are rg, rapidgzip and ugrep, and all of them if none is named.
#
# Distributions ship old versions of the fast ones, so these are the newest releases as of 2026-12-22: the binaries that ripgrep
# and rapidgzip publish, with their checksums, and ugrep built from the commit of its release.
# grep, gzip and igzip are Ubuntu's.
set -euo pipefail
prefix=$(realpath -m "${1:?a folder to install to}")
shift
tools=${*:-rg rapidgzip ugrep}
work=$(mktemp -d)
mkdir -p "$prefix/bin"

fetch() { # URL SHA256 FILE
    curl -fsSL --retry 3 -o "$work/$3" "$1"
    echo "$2  $work/$3" | sha256sum -c --quiet
}

packages() {
    sudo apt-get update -q
    sudo apt-get install -yq isal time g++ make zlib1g-dev libpcre2-dev libbz2-dev liblzma-dev
} > /dev/null

rg() {
    local name=ripgrep-16.0.0-x86_64-unknown-linux-gnu
    fetch "https://github.com/BurntSushi/ripgrep/releases/download/16.0.0/$name.tar.gz" \
        165451eaf35f977c0bd6cff1fb93e4fcce0ebd87e90a4b5e976507baf50f4a03 rg.tar.gz
    tar -xzf "$work/rg.tar.gz" -C "$work" "$name/rg"
    install "$work/$name/rg" "$prefix/bin/rg"
}

rapidgzip() {
    fetch "https://github.com/mxmlnkn/rapidgzip/releases/download/rapidgzip-v0.17.0/rapidgzip-0.17.0-linux-x86_64.tar.gz" \
        a5a8db410a0fae951d21c52647f8de9b6fefa4d7825a7ebe0644496f410b2a3d rapidgzip.tar.gz
    mkdir "$work/rapidgzip"
    tar -xzf "$work/rapidgzip.tar.gz" -C "$work/rapidgzip"
    install "$(find "$work/rapidgzip" -type f -name rapidgzip | head -n 1)" "$prefix/bin/rapidgzip"
}

ugrep() {
    git init -q "$work/ugrep"
    git -C "$work/ugrep" fetch -q --depth 1 https://github.com/Genivia/ugrep f2cc252c011460f6c75b1fb591813b4b6b59c225
    git -C "$work/ugrep" checkout -q FETCH_HEAD
    # The touching is from its build.sh: a checkout loses the times that tell automake that nothing changed.
    (cd "$work/ugrep" && touch aclocal.m4 Makefile.am lib/Makefile.am src/Makefile.am && sleep 1 \
        && touch config.h.in Makefile.in lib/Makefile.in src/Makefile.in && sleep 1 && touch configure \
        && ./configure --prefix="$prefix" && make -j"$(nproc)" && install src/ugrep "$prefix/bin/ugrep") > "$work/ugrep.log" 2>&1 \
        || { tail -n 40 "$work/ugrep.log"; return 1; }
}

[ "$tools" = rg ] || packages
running=()
for tool in $tools; do "$tool" & running+=($!); done
for one in "${running[@]}"; do wait "$one"; done
for tool in $tools; do "$prefix/bin/$tool" --version | head -n 1; done

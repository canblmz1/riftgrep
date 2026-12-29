#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Tries RiftGrep 0.1.0 without installing it: downloads the release to a temporary folder, checks it, makes 1,000 small
# compressed logs there, searches them with riftgrep and with zgrep, and deletes the folder again. It needs no root.
#
#   curl -fsSL https://raw.githubusercontent.com/canblmz1/riftgrep/main/examples/try.sh | sh
set -eu

name=riftgrep-0.1.0-x86_64-linux
sha256=2014bdbfdf4e51a2203b6dc37f623f3eea60dc85989e516f054ba64b0bb73606 # of the program itself

fail() { echo "try.sh: $*" >&2; exit 1; }

main() {
    [ "$(uname -s) $(uname -m)" = "Linux x86_64" ] || fail "RiftGrep runs on x86-64 Linux only, and this is $(uname -s) $(uname -m)"
    grep -qw avx2 /proc/cpuinfo || fail "RiftGrep needs a processor with AVX2, and this one has none"
    for tool in curl tar gzip zgrep awk sha256sum; do
        command -v "$tool" > /dev/null || fail "$tool is missing"
    done

    folder=$(mktemp -d)
    trap 'rm -rf "$folder"' EXIT
    trap 'exit 130' INT TERM
    cd "$folder"

    echo "Downloading $name ..."
    curl -fsSL "https://github.com/canblmz1/riftgrep/releases/download/v0.1.0/$name.tar.gz" | tar xzf -
    echo "$sha256  $name/riftgrep" | sha256sum -c --quiet || fail "the program isn't the released one"
    PATH=$folder/$name:$PATH

    echo "Making 1,000 compressed logs ..."
    mkdir logs
    awk 'BEGIN {
        srand(1)
        for (i = 0; i < 1000; i++) {
            file = sprintf("logs/app-%04d.log", i)
            for (j = 0; j < 80; j++) {
                bad = rand() < 0.0001
                printf "2026-01-01T%02d:%02d:%02dZ web-%02d %s path=/api/orders/%d took=%dms%s\n", i / 42, j / 2, rand() * 60, \
                    rand() * 24, bad ? "ERROR" : "INFO", rand() * 1000000, rand() * 900, bad ? " upstream timeout" : "" > file
            }
            close(file)
        }
    }'
    gzip logs/*.log

    show riftgrep.txt 'riftgrep "upstream timeout" logs/*.gz'
    show zgrep.txt 'zgrep "upstream timeout" logs/*.gz'
    cmp -s riftgrep.txt zgrep.txt || fail "the two disagree, which is a bug: please report it"
    echo
    echo "Both printed the same lines. One run on small files is no benchmark: BENCHMARKS.md has those, with faster tools than zgrep."
}

# Runs a command, keeps its output in a file, and prints both and the time it took.
show() {
    echo
    echo "\$ $2"
    start=$(date +%s%N)
    sh -c "$2" > "$1"
    end=$(date +%s%N)
    cat "$1"
    case $start in
        *[!0-9]*) ;; # this date has no nanoseconds
        *) echo "($(((end - start) / 1000000)) ms)" ;;
    esac
}

main # at the end, so that half a download does nothing

#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
#
# decoder.sh KERNELS SEED: decodes every file of make_corpus.py with several sizes of input parts and window, and compares the
# length, the CRC-32 and the outcome with those of Python's zlib. Then come many files with random damage, which must end in an
# error or in contents, but never in a crash.
set -euo pipefail
kernels=$(realpath "$1") seed=$2
folder=$(mktemp -d)
trap 'rm -rf "$folder"' EXIT
"${PYTHON:-python3}" "$(dirname "$0")/make_corpus.py" "$folder"
cd "$folder"
mapfile -t good < <(cut -d' ' -f4 expected.txt)
compare() { "$kernels" gunzip "$1" "$2" "${good[@]}" | LC_ALL=C sort | diff - <(LC_ALL=C sort expected.txt) && echo "input $1, window $2: ok"; }
pids=()
for sizes in "131072 163840" "1500 33200" "7 40000" "1 33090" "9999999 300000"; do compare $sizes & pids+=($!); done
for pid in "${pids[@]}"; do wait "$pid"; done
pids=()
damaged() {
    (cd damaged && "$kernels" gunzip "$1" "$2" *) | tr -d '\r' | sed -E '/ (End|Garbage) /!s/.* ([^ ]+)$/refused \1/' | diff - damaged.txt && echo "damaged files, input $1: ok"
}
for sizes in "1 33090" "13 33200" "131072 163840"; do damaged $sizes & pids+=($!); done
for pid in "${pids[@]}"; do wait "$pid"; done
pids=()
for file in headers.gz members.gz padded.gz one.gz; do "$kernels" mutate "$seed" "${ROUNDS:-20000}" "$file" & pids+=($!); done
for file in period.gz noise.gz fixed.gz log1.gz; do "$kernels" mutate "$seed" "$((${ROUNDS:-20000} / 100))" "$file" & pids+=($!); done
for pid in "${pids[@]}"; do wait "$pid"; done

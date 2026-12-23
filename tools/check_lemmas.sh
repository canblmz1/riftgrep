#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
#
# check_lemmas.sh SOURCE: checks the lemmas of crates/scan with AnTT alone, which needs no Rattle compiler.
#
# SOURCE is a checkout of anthropics/rattle, and ANTT is its antt. The lemmas import a few definitions from Rattle's
# library, whose own library is large. Those are copied here from its sources, so that they can't differ from them.
set -euo pipefail
source=$(realpath "${1:?usage: check_lemmas.sh SOURCE}")
antt=$(realpath "${ANTT:-$source/antt/target/release/antt}")
cd "$(dirname "$(realpath "$0")")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/src"

cat > "$work/antt-project.json" <<JSON
{"name": "lemmas", "native-extensions": ["nat"], "mounts": {"std": "$source/antt/lib", "native": "$source/antt/lib/native"}}
JSON

# definition FILE NAME: a definition with all its lines, up to the next empty one.
definition() {
    awk -v name="$2" '!on && $0 ~ "^(abbrev )?pub (record )?" name " " { on = 1 } on && !NF { exit } on' "$source/rattle/$1"
}
{
    echo 'from Prim.Native.Nat use log2, suc, zero, ℕ, ◌%◌, ◌*◌, ◌+◌, ◌/◌, ◌<◌, ◌^◌'
    echo 'from native.Bits use test_bit, test_bit-suc, test_bit-zero, zero-test_bit'
    echo 'from native.Bool use eqb, leb'
    echo 'from native.List use get_or, length'
    echo 'pub from native.List use replicate'
    echo 'from std.Bool use Bool, cond, false, true, ◌&&◌, ◌||◌'
    echo 'from std.List use List, [], zip_with, ◌∷◌'
    echo 'from std.Path use ap, refl, ◌∙◌, ◌≡◌'
    for name in LeadingZeros TrailingZeros count_ones; do echo; definition library/core/specs/Numbers/Bits.antt $name; done
    for name in is_within is_ascii_uppercase is_ascii_lowercase is_ascii_alphabetic; do echo; definition library/core/specs/Text/Char.antt $name; done
    echo; definition logic/semantics/denotation/src/Vectors.antt bitmask
    echo; definition library/core/specs/Numbers/Simd.antt both
    echo; definition logic/types/src/Slice/Masks.antt get_or-zip_with
    echo; definition library/core/specs/Lemmas/Numbers/Simd.antt test_bit-bitmask
} > "$work/src/Library.antt"

rename() {
    sed -E -e 's/^(pub )?from Rattle\.core\.specs[A-Za-z.]* use/\1from lemmas.Library use/' \
        -e 's/^from Rattle\.scan\.specs use/from lemmas.Specs use/' \
        -e 's/^from Rattle\.scan\.crate\.proofs\./from lemmas./' "$1"
}
rename crates/scan/specs/Lib.antt > "$work/src/Specs.antt"
{
    echo 'pub mod Library'
    echo 'pub mod Specs'
    for file in crates/scan/proofs/*.antt; do
        name=$(basename "$file" .antt)
        # These two are about the goals that the compiler writes.
        [ "$name" = Lib ] || [ "$name" = Invariants ] && continue
        rename "$file" > "$work/src/$name.antt"
        echo "pub mod $name"
    done
} > "$work/src/Lib.antt"

cat "$work/src/Library.antt"
cd "$work"
"$antt" check --allow-holes src 2>&1 | grep -v -e 'admitted (unchanged' -e ' 0 rejected, 0 with holes' | cut -c1-2000 || true
# The verdict trusts no cache.
"$antt" check --no-cache src 2>&1 | tail -2 | cut -c1-600
[ "${PIPESTATUS[0]}" = 0 ] && echo "All lemmas hold."

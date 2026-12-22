#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
#
# build.sh RATTLE OUT [OPTION]...
#
# Compiles riftgrep with the Rattle compiler of the checkout RATTLE (see toolchain/), and the standard library with
# it. Options go to `rattle build`; -O3 --whole-program makes a release. With PROGRAM=kernels, it builds the kernels'
# test driver. No proofs are checked here.
set -euo pipefail
rattle=$(realpath "${1:?usage: build.sh RATTLE OUT [OPTION]...}")/rattle
out=$(realpath -m "${2:?usage: build.sh RATTLE OUT [OPTION]...}")
shift 2
cd "$(dirname "$(realpath "$0")")/.."
lib=$rattle/library
zlib=third_party/rattle-zlib
program=${PROGRAM:-riftgrep}
case $program in
  riftgrep) root=crates/riftgrep/src/main.rt ;;
  kernels) root=tests/kernels/src/main.rs ;;
esac
mkdir -p "$(dirname "$out")"
"$rattle/build/rattle" build --unproved --crate-name "$program" --output "$out" --threads "$(nproc)" \
  --library-crates core,os,access,heap,global,alloc,std "$@" \
  core="$lib/core/src/lib.rt" \
  os="$lib/os/src/lib.rt,core" \
  access="$lib/access/src/lib.rt,core,os" \
  heap="$lib/heap/src/lib.rt,core,access,os" \
  global="$lib/global/src/lib.rt,core" \
  alloc="$lib/alloc/src/lib.rt,core,global" \
  std="$lib/std/src/lib.rt,core,access,alloc,global,heap,os" \
  bytes=$zlib/bytes/src/lib.rt,core,std \
  common=$zlib/common/src/lib.rt,core,std,bytes \
  inflate=$zlib/inflate/src/lib.rt,core,std,bytes,common \
  gunzip=crates/gunzip/src/lib.rt,core,std,bytes,inflate \
  scan=crates/scan/src/lib.rt,core,std \
  "$program=$root,core,std,gunzip,scan"

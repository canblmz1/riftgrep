#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
#
# bootstrap.sh SOURCE GOAL...
#
# Builds the Rattle compiler from source, one goal at a time: antt, stage1 .. stage5, finish.
# It follows upstream's rattle/bootstrap.sh step for step and uses upstream's own functions
# (bootstrap/steps.sh). The only difference is that it can stop and go on in another process or
# machine, since a hosted CI job may run for at most six hours. A finished goal is skipped.
#
# STAGE1_MINUTES limits stage 1, which upstream's script can resume. JOBS and JOB_MEMORY are upstream's.
set -euo pipefail

self=$(realpath "$0")
source_dir=$(realpath "${1:?usage: bootstrap.sh SOURCE GOAL...}")
shift
cd "$source_dir/rattle"
source bootstrap/steps.sh
mkdir -p build/stage{1..5}
export ANTT_CACHE_DIR=$PWD/build/stage1/antt-cache

is_done() { [ -e "build/.done-$1" ]; }
finish_goal() { touch "build/.done-$1"; echo "== $1 done at $(date -u +%H:%M:%S)"; }

goal_antt() {
  (cd ../antt && rustup target add x86_64-unknown-linux-musl)
  build_antt
  generate_sources
  bootstrap/mounts/generate.sh
}

goal_stage1() {
  local status=0
  timeout --signal=TERM --kill-after=30s "${STAGE1_MINUTES:-300}m" "$self" "$source_dir" stage1-body || status=$?
  if [ "$status" = 124 ] || [ "$status" = 137 ]; then
    echo "stage 1 ran out of time and can be resumed"
    return 75
  fi
  return "$status"
}

goal_stage2() {
  compile_with_prover build/stage1/bootstrap build/stage2
  build_image
  link build/stage1/bootstrap build/stage2 rattle --image $image
}

goal_stage3() {
  optimize build/stage2/rattle build/stage3
  link build/stage2/rattle build/stage3 rattle --image $image
}

o3_stage() {
  optimize "build/stage$(($1 - 1))/rattle" "build/stage$1" -O3 --profile compiler/cli/rattle/profile.txt
  link "build/stage$(($1 - 1))/rattle" "build/stage$1" rattle --image $image
}

goal_stage4() { o3_stage 4; install build/stage4/rattle build/rattle; sha256sum build/rattle; }
goal_stage5() { o3_stage 5; }

goal_finish() {
  diff --recursive --brief build/stage4 build/stage5
  install build/stage5/rattle build/rattle
  echo "Stages 4 and 5 are equal."
  sha256sum build/rattle
}

for goal; do
  if [ "$goal" = stage1-body ]; then compile_with_antt build/stage1/bootstrap; continue; fi
  if is_done "$goal"; then echo "== $goal was done before"; continue; fi
  echo "== $goal starts at $(date -u +%H:%M:%S)"
  "goal_$goal"
  finish_goal "$goal"
done

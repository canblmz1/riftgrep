#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# fetch.sh DIR: checks out the pinned revision of anthropics/rattle into DIR.
set -euo pipefail
dir=${1:?usage: fetch.sh DIR}
revision=$(tr -d '[:space:]' < "$(dirname "$(realpath "$0")")/REVISION")
if [ "$(git -C "$dir" rev-parse HEAD 2> /dev/null || true)" = "$revision" ]; then
  echo "$dir is at $revision"; exit 0
fi
git init -q "$dir"
git -C "$dir" remote add origin https://github.com/anthropics/rattle.git 2> /dev/null || true
git -C "$dir" -c gc.auto=0 fetch -q --depth 1 origin "$revision"
git -C "$dir" checkout -q --detach FETCH_HEAD
git -C "$dir" rev-parse HEAD

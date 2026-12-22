#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""vendor.py RATTLE_CHECKOUT: copies the parts of upstream's zlib example that RiftGrep builds on.

It reads git objects, so it works on a checkout that Windows can't write out. Links are followed.
"""
import pathlib, posixpath, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REVISION = (ROOT / "toolchain/REVISION").read_text().strip()
PREFIX = "rattle/examples/zlib/"
FILES = {
    "bytes": ["src/lib.rt"],
    "common": ["src/bits.rt", "src/code.rt", "src/output.rt", "src/tables.rt"],
    "inflate": ["src/header.rt", "src/table.rt", "src/tables.rt"],
}
LICENSES = {
    "zlib-LICENSE": "rattle/third_party/zlib/LICENSE",
    "fdeflate-LICENSE-APACHE": "rattle/third_party/fdeflate/LICENSE-APACHE",
    "fdeflate-LICENSE-MIT": "rattle/third_party/fdeflate/LICENSE-MIT",
    "zlib-ng-LICENSE.md": "rattle/third_party/zlib-ng/LICENSE.md",
}

def git(repo, *arguments):
    return subprocess.run(["git", "-C", repo, *arguments], check=True, capture_output=True).stdout

def read(repo, path):
    for _ in range(8):
        entry = git(repo, "ls-tree", REVISION, "--", path).decode().split()
        if not entry:
            raise SystemExit(f"{path} is not in {REVISION}")
        content = git(repo, "cat-file", "blob", entry[2])
        if entry[0] != "120000":
            return content, path
        path = posixpath.normpath(posixpath.join(posixpath.dirname(path), content.decode()))
    raise SystemExit("too many links")

def main():
    repo, out = sys.argv[1], ROOT / "third_party/rattle-zlib"
    for crate, files in FILES.items():
        for file in files:
            content, origin = read(repo, f"{PREFIX}{crate}/{file}")
            target = out / crate / file
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            print(f"{crate}/{file} <- {origin}")
    for name, path in LICENSES.items():
        (out / "licenses").mkdir(parents=True, exist_ok=True)
        (out / "licenses" / name).write_bytes(read(repo, path)[0])

main()

#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""as_rust.py OUT: writes RiftGrep's crates as a Cargo workspace that rustc compiles.

It is a development aid. It takes out contracts and ghost code, which rustc doesn't know, and changes nothing
else, so tests and fuzzers can run the same code under a second, independent compiler with checked arithmetic
and indices. No release is built this way.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CRATES = {
    "bytes": ("third_party/rattle-zlib/bytes", []),
    "common": ("third_party/rattle-zlib/common", ["bytes"]),
    "inflate": ("third_party/rattle-zlib/inflate", ["bytes", "common"]),
    "gunzip": ("crates/gunzip", ["bytes", "inflate"]),
    "scan": ("crates/scan", []),
    "riftgrep": ("crates/riftgrep", ["gunzip", "scan"]),
}
CLAUSE = re.compile(r"[ \t]*\b(?:requires|ensures|panics_only_if|total_if|spec|always io)\*?(?:[ \t]+[a-z_][a-z0-9_]*)?\s*\{")
GHOST = re.compile(r"[ \t]*(?:pub )?ghost\b[^{;]*\{")
PROVE = re.compile(r"[ \t]*prove!\s*\{")
MODEL = re.compile(r"(?m)^impl\b[^{]*\bModel for\b[^{]*\{")

def closing(text, at):
    depth = 0
    for i in range(at, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return i + 1
    raise SystemExit("unbalanced braces")

def take_out(text, pattern, after=""):
    out, at = [], 0
    while match := pattern.search(text, at):
        line = text[text.rfind("\n", 0, match.start()) + 1:match.start()]
        if "//" in line:
            out.append(text[at:match.end()]); at = match.end(); continue
        end = closing(text, match.end() - 1)
        while end < len(text) and text[end] in after:
            end += 1
        out.append(text[at:match.start()]); at = end
    return "".join(out) + text[at:]

def convert(text):
    text = take_out(text, MODEL)
    text = take_out(text, PROVE, ";")
    text = take_out(text, GHOST, ",; ")
    text = take_out(text, CLAUSE)
    text = re.sub(r"(?m)^[ \t]*#!?\[(?:total|partial|never_panics|unconfined|targets\(.*\)|dialect\(.*\))\]\n", "", text)
    text = re.sub(r"#\[derive\(([^)]*)\)\]", lambda m: "#[derive(" + ", ".join(
        name for name in m[1].split(", ") if name != "Drop") + ")]", text)
    text = text.replace("use core::slice::chunk_at_mut;", """
fn chunk_at_mut<const N: usize>(s: &mut [u8], at: usize) -> &mut [u8; N] { (&mut s[at..at + N]).try_into().unwrap() }""")
    text = text.replace("std::os::unix::ffi", "crate::unix").replace("std::os::unix::fs", "crate::unix")
    return text.replace("use std::lang::rust::native::thread;", "use std::thread;")

# Lets the tests run on Windows too. There, only paths in UTF-8 work.
UNIX = """
#[cfg(unix)]
mod unix { pub use std::os::unix::{ffi::*, fs::*}; }
#[cfg(windows)]
mod unix {
    use std::ffi::{OsStr, OsString};
    pub trait OsStrExt { fn from_bytes(bytes: &[u8]) -> &Self; }
    impl OsStrExt for OsStr { fn from_bytes(bytes: &[u8]) -> &OsStr { OsStr::new(std::str::from_utf8(bytes).unwrap()) } }
    pub trait OsStringExt { fn into_vec(self) -> Vec<u8>; }
    pub trait MetadataExt { fn dev(&self) -> u64 { 0 } fn ino(&self) -> u64 { 0 } }
    impl MetadataExt for std::fs::Metadata {}
    impl OsStringExt for OsString { fn into_vec(self) -> Vec<u8> { self.into_string().unwrap().into_bytes() } }
}
"""

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8", newline="\n")

def main():
    out = pathlib.Path(sys.argv[1])
    names = [name for name, (folder, _) in CRATES.items() if (ROOT / folder / "src").exists()]
    write(out / "Cargo.toml", "[workspace]\nresolver = \"2\"\nmembers = [" + ", ".join(f'"{n}"' for n in [*names, "kernels"]) +
          "]\n[profile.release]\ndebug = 1\npanic = \"abort\"\n[profile.checked]\ninherits = \"release\"\noverflow-checks = true\ndebug-assertions = true\n")
    for name in names:
        folder, needs = CRATES[name]
        write(out / name / "Cargo.toml", f'[package]\nname = "{name}"\nversion = "0.0.0"\nedition = "2024"\n[dependencies]\n' +
              "".join(f'{need} = {{ path = "../{need}" }}\n' for need in needs))
        for file in (ROOT / folder / "src").rglob("*.rt"):
            text = convert(file.read_text(encoding="utf-8"))
            if file.name in ("lib.rt", "main.rt") and file.parent.name == "src":
                text = "#![feature(portable_simd)]\n#![allow(warnings)]\n" + text
            if file.name == "main.rt":
                text += UNIX
            write(out / name / "src" / file.relative_to(ROOT / folder / "src").with_suffix(".rs"), text)
    write(out / "kernels/Cargo.toml", '[package]\nname = "kernels"\nversion = "0.0.0"\nedition = "2024"\n[dependencies]\n' +
          'gunzip = { path = "../gunzip" }\nscan = { path = "../scan" }\n')
    write(out / "kernels/src/main.rs", (ROOT / "tests/kernels/src/main.rs").read_text(encoding="utf-8"))

main()

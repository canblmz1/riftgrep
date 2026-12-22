#![feature(portable_simd)]
#![allow(warnings)]
// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! `riftgrep`, which searches gzip files and plain ones for fixed strings.
//!
//! This crate is in Rattle's Rust dialect, where arithmetic and indices are checked at run time. The loops that
//! need speed are in `gunzip` and `scan`.


mod json;
mod needles;
mod options;
mod output;
mod pool;
mod reader;
mod search;
mod walk;

use crate::options::{Mode, Options, Request};

pub const MATCHED: i32 = 0;
pub const NOT_MATCHED: i32 = 1;
pub const FAILED: i32 = 2;

fn main() {
    let words: Vec<Vec<u8>> = std::env::args_os().skip(1).map(options::to_bytes).collect();
    let status = match options::parse(words) {
        Ok(Request::Search(options)) => run(&options),
        Ok(Request::Show(text)) => {
            output::write(text.as_bytes());
            MATCHED
        }
        Err(message) => {
            output::complain(&format!("{message}\nTry 'riftgrep --help'."));
            FAILED
        }
    };
    std::process::exit(status);
}

fn run(options: &Options) -> i32 {
    // As for grep, nothing is read or counted if no line can be selected.
    let selects_none = options.most == Some(0) || options.is_inverted && options.patterns.iter().any(|it| it.is_empty());
    if selects_none && !matches!(options.mode, Mode::WithoutMatch | Mode::Json) {
        return NOT_MATCHED;
    }
    let totals = pool::search_all(options);
    if options.mode == Mode::Json {
        output::write(&json::summary(&totals));
    }
    if totals.failed {
        FAILED
    } else if totals.searches_with_match > 0 {
        MATCHED
    } else {
        NOT_MATCHED
    }
}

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

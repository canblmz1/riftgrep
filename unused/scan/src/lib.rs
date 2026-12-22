#![feature(portable_simd)]
#![allow(warnings)]
// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Finds fixed strings and line ends, 32 bytes at a time.


mod lines;
mod needle;

pub use lines::{count_newlines, line_end, line_start};
pub use needle::Needle;

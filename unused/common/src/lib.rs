#![feature(portable_simd)]
#![allow(warnings)]
// Copyright 2026 Anthropic PBC
// SPDX-License-Identifier: Apache-2.0
// Modified by the RiftGrep authors: only what the decoder needs is left.

//! What the decoder's parts share.


mod bits;
mod code;
mod output;
mod tables;

pub use bits::Bits;
pub use code::Code;
pub use output::{SLACK, copy, copy_short};
pub use tables::{fixed_distances, fixed_lengths, reversed_byte};

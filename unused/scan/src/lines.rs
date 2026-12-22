// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Line ends.

use core::simd::prelude::{SimdPartialEq, u8x32};

const NEWLINE: u8 = b'\n';



#[inline(always)]
fn newlines(text: &[u8], at: usize) -> u64


{
    u8x32::from_slice(text.split_at(at).1.split_at(32).0)
        .simd_eq(u8x32::splat(NEWLINE))
        .to_bitmask()
}

/// How many newlines are in `text[from..to]`.
#[inline(never)]
pub fn count_newlines(text: &[u8], from: usize, to: usize) -> usize


{
    let mut at = from;
    let mut count = 0;
    'blocks: while to - at >= 32 {
        count += newlines(text, at).count_ones() as usize;
        at += 32;
    }
    'tail: while at < to {
        count += (text[at] == NEWLINE) as usize;
        at += 1;
    }
    count
}

/// The place after the last newline of `text[from..at]`, or `from`.
#[inline(never)]
pub fn line_start(text: &[u8], from: usize, mut at: usize) -> usize




{
    'blocks: while at - from >= 32 {
        let mask = newlines(text, at - 32);
        if mask != 0 {
            return at + 32 - mask.leading_zeros() as usize;
        }
        at -= 32;
    }
    'tail: while at > from {
        if text[at - 1] == NEWLINE {
            return at;
        }
        at -= 1;
    }
    from
}

/// The place of the first newline of `text[at..to]`, or `to`.
#[inline(never)]
pub fn line_end(text: &[u8], mut at: usize, to: usize) -> usize




{
    'blocks: while to - at >= 32 {
        let mask = newlines(text, at);
        if mask != 0 {
            return at + mask.trailing_zeros() as usize;
        }
        at += 32;
    }
    'tail: while at < to {
        if text[at] == NEWLINE {
            return at;
        }
        at += 1;
    }
    to
}

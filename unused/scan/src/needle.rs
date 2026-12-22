// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! A fixed string to look for.

use core::simd::prelude::{SimdPartialEq, u8x32};

/// A string and the two of its bytes that a text is least likely to have.
#[derive()]
pub struct Needle {
    /// With `folds`, the bits that a letter's cases differ in are set.
    bytes: Vec<u8>,
    /// What a byte of the text is combined with before it is compared: 32 for a letter whose case doesn't matter.
    folds: Vec<u8>,
    first: usize,
    second: usize,
}

/// About how common a byte is in logs and source text, from 0 to 9.
fn commonness(byte: u8) -> u8 {
    match byte {
        b' ' | b'e' | b't' | b'a' | b'o' | b'i' | b'n' | b's' | b'r' | b'0' | b'1' => 9,
        b'l' | b'd' | b'c' | b'2' | b'.' | b'/' | b'-' | b':' | b'u' | b'm' | b'p' => 8,
        b'3'..=b'9' | b'h' | b'g' | b'f' | b'b' | b'"' | b'=' | b',' | b'_' => 7,
        b'y' | b'w' | b'v' | b'k' | b'[' | b']' | b'(' | b')' | b'\t' => 6,
        b'A'..=b'Z' | b'x' => 4,
        b'j' | b'q' | b'z' => 2,
        b'!'..=b'~' => 3,
        _ => 1,
    }
}

impl Needle {
    /// `ignores_case` is about ASCII letters only.
    pub fn new(text: &[u8], ignores_case: bool) -> Needle {
        let mut bytes = Vec::with_capacity(text.len());
        let mut folds = Vec::with_capacity(text.len());
        let mut i = 0;
        'bytes: while i < text.len() {
            let fold = if ignores_case && text[i].is_ascii_alphabetic() { 32 } else { 0 };
            bytes.push(text[i] | fold);
            folds.push(fold);
            i += 1;
        }
        let mut first = 0;
        let mut i = 1;
        'rarest: while i < text.len() {
            if commonness(bytes[i]) < commonness(bytes[first]) {
                first = i;
            }
            i += 1;
        }
        // The other one should be another byte, or both would fail together. If there is none, the last place is
        // best, since a run of one byte in the text may be too short.
        let mut second = if text.len() > 0 { text.len() - 1 } else { 0 };
        let mut i = 0;
        'other: while i < text.len() {
            if bytes[i] != bytes[first]
                && (bytes[second] == bytes[first] || commonness(bytes[i]) < commonness(bytes[second]))
            {
                second = i;
            }
            i += 1;
        }
        Needle {
            bytes,
            folds,
            first,
            second,
        }
    }

    pub fn len(&self) -> usize {
        self.bytes.len()
    }

    /// Whether the text has the string at this place, where it has room for it.
    #[inline(always)]
    fn is_at(&self, text: &[u8], at: usize) -> bool {
        let text = text.split_at(at).1;
        let (bytes, folds) = (self.bytes.as_slice(), self.folds.as_slice());
        let mut i = 0;
        'same: while i < bytes.len() {
            if text[i] | folds[i] != bytes[i] {
                return false;
            }
            i += 1;
        }
        true
    }

    /// The first place from `from` on where `text[..to]` has the string.
    #[inline(never)]
    pub fn find(&self, text: &[u8], from: usize, to: usize) -> Option<usize> {
        let len = self.bytes.len();
        if len == 0 {
            return if from <= to { Some(from) } else { None };
        }
        if to < len || from > to - len {
            return None;
        }
        // The string can start at any place before `stop`.
        let stop = to - len + 1;
        let mut at = from;
        let (first, second) = (self.first, self.second);
        let (one, other) = (u8x32::splat(self.bytes[first]), u8x32::splat(self.bytes[second]));
        let (fold_one, fold_other) = (u8x32::splat(self.folds[first]), u8x32::splat(self.folds[second]));
        'blocks: while stop - at >= 32 {
            let a = u8x32::from_slice(text.split_at(at + first).1.split_at(32).0) | fold_one;
            let b = u8x32::from_slice(text.split_at(at + second).1.split_at(32).0) | fold_other;
            let mut mask = (a.simd_eq(one) & b.simd_eq(other)).to_bitmask();
            'candidates: while mask != 0 {
                let place = at + mask.trailing_zeros() as usize;
                if self.is_at(text, place) {
                    return Some(place);
                }
                mask &= mask - 1;
            }
            at += 32;
        }
        'tail: while at < stop {
            if self.is_at(text, at) {
                return Some(at);
            }
            at += 1;
        }
        None
    }
}

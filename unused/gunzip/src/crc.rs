// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! CRC-32 as gzip uses it (RFC 1952, 8).
//!
//! Rattle has no carry-less multiplication, so long inputs are folded with exclusive ors alone. The polynomial
//! divides 1 + x^(8 * 2215) + x^(8 * 2866) + x^(8 * 3006), so the checksum stays the same if a byte is taken out
//! and combined with those that are 140, 791 and 3006 places later. All three are whole bytes and at least 128,
//! so this needs no shifts and handles four vectors at once. What is left, the last 3006 bytes, goes through
//! tables. The idea of sparse multiples is from Chorba, see NOTICE. tools/sparse.py finds the three distances.

use bytes::load32;
use core::simd::prelude::u8x32;

const POLYNOMIAL: u32 = 0xedb8_8320;

const NEAR: usize = 140;
const MIDDLE: usize = 791;
const FAR: usize = 3006;

/// What is folded at a time, which stays in the first level of cache with what it needs.
const BLOCK: usize = 1 << 14;

/// Folding a shorter input doesn't pay.
const LEAST_FOLDED: usize = 3 * FAR;

/// Table `k` has the remainder of each byte with `k` zero bytes after it, at `256 * k`.
#[derive()]
pub struct Crc {
    tables: Vec<u32>,
}

/// Room for the last `FAR` folded bytes, a block and a vector.
#[derive()]
pub struct Folding {
    bytes: Vec<u8>,
}

impl Folding {
    pub fn new() -> Folding {
        Folding { bytes: vec![0; FAR + BLOCK + 32] }
    }
}

#[inline(always)]
fn load(bytes: &[u8], at: usize) -> u8x32 {
    u8x32::from_slice(bytes.split_at(at).1.split_at(32).0)
}

#[inline(always)]
fn store(bytes: &mut [u8], at: usize, vector: u8x32) {
    vector.copy_to_slice(bytes.split_at_mut(at).1.split_at_mut(32).0);
}

/// The vector at `at` with all that was folded into it.
#[inline(always)]
fn folded(data: &[u8], from: usize, bytes: &[u8], at: usize) -> u8x32 {
    load(data, from) ^ load(bytes, at - NEAR) ^ load(bytes, at - MIDDLE) ^ load(bytes, at - FAR)
}

/// Folds the `len` bytes of `data` at `from`, a multiple of 128. `bytes` has the last `FAR` folded ones, and gets
/// these after them.
#[inline(never)]
fn fold(data: &[u8], from: usize, len: usize, bytes: &mut [u8]) {
    let mut i = 0;
    'vectors: while i < len {
        let a = folded(data, from + i, bytes, FAR + i);
        let b = folded(data, from + i + 32, bytes, FAR + i + 32);
        let c = folded(data, from + i + 64, bytes, FAR + i + 64);
        let d = folded(data, from + i + 96, bytes, FAR + i + 96);
        store(bytes, FAR + i, a);
        store(bytes, FAR + i + 32, b);
        store(bytes, FAR + i + 64, c);
        store(bytes, FAR + i + 96, d);
        i += 128;
    }
}

/// The remainder of one byte, a bit at a time.
fn remainder(byte: u32) -> u32 {
    let mut word = byte;
    let mut i = 0;
    'bits: while i < 8 {
        word = word >> 1 ^ POLYNOMIAL & 0u32.wrapping_sub(word & 1);
        i += 1;
    }
    word
}

impl Crc {
    pub fn new() -> Crc {
        let mut tables = vec![0u32; 4096];
        let mut i = 0;
        'first: while i < 256 {
            tables[i] = remainder(i as u32);
            i += 1;
        }
        'rest: while i < 4096 {
            let before = tables[i - 256];
            tables[i] = before >> 8 ^ tables[(before & 255) as usize];
            i += 1;
        }
        Crc { tables }
    }

    /// The checksum of what `crc` is the checksum of, followed by `data`. That of nothing is 0.
    pub fn update(&self, folding: &mut Folding, crc: u32, data: &[u8]) -> u32 {
        if data.len() < LEAST_FOLDED { !self.divide(!crc, data) } else { !self.fold_and_divide(folding, !crc, data) }
    }

    #[inline(never)]
    fn fold_and_divide(&self, folding: &mut Folding, word: u32, data: &[u8]) -> u32 {
        let bytes = folding.bytes.as_mut_slice();
        bytes.split_at_mut(FAR).0.fill(0);

        // The state so far counts as part of the first four bytes. It is folded as if it stood `FAR` bytes earlier,
        // where only the farthest of the three distances reaches those four from.
        bytes::put(bytes, 0, word.to_le_bytes().as_slice());

        // The last bytes stay, since what they are folded into would be past the end.
        let len = (data.len() - FAR) / 128 * 128;
        let mut from = 0;
        'blocks: while from < len {
            let count = (len - from).min(BLOCK);
            fold(data, from, count, bytes);
            bytes.copy_within(count..count + FAR, 0);
            from += count;
        }

        // The bytes that stay get what the folded ones give them, and those are gone.
        let rest = data.split_at(len).1;
        let (before, after) = bytes.split_at_mut(FAR);
        after.split_at_mut(rest.len()).0.copy_from_slice(rest);
        combine(after, before.split_at(FAR - NEAR).1);
        combine(after, before.split_at(FAR - MIDDLE).1);
        combine(after, before);
        self.divide(0, after.split_at(rest.len()).0)
    }

    /// The remainder of `data`, a table's look-up for each byte and sixteen of them at once.
    #[inline(never)]
    fn divide(&self, mut word: u32, data: &[u8]) -> u32 {
        let t = self.tables.as_slice();
        let mut at = 0;
        'blocks: while data.len() - at >= 16 {
            let a = load32(data, at) ^ word;
            let b = load32(data, at + 4);
            let c = load32(data, at + 8);
            let d = load32(data, at + 12);
            let first = t[3840 + (a & 255) as usize]
                ^ t[3584 + (a >> 8 & 255) as usize]
                ^ t[3328 + (a >> 16 & 255) as usize]
                ^ t[3072 + (a >> 24) as usize];
            let second = t[2816 + (b & 255) as usize]
                ^ t[2560 + (b >> 8 & 255) as usize]
                ^ t[2304 + (b >> 16 & 255) as usize]
                ^ t[2048 + (b >> 24) as usize];
            let third = t[1792 + (c & 255) as usize]
                ^ t[1536 + (c >> 8 & 255) as usize]
                ^ t[1280 + (c >> 16 & 255) as usize]
                ^ t[1024 + (c >> 24) as usize];
            let fourth = t[768 + (d & 255) as usize]
                ^ t[512 + (d >> 8 & 255) as usize]
                ^ t[256 + (d >> 16 & 255) as usize]
                ^ t[(d >> 24) as usize];
            word = first ^ second ^ third ^ fourth;
            at += 16;
        }
        'tail: while at < data.len() {
            word = word >> 8 ^ t[((word ^ data[at] as u32) & 255) as usize];
            at += 1;
        }
        word
    }
}

/// Combines the start of `to` with `with`.
fn combine(to: &mut [u8], with: &[u8]) {
    let mut i = 0;
    'bytes: while i < with.len() {
        to[i] ^= with[i];
        i += 1;
    }
}

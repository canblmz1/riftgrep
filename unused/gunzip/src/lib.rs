#![feature(portable_simd)]
#![allow(warnings)]
// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Reads gzip files (RFC 1952): headers, checksums, and members one after another.

mod crc;
mod member;

pub use crc::{Crc, Folding};
pub use member::{Gunzip, HISTORY, LEAST_ROOM, Pause, Problem, is_gzip};

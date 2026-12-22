#![feature(portable_simd)]
#![allow(warnings)]
// Copyright 2026 Anthropic PBC
// SPDX-License-Identifier: Apache-2.0
// Modified by the RiftGrep authors: the decoder can stop and go on, see stream.rt.

//! A decoder of deflate streams that takes its input and gives its output in parts.

mod header;
mod stream;
mod symbols;
mod table;
mod tables;

pub use common::SLACK;
pub use stream::{Inflater, MOST_HEADER};
pub use symbols::Stop;

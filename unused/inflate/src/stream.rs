// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! A decoder that keeps its place between calls.

use common::Bits;
use crate::header::header;
use crate::symbols::{Stop, symbols};
use crate::tables::Tables;

/// More bytes than the header of any block takes: 17 bits, 19 lengths of 3 bits, and 316 of up to 14.
pub const MOST_HEADER: usize = 1024;

#[derive(Clone, Copy)]
enum Within {
    /// Between two blocks.
    Header,
    /// A stored block with this many bytes left.
    Stored(usize),
    Fixed,
    Dynamic,
}

#[derive()]
pub struct Inflater {
    fixed: Option<Tables>,
    dynamic: Tables,
    within: Within,
    is_last: bool,
    /// The place in the input. The caller may move the input's start by lowering `next`.
    pub bits: Bits,
}

impl Inflater {
    pub fn new() -> Inflater {
        Inflater {
            fixed: None,
            dynamic: Tables::new(1 << 20),
            within: Within::Header,
            is_last: false,
            bits: Bits {
                word: 0,
                count: 0,
                next: 0,
            },
        }
    }

    /// Starts a stream at this place. `size` is about how long it is, since a short one doesn't repay large tables.
    pub fn start(&mut self, at: usize, size: usize) {
        self.within = Within::Header;
        self.is_last = false;
        self.bits = Bits {
            word: 0,
            count: 0,
            next: at,
        };
        self.dynamic.most = if size < 500 {
            9
        } else if size < 1500 {
            10
        } else if size < 4000 {
            11
        } else {
            12
        };
    }

    /// Reads a block's header, or says why it can't and stays before it.
    fn enter(&mut self, input: &[u8]) -> Result<(), Stop> {
        let bits = self.bits.fill(input);
        if bits.count < 3 {
            return Err(Stop::Truncated);
        }
        let head = bits.word & 7;
        let bits = bits.skip(3);
        let is_last = head & 1 == 1;
        let kind = head >> 1;
        if kind == 0 {
            let at = bits.byte();
            if input.len() - at < 4 {
                return Err(Stop::Truncated);
            }
            let len = bytes::load16(input, at) as usize;
            if len + bytes::load16(input, at + 2) as usize != 0xffff {
                return Err(Stop::Invalid);
            }
            self.bits = Bits {
                word: 0,
                count: 0,
                next: at + 4,
            };
            self.within = Within::Stored(len);
            self.is_last = is_last;
            return Ok(());
        }
        if kind == 1 {
            if self.fixed.is_none() {
                self.fixed = Some(Tables::fixed(1000));
            }
            self.bits = bits;
            self.within = Within::Fixed;
            self.is_last = is_last;
            return Ok(());
        }
        if kind != 2 {
            return Err(Stop::Invalid);
        }
        match header(input, bits, &mut self.dynamic) {
            Some(bits) => {
                self.bits = bits;
                self.within = Within::Dynamic;
                self.is_last = is_last;
                Ok(())
            }
            None => {
                if input.len() - bits.next < MOST_HEADER { Err(Stop::Truncated) } else { Err(Stop::Invalid) }
            }
        }
    }

    /// Decodes until the stream ends, `input` runs out or `window` is full. The output so far is the window up to
    /// `end`, of which matches need the last 32 KiB. It gives the new `end`, also when the stream turns out to be
    /// damaged there. `is_last` says that no input follows.
    pub fn run(
        &mut self,
        input: &[u8],
        is_last: bool,
        window: &mut [u8],
        mut end: usize,
    ) -> (usize, Stop) {
        'blocks: loop {
            let stop = match self.within {
                Within::Header => {
                    if self.is_last {
                        // The rest of the last byte is padding.
                        self.bits = Bits {
                            word: 0,
                            count: 0,
                            next: self.bits.byte(),
                        };
                        return (end, Stop::End);
                    }
                    match self.enter(input) {
                        Ok(()) => {}
                        Err(Stop::Truncated) if !is_last => return (end, Stop::Input),
                        Err(stop) => return (end, stop),
                    }
                    continue;
                }
                Within::Stored(left) => {
                    let next = self.bits.next;
                    let count = left.min(input.len() - next).min(window.len() - end);
                    bytes::put(window, end, input.split_at(next).1.split_at(count).0);
                    end += count;
                    self.bits.next = next + count;
                    self.within = Within::Stored(left - count);
                    if count == left {
                        Stop::End
                    } else if end == window.len() {
                        Stop::Room
                    } else if is_last {
                        Stop::Truncated
                    } else {
                        Stop::Input
                    }
                }
                Within::Fixed => {
                    let Some(tables) = &self.fixed else { return (end, Stop::Invalid) };
                    let (bits, reached, stop) = symbols(tables, input, is_last, self.bits, window, end);
                    (self.bits, end) = (bits, reached);
                    stop
                }
                Within::Dynamic => {
                    let (bits, reached, stop) = symbols(&self.dynamic, input, is_last, self.bits, window, end);
                    (self.bits, end) = (bits, reached);
                    stop
                }
            };
            match stop {
                Stop::End => self.within = Within::Header,
                other => return (end, other),
            }
        }
    }
}

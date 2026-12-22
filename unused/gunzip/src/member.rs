// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! A gzip file as a sequence of members.

use bytes::{load16, load32};
use crate::crc::{Crc, Folding};
use inflate::{Inflater, SLACK, Stop};

/// How far back a match may reach.
pub const HISTORY: usize = 1 << 15;

/// A window needs this much room after its output for `advance` to go on.
pub const LEAST_ROOM: usize = SLACK;

const HAS_CHECKSUM: u8 = 2;
const HAS_EXTRA: u8 = 4;
const HAS_NAME: u8 = 8;
const HAS_COMMENT: u8 = 16;
const RESERVED: u8 = 0xe0;

#[derive(Clone, Copy, Debug)]
pub enum Problem {
    /// The deflate stream breaks the format's rules.
    Invalid,
    /// The file ends inside a member.
    Truncated,
    /// The contents don't have the checksum that the file gives.
    Checksum,
    /// The contents don't have the length that the file gives.
    Length,
    /// The header doesn't have the checksum that it gives.
    Header,
    /// Another method than deflate, or a flag that has no meaning yet.
    Unsupported,
}

/// Why `advance` returned.
#[derive(Clone, Copy, Debug)]
pub enum Pause {
    Input,
    Room,
    /// The file is over.
    End,
    /// So is the last member, but the bytes after it are neither another nor zeros.
    Garbage,
}

#[derive(Clone, Copy)]
enum Stage {
    /// The first ten bytes of a header.
    Start,
    /// The optional fields that `flags` still has.
    Fields,
    /// This many bytes of an extra field are left.
    Extra(usize),
    Body,
    Trailer,
    Between,
}

#[derive()]
pub struct Gunzip {
    inflater: Inflater,
    folding: Folding,
    stage: Stage,
    flags: u8,
    /// Of the member's header or contents so far.
    checksum: u32,
    length: u32,
    size: usize,
    /// How much of the input was taken.
    pub at: usize,
    /// Where the current member's output starts in the window, or as much of it as the window still has.
    pub base: usize,
}

pub fn is_gzip(start: &[u8]) -> bool {
    start.len() >= 2 && start[0] == 0x1f && start[1] == 0x8b
}

/// Where a zero-terminated text ends, after its zero.
fn after_zero(input: &[u8], mut at: usize) -> Option<usize> {
    'text: while at < input.len() {
        if input[at] == 0 {
            return Some(at + 1);
        }
        at += 1;
    }
    None
}

fn needs_input(is_last: bool, end: usize) -> Result<(usize, Pause), (usize, Problem)> {
    if is_last { Err((end, Problem::Truncated)) } else { Ok((end, Pause::Input)) }
}

impl Gunzip {
    pub fn new() -> Gunzip {
        Gunzip {
            inflater: Inflater::new(),
            folding: Folding::new(),
            stage: Stage::Start,
            flags: 0,
            checksum: 0,
            length: 0,
            size: 0,
            at: 0,
            base: 0,
        }
    }

    /// Starts another file. `size` is about how many bytes it has.
    pub fn restart(&mut self, size: usize) {
        self.stage = Stage::Start;
        self.size = size;
        self.at = 0;
        self.base = 0;
    }

    /// The caller dropped this many bytes from the front of the input, all of them taken.
    pub fn input_moved(&mut self, count: usize) {
        self.at -= count;
        // Between members, the decoder has no place until it starts again.
        if let Stage::Body = self.stage {
            self.inflater.bits.next -= count;
        }
    }

    /// Takes a part of a header.
    fn take(&mut self, crc: &Crc, input: &[u8], to: usize) {
        let part = input.split_at(to).0.split_at(self.at).1;
        self.checksum = crc.update(&mut self.folding, self.checksum, part);
        self.at = to;
    }

    /// Input that was read is still needed from this place on. That is never more than about 1 KiB.
    pub fn keeps_from(&self) -> usize {
        self.at
    }

    /// The caller dropped this many bytes from the front of the window.
    pub fn window_moved(&mut self, count: usize) {
        self.base = self.base.saturating_sub(count);
    }

    /// Writes contents from `end` on, and gives the new `end`, also with a problem. `is_last` says that no input follows `input`.
    pub fn advance(
        &mut self,
        crc: &Crc,
        input: &[u8],
        is_last: bool,
        window: &mut [u8],
        mut end: usize,
    ) -> Result<(usize, Pause), (usize, Problem)> {
        'stages: loop {
            match self.stage {
                Stage::Start => {
                    if input.len() - self.at < 10 {
                        return needs_input(is_last, end);
                    }
                    self.flags = input[self.at + 3];
                    if input[self.at + 2] != 8 || self.flags & RESERVED != 0 {
                        return Err((end, Problem::Unsupported));
                    }
                    self.checksum = 0;
                    self.take(crc, input, self.at + 10);
                    self.stage = Stage::Fields;
                }
                Stage::Fields => {
                    let left = input.len() - self.at;
                    if self.flags & HAS_EXTRA != 0 {
                        if left < 2 {
                            return needs_input(is_last, end);
                        }
                        self.stage = Stage::Extra(load16(input, self.at) as usize);
                        self.take(crc, input, self.at + 2);
                        self.flags &= !HAS_EXTRA;
                    } else if self.flags & (HAS_NAME | HAS_COMMENT) != 0 {
                        // Neither is kept, so their length doesn't matter.
                        let Some(after) = after_zero(input, self.at) else {
                            self.take(crc, input, input.len());
                            return needs_input(is_last, end);
                        };
                        self.take(crc, input, after);
                        self.flags &= if self.flags & HAS_NAME != 0 { !HAS_NAME } else { !HAS_COMMENT };
                    } else if self.flags & HAS_CHECKSUM != 0 {
                        if left < 2 {
                            return needs_input(is_last, end);
                        }
                        if load16(input, self.at) as u32 != self.checksum & 0xffff {
                            return Err((end, Problem::Header));
                        }
                        self.at += 2;
                        self.flags &= !HAS_CHECKSUM;
                    } else {
                        self.inflater.start(self.at, self.size);
                        self.checksum = 0;
                        self.length = 0;
                        self.base = end;
                        self.stage = Stage::Body;
                    }
                }
                Stage::Extra(left) => {
                    let count = left.min(input.len() - self.at);
                    self.take(crc, input, self.at + count);
                    self.stage = if count == left { Stage::Fields } else { Stage::Extra(left - count) };
                    if count < left {
                        return needs_input(is_last, end);
                    }
                }
                Stage::Body => {
                    let member = window.split_at_mut(self.base).1;
                    let from = end - self.base;
                    let (to, stop) = self.inflater.run(input, is_last, member, from);
                    self.checksum = crc.update(&mut self.folding, self.checksum, member.split_at(to).0.split_at(from).1);
                    self.length = self.length.wrapping_add((to - from) as u32);
                    self.at = self.inflater.bits.byte();
                    end = self.base + to;
                    match stop {
                        Stop::Input => return Ok((end, Pause::Input)),
                        Stop::Room => return Ok((end, Pause::Room)),
                        Stop::End => self.stage = Stage::Trailer,
                        Stop::Invalid => return Err((end, Problem::Invalid)),
                        Stop::Truncated => return Err((end, Problem::Truncated)),
                    }
                }
                Stage::Trailer => {
                    if input.len() - self.at < 8 {
                        return needs_input(is_last, end);
                    }
                    if load32(input, self.at) != self.checksum {
                        return Err((end, Problem::Checksum));
                    }
                    if load32(input, self.at + 4) != self.length {
                        return Err((end, Problem::Length));
                    }
                    self.at += 8;
                    self.stage = Stage::Between;
                }
                Stage::Between => {
                    // Padding with zeros is allowed, as tapes have it.
                    'zeros: while self.at < input.len() && input[self.at] == 0 {
                        self.at += 1;
                    }
                    if input.len() - self.at < 2 && !is_last {
                        return Ok((end, Pause::Input));
                    }
                    if self.at == input.len() {
                        return Ok((end, Pause::End));
                    }
                    if !is_gzip(input.split_at(self.at).1) {
                        return Ok((end, Pause::Garbage));
                    }
                    self.stage = Stage::Start;
                }
            }
        }
    }
}

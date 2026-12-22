// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Reads a file into a window, whether it is compressed or not.

use std::ffi::OsStr;
use std::fs::{File, Metadata};
use std::io::{self, ErrorKind, Read};
use crate::unix::OsStrExt;
use crate::unix::MetadataExt;
use gunzip::{Crc, Gunzip, HISTORY, LEAST_ROOM, Pause, Problem, is_gzip};
use scan::count_newlines;
use crate::options::{Mode, Options};
use crate::walk::Source;

const INPUT: usize = 1 << 17;

/// This has the history that matches need and what a turn of the search looks at.
const WINDOW: usize = HISTORY + (7 << 15);

/// A line has to fit in the window, which grows up to this: 1 GiB, and the room that the decoder needs after it.
const LONGEST: usize = (1 << 30) + LEAST_ROOM;

enum Handle {
    File(File),
    Input(io::Stdin),
    Nothing,
}

impl Handle {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        loop {
            let outcome = match self {
                Handle::File(file) => file.read(buffer),
                Handle::Input(stream) => stream.read(buffer),
                Handle::Nothing => Ok(0),
            };
            match outcome {
                Err(error) if error.kind() == ErrorKind::Interrupted => {}
                outcome => return outcome,
            }
        }
    }
}

/// What a thread keeps from one file to the next.
pub struct Buffers {
    crc: Crc,
    gunzip: Gunzip,
    input: Vec<u8>,
    window: Vec<u8>,
    /// The device and number of the file that the output goes to, if lines go to a file.
    output: Option<(u64, u64)>,
}

fn identity(metadata: &Metadata) -> (u64, u64) {
    (metadata.dev(), metadata.ino())
}

impl Buffers {
    pub fn new(options: &Options) -> Buffers {
        let output = match std::fs::metadata("/proc/self/fd/1") {
            Ok(it) if it.is_file() && matches!(options.mode, Mode::Lines | Mode::Json) => Some(identity(&it)),
            _ => None,
        };
        Buffers { crc: Crc::new(), gunzip: Gunzip::new(), input: vec![0; INPUT], window: vec![0; WINDOW], output }
    }
}

pub struct Reader<'a> {
    buffers: &'a mut Buffers,
    handle: Handle,
    is_gzip: bool,
    /// More may take long to come, as from a pipe, so what is there is searched first.
    is_stream: bool,
    /// The input is `input[..filled]`, and no more follows if `is_last`.
    filled: usize,
    is_last: bool,
    /// The contents so far end here in the window.
    end: usize,
    /// There is no newline from here to `end` that the caller doesn't know of.
    seen: usize,
    /// All contents are in the window.
    pub is_over: bool,
    /// Why they ended early, or what to say of them.
    pub problem: Option<String>,
    pub note: Option<&'static str>,
}

fn describe(problem: Problem) -> &'static str {
    match problem {
        Problem::Invalid => "invalid compressed data",
        Problem::Truncated => "unexpected end of compressed data",
        Problem::Checksum => "invalid compressed data: checksum doesn't match",
        Problem::Length => "invalid compressed data: length doesn't match",
        Problem::Header => "invalid compressed data: header's checksum doesn't match",
        Problem::Unsupported => "unsupported gzip method or flags",
    }
}

impl<'a> Reader<'a> {
    /// Opens a file and reads its start.
    pub fn open(source: &Source, buffers: &'a mut Buffers) -> io::Result<Reader<'a>> {
        let (mut handle, is_stream) = match source {
            Source::Path(path) => {
                let file = File::open(OsStr::from_bytes(path))?;
                let metadata = file.metadata()?;
                if buffers.output.is_some() && metadata.is_file() && buffers.output == Some(identity(&metadata)) {
                    // Its own output would be searched without an end.
                    return Err(io::Error::new(ErrorKind::Other, "input file is also the output"));
                }
                (Handle::File(file), !metadata.is_file())
            }
            Source::Input => (Handle::Input(io::stdin()), true),
            Source::InputAgain => (Handle::Nothing, false),
        };
        let mut filled = handle.read(&mut buffers.input)?;
        let mut is_last = filled == 0;
        while filled < 2 && !is_last {
            let count = handle.read(&mut buffers.input[filled..])?;
            is_last = count == 0;
            filled += count;
        }
        let is_gzip = is_gzip(&buffers.input[..filled]);
        let mut end = 0;
        if is_gzip {
            buffers.gunzip.restart(filled);
        } else {
            buffers.window[..filled].copy_from_slice(&buffers.input[..filled]);
            end = filled;
        }
        Ok(Reader {
            buffers,
            handle,
            is_gzip,
            is_stream,
            filled,
            is_last,
            end,
            seen: 0,
            is_over: false,
            problem: None,
            note: None,
        })
    }

    /// The contents that are in the window.
    pub fn text(&self) -> &[u8] {
        &self.buffers.window[..self.end]
    }

    /// Makes room for more after the contents from `from` on, and gives how many bytes left the window's front.
    fn make_room(&mut self, from: usize) -> usize {
        let least = if self.is_gzip { HISTORY } else { 0 };
        let dropped = from.min(self.end.saturating_sub(least));
        if dropped > 0 {
            self.buffers.window.copy_within(dropped..self.end, 0);
            self.end -= dropped;
            self.seen = self.seen.saturating_sub(dropped);
            if self.is_gzip {
                self.buffers.gunzip.window_moved(dropped);
            }
        }
        // Half of the window should be new each time, or a long line would be searched again and again.
        let len = self.buffers.window.len();
        if self.end > len / 2 && len < LONGEST {
            self.buffers.window.resize((2 * len).min(LONGEST), 0);
        }
        dropped
    }

    /// Reads on until the window is full or the file is over, or there is a whole line of a stream. The contents
    /// from `from` on stay in the window. It gives how many bytes before them left it.
    pub fn advance(&mut self, from: usize) -> usize {
        let dropped = self.make_room(from);
        loop {
            if self.is_stream && count_newlines(&self.buffers.window, self.seen, self.end) > 0 {
                break;
            }
            self.seen = self.end;
            let room = self.buffers.window.len() - self.end;
            if room < if self.is_gzip { LEAST_ROOM } else { 1 } {
                if self.buffers.window.len() >= LONGEST && from == dropped && self.end >= LONGEST - LEAST_ROOM {
                    self.fail("a line is longer than 1 GiB".to_string());
                }
                break;
            }
            let goes_on = if self.is_gzip { self.inflate() } else { self.copy() };
            if !goes_on {
                break;
            }
        }
        self.seen = self.end;
        dropped
    }

    fn fail(&mut self, problem: String) -> bool {
        self.problem = Some(problem);
        self.is_over = true;
        false
    }

    /// Reads once, and says whether to go on.
    fn copy(&mut self) -> bool {
        match self.handle.read(&mut self.buffers.window[self.end..]) {
            Ok(0) => {
                self.is_over = true;
                false
            }
            Ok(count) => {
                self.end += count;
                true
            }
            Err(error) => self.fail(error.to_string()),
        }
    }

    /// Decodes what was read, or reads once if that gave nothing. It says whether to go on.
    fn inflate(&mut self) -> bool {
        let Buffers { crc, gunzip, input, window, .. } = &mut *self.buffers;
        let before = self.end;
        match gunzip.advance(crc, &input[..self.filled], self.is_last, window, self.end) {
            Ok((end, Pause::Room)) => {
                self.end = end;
                false
            }
            Ok((end, Pause::Input)) => {
                self.end = end;
                if self.is_stream && end > before {
                    return true;
                }
                match self.read_input() {
                    Ok(()) => true,
                    Err(error) => self.fail(error.to_string()),
                }
            }
            Ok((end, Pause::End)) => {
                self.end = end;
                self.is_over = true;
                false
            }
            Ok((end, Pause::Garbage)) => {
                self.end = end;
                self.note = Some("trailing garbage after compressed data ignored");
                self.is_over = true;
                false
            }
            Err((end, problem)) => {
                self.end = end;
                self.fail(describe(problem).to_string())
            }
        }
    }

    fn read_input(&mut self) -> io::Result<()> {
        let taken = self.buffers.gunzip.keeps_from();
        self.buffers.input.copy_within(taken..self.filled, 0);
        self.buffers.gunzip.input_moved(taken);
        self.filled -= taken;
        let count = self.handle.read(&mut self.buffers.input[self.filled..])?;
        self.filled += count;
        self.is_last = count == 0;
        Ok(())
    }
}

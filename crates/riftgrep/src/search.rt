// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Searches one file.

use scan::{Needle, count_newlines, line_end, line_start};
use crate::json;
use crate::needles::Needles;
use crate::options::{Mode, Options};
use crate::output::complain;
use crate::pool::{LONG, Output};
use crate::reader::{Buffers, Reader};
use crate::walk::Source;

/// A file is binary if it has a zero byte among so many of its first ones, or in a line that would be printed.
const BINARY_START: u64 = 1 << 16;

/// What was found in a file so far.
struct Search<'a> {
    options: &'a Options,
    /// For the places of matches in a line.
    inner: Needles<'a>,
    source: &'a Source,
    names_file: bool,
    selected: u64,
    matches: u64,
    /// The number of the line that starts at `counted`.
    line: u64,
    counted: usize,
    /// Where the window starts in the contents.
    offset: u64,
    /// Finds zero bytes. There is none from the last printed line to `clean`.
    zero: Needle,
    clean: usize,
    is_binary: bool,
}

pub struct Outcome {
    /// How many lines were selected.
    pub lines: u64,
    pub matches: u64,
    pub bytes: u64,
    pub failed: bool,
}

pub fn search(
    source: &Source,
    options: &Options,
    needles: &[Needle],
    names_file: bool,
    buffers: &mut Buffers,
    output: &mut Output<'_>,
) -> Outcome {
    let name = || String::from_utf8_lossy(source.name()).into_owned();
    let mut reader = match Reader::open(source, buffers) {
        Ok(reader) => reader,
        Err(error) => {
            if !options.is_silent {
                complain(&format!("{}: {error}", name()));
            }
            return Outcome { lines: 0, matches: 0, bytes: 0, failed: true };
        }
    };
    let mut search = Search {
        options,
        inner: Needles::new(needles),
        source,
        names_file,
        selected: 0,
        matches: 0,
        line: 1,
        counted: 0,
        offset: 0,
        zero: Needle::new(&[0], false),
        clean: 0,
        is_binary: false,
    };
    let mut places = Needles::new(needles);

    // The text before this was searched. It always is the start of a line.
    let mut at = 0;
    let mut wants_more = options.most != Some(0);
    while wants_more && !reader.is_over {
        let dropped = reader.advance(at);
        at -= dropped;
        search.window_moved(dropped);
        places.forget();
        let text = reader.text();
        search.look_for_binary(text, at);
        // A line that isn't whole waits for the rest.
        let to = if reader.is_over { text.len() } else { line_start(text, at, text.len()) };
        wants_more = search.part(text, at, to, &mut places, output);
        if options.numbers_lines || options.mode == Mode::Json {
            search.count_to(text, to);
        }
        at = to;
    }

    let bytes = search.offset + at as u64;
    search.finish(bytes, output);
    if search.is_binary && search.selected > 0 {
        complain(&format!("{}: binary file matches", name()));
    }
    if !options.is_silent {
        if let Some(problem) = &reader.problem {
            complain(&format!("{}: {problem}", name()));
        } else if let Some(note) = reader.note {
            complain(&format!("{}: {note}", name()));
        }
    }
    Outcome { lines: search.selected, matches: search.matches, bytes, failed: reader.problem.is_some() }
}

impl Search<'_> {
    fn window_moved(&mut self, dropped: usize) {
        self.offset += dropped as u64;
        self.counted = self.counted.saturating_sub(dropped);
        self.clean = self.clean.saturating_sub(dropped);
    }

    fn count_to(&mut self, text: &[u8], to: usize) {
        if to > self.counted {
            self.line += count_newlines(text, self.counted, to) as u64;
            self.counted = to;
        }
    }

    fn tells_binary(&self) -> bool {
        self.options.mode == Mode::Lines && !self.options.is_quiet && !self.options.is_text
    }

    /// Looks for a zero byte in what is new of the file's start.
    fn look_for_binary(&mut self, text: &[u8], from: usize) {
        if self.offset < BINARY_START && self.tells_binary() {
            let to = text.len().min((BINARY_START - self.offset) as usize);
            if from < to && self.zero.find(text, from, to).is_some() {
                self.is_binary = true;
            }
        }
    }

    /// Whether a line that is to be printed has a zero byte.
    fn has_zero(&mut self, text: &[u8], start: usize, end: usize, to: usize) -> bool {
        if end <= self.clean {
            return false;
        }
        // Most texts have none, so one search answers for all lines up to `to`.
        self.clean = self.zero.find(text, start, to).unwrap_or(to);
        self.clean < end
    }

    /// Searches the lines of `text[at..to]`, and says whether to go on after them.
    fn part(&mut self, text: &[u8], mut at: usize, to: usize, places: &mut Needles<'_>, output: &mut Output<'_>) -> bool {
        while at < to {
            let place = places.find(text, at, to).map(|(place, _)| place);
            if self.options.is_inverted {
                // The lines up to the one with the match are selected.
                let stop = match place {
                    Some(place) => line_start(text, at, place),
                    None => to,
                };
                while at < stop {
                    let end = line_end(text, at, stop);
                    if !self.select(text, at, end, to, output) {
                        return false;
                    }
                    at = end + 1;
                }
                let Some(place) = place else { return true };
                at = line_end(text, place, to) + 1;
            } else {
                let Some(place) = place else { return true };
                let end = line_end(text, place, to);
                let start = if self.prints_lines() { line_start(text, at, place) } else { at };
                if !self.select(text, start, end, to, output) {
                    return false;
                }
                at = end + 1;
            }
        }
        true
    }

    fn prints_lines(&self) -> bool {
        !self.options.is_quiet && matches!(self.options.mode, Mode::Lines | Mode::Json)
    }

    /// Takes the line `text[start..end]`, and says whether to go on.
    fn select(&mut self, text: &[u8], start: usize, end: usize, to: usize, output: &mut Output<'_>) -> bool {
        let options = self.options;
        self.selected += 1;
        if options.is_quiet || matches!(options.mode, Mode::WithMatches | Mode::WithoutMatch) {
            return false;
        }
        if self.prints_lines() {
            if self.is_binary || self.tells_binary() && self.has_zero(text, start, end, to) {
                // A message takes the place of the lines.
                self.is_binary = true;
                return false;
            }
            if options.numbers_lines || options.mode == Mode::Json {
                self.count_to(text, start);
            }
            if options.mode == Mode::Json {
                if self.selected == 1 {
                    json::begin(output, self.source);
                }
                let whole = &text[start..if end < to { end + 1 } else { end }];
                let needles = if options.is_inverted { None } else { Some(&mut self.inner) };
                self.matches +=
                    json::line(output, self.source, whole, self.line, self.offset + start as u64, needles);
            } else {
                self.put_name(output, b':');
                let buffer = output.buffer();
                if options.numbers_lines {
                    put_number(buffer, self.line);
                    buffer.push(b':');
                }
                let line = &text[start..end];
                if line.len() < LONG {
                    buffer.extend_from_slice(line);
                } else {
                    for part in line.chunks(LONG) {
                        output.buffer().extend_from_slice(part);
                        output.flush_if_long();
                    }
                }
                output.buffer().push(b'\n');
            }
            output.flush_if_long();
        }
        options.most != Some(self.selected)
    }

    /// Writes the file's name if it is wanted, and what comes after it.
    fn put_name(&self, output: &mut Output<'_>, after: u8) {
        if self.names_file {
            output.buffer().extend_from_slice(self.source.name());
            output.buffer().push(if self.options.ends_names_with_zero { 0 } else { after });
        }
    }

    fn finish(&mut self, bytes: u64, output: &mut Output<'_>) {
        if self.options.is_quiet {
            return;
        }
        match self.options.mode {
            Mode::Lines => {}
            Mode::Count => {
                self.put_name(output, b':');
                put_number(output.buffer(), self.selected);
                output.buffer().push(b'\n');
            }
            Mode::WithMatches | Mode::WithoutMatch => {
                if (self.selected > 0) == (self.options.mode == Mode::WithMatches) {
                    self.names_file = true;
                    self.put_name(output, b'\n');
                }
            }
            Mode::Json => {
                if self.selected > 0 {
                    json::end(output, self.source, self.selected, self.matches, bytes);
                }
            }
        }
    }
}

pub fn put_number(buffer: &mut Vec<u8>, number: u64) {
    let mut digits = [0u8; 20];
    let (mut at, mut rest) = (20, number);
    loop {
        at -= 1;
        digits[at] = b'0' + (rest % 10) as u8;
        rest /= 10;
        if rest == 0 {
            break;
        }
    }
    buffer.extend_from_slice(&digits[at..]);
}

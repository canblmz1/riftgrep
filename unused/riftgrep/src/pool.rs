// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Searches files on several threads, with their output in order.

use std::collections::BTreeMap;
use std::sync::{Condvar, Mutex};
use scan::Needle;
use crate::options::{Mode, Options};
use crate::output;
use crate::reader::Buffers;
use crate::search::{self, Outcome};
use crate::walk::{self, Source, Walk};

/// A file's output is written in parts of about this size.
pub const LONG: usize = 1 << 16;

/// A file whose turn hasn't come yet waits for it once it has this much output.
const MOST_EARLY: usize = 1 << 20;

/// How much output of files that aren't next may wait, for all threads together.
const MOST_WAITING: usize = 1 << 24;

/// What all files have together.
#[derive(Clone, Copy)]
pub struct Totals {
    pub searches: u64,
    pub searches_with_match: u64,
    pub lines: u64,
    pub matches: u64,
    pub bytes: u64,
    pub failed: bool,
}

struct Files {
    walk: Walk,
    /// The first files, the next one last. They are found early to know how many threads to start.
    ready: Vec<Source>,
    /// How many were given to threads.
    given: usize,
}

struct Queue {
    /// The file whose output is next.
    turn: usize,
    /// The output of later files that were searched.
    done: BTreeMap<usize, Vec<u8>>,
    waiting: usize,
}

struct Shared {
    files: Mutex<Files>,
    queue: Mutex<Queue>,
    moved: Condvar,
    totals: Mutex<Totals>,
}

/// The output of one file.
pub struct Output<'a> {
    shared: &'a Shared,
    index: usize,
    has_turn: bool,
    buffer: Vec<u8>,
}

impl Output<'_> {
    pub fn buffer(&mut self) -> &mut Vec<u8> {
        &mut self.buffer
    }

    pub fn put(&mut self, text: &str) {
        self.buffer.extend_from_slice(text.as_bytes());
    }

    /// Writes a long output early. If other files come first, it waits for them, so that memory stays bounded.
    pub fn flush_if_long(&mut self) {
        if self.buffer.len() < LONG {
            return;
        }
        if !self.has_turn {
            let mut queue = self.shared.queue.lock().unwrap();
            if queue.turn != self.index && self.buffer.len() < MOST_EARLY {
                return;
            }
            while queue.turn != self.index {
                queue = self.shared.moved.wait(queue).unwrap();
            }
            self.has_turn = true;
        }
        // The turn stays here, so no other thread writes meanwhile.
        output::write(&self.buffer);
        self.buffer.clear();
    }

    /// Ends the file's output, and gives the buffer back if it is free.
    fn finish(mut self) -> Vec<u8> {
        let mut queue = self.shared.queue.lock().unwrap();
        if queue.turn != self.index {
            if queue.waiting + self.buffer.len() <= MOST_WAITING {
                queue.waiting += self.buffer.len();
                queue.done.insert(self.index, std::mem::take(&mut self.buffer));
                return Vec::new();
            }
            while queue.turn != self.index {
                queue = self.shared.moved.wait(queue).unwrap();
            }
        }
        // Everything that is ready goes out in one write.
        queue.turn += 1;
        loop {
            let turn = queue.turn;
            let Some(more) = queue.done.remove(&turn) else { break };
            queue.waiting -= more.len();
            self.buffer.extend_from_slice(&more);
            if self.buffer.len() >= LONG {
                output::write(&self.buffer);
                self.buffer.clear();
            }
            queue.turn += 1;
        }
        output::write(&self.buffer);
        drop(queue);
        self.shared.moved.notify_all();
        self.buffer.clear();
        std::mem::take(&mut self.buffer)
    }
}

fn work(options: &Options, needles: &[Needle], names_files: bool, shared: &Shared) {
    let mut buffers = Buffers::new(options);
    let mut spare = Vec::new();
    loop {
        let (source, index) = {
            let mut files = shared.files.lock().unwrap();
            let source = match files.ready.pop() {
                Some(source) => source,
                None => match files.walk.next(options) {
                    Some(source) => source,
                    None => return,
                },
            };
            files.given += 1;
            (source, files.given - 1)
        };
        let mut output = Output { shared, index, has_turn: false, buffer: std::mem::take(&mut spare) };
        let Outcome { lines, matches, bytes, failed } =
            search::search(&source, options, needles, names_files, &mut buffers, &mut output);
        if options.is_quiet && lines > 0 {
            // One match is all that matters, whatever the other threads do.
            std::process::exit(crate::MATCHED);
        }
        {
            let mut totals = shared.totals.lock().unwrap();
            totals.searches += 1;
            totals.searches_with_match += (lines > 0) as u64;
            totals.lines += lines;
            totals.matches += matches;
            totals.bytes += bytes;
            totals.failed |= failed;
        }
        spare = output.finish();
    }
}

pub fn search_all(options: &Options) -> Totals {
    let names_files = options.names_files.unwrap_or_else(|| walk::is_many(options)) || options.mode == Mode::Json;
    let needles: Vec<Needle> =
        options.patterns.iter().map(|pattern| Needle::new(pattern, options.ignores_case)).collect();
    let wanted = if options.threads > 0 {
        options.threads
    } else {
        std::thread::available_parallelism().map(|count| count.get()).unwrap_or(1)
    };
    let mut walk = Walk::new(options);
    let mut ready = Vec::new();
    while ready.len() < wanted {
        let Some(source) = walk.next(options) else { break };
        ready.push(source);
    }
    ready.reverse();
    let threads = ready.len();
    let shared = Shared {
        files: Mutex::new(Files { walk, ready, given: 0 }),
        queue: Mutex::new(Queue { turn: 0, done: BTreeMap::new(), waiting: 0 }),
        moved: Condvar::new(),
        totals: Mutex::new(Totals { searches: 0, searches_with_match: 0, lines: 0, matches: 0, bytes: 0, failed: false }),
    };
    if threads <= 1 {
        work(options, &needles, names_files, &shared);
    } else {
        std::thread::scope(|scope| {
            for _ in 1..threads {
                scope.spawn(|| work(options, &needles, names_files, &shared));
            }
            work(options, &needles, names_files, &shared);
        });
    }
    let mut totals = *shared.totals.lock().unwrap();
    totals.failed |= shared.files.lock().unwrap().walk.failed;
    totals
}

// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Several strings to look for at once.

use scan::Needle;

/// The strings, with where each one is next.
pub struct Needles<'a> {
    needles: &'a [Needle],
    /// What the last search for each one gave, or `None` if it has to be looked for again.
    next: Vec<Option<Option<usize>>>,
}

impl<'a> Needles<'a> {
    pub fn new(needles: &'a [Needle]) -> Needles<'a> {
        Needles { needles, next: vec![None; needles.len()] }
    }

    /// Another text follows.
    pub fn forget(&mut self) {
        for next in self.next.iter_mut() {
            *next = None;
        }
    }

    /// The first place from `at` on where one of them is, and its length. The first one wins if several are there.
    /// Since the last `forget`, it is one text and one `to`, and `at` only went up.
    pub fn find(&mut self, text: &[u8], at: usize, to: usize) -> Option<(usize, usize)> {
        let mut first: Option<(usize, usize)> = None;
        for (needle, next) in self.needles.iter().zip(self.next.iter_mut()) {
            let place = match *next {
                Some(None) => None,
                Some(Some(place)) if place >= at => Some(place),
                _ => {
                    let place = needle.find(text, at, to);
                    *next = Some(place);
                    place
                }
            };
            if let Some(place) = place {
                if first.map_or(true, |(before, _)| place < before) {
                    first = Some((place, needle.len()));
                }
            }
        }
        first
    }
}

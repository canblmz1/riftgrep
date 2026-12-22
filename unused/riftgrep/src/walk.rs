// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Which files to search, one at a time.

use std::ffi::OsStr;
use crate::unix::{OsStrExt, OsStringExt};
use crate::options::Options;
use crate::output::complain;

pub enum Source {
    Path(Vec<u8>),
    Input,
    /// Standard input again. Nothing is left of it.
    InputAgain,
}

impl Source {
    pub fn name(&self) -> &[u8] {
        match self {
            Source::Path(path) => path,
            _ => b"(standard input)",
        }
    }
}

fn is_directory(path: &[u8]) -> bool {
    // A path that can't be asked about is searched anyway, which then reports why it can't be.
    path != b"-" && std::fs::metadata(OsStr::from_bytes(path)).map(|it| it.is_dir()).unwrap_or(false)
}

/// Whether there can be several files.
pub fn is_many(options: &Options) -> bool {
    options.paths.len() > 1 || options.paths.iter().any(|path| is_directory(path))
}

pub struct Walk {
    /// What is left of the paths that were given, the next one last.
    operands: Vec<Vec<u8>>,
    /// What is left of each directory that it is in, the next entry last. Each has whether it is a directory.
    levels: Vec<Vec<(Vec<u8>, bool)>>,
    gave_input: bool,
    /// Something couldn't be listed.
    pub failed: bool,
}

impl Walk {
    pub fn new(options: &Options) -> Walk {
        let mut operands = if options.paths.is_empty() { vec![b"-".to_vec()] } else { options.paths.clone() };
        operands.reverse();
        Walk { operands, levels: Vec::new(), gave_input: false, failed: false }
    }

    pub fn next(&mut self, options: &Options) -> Option<Source> {
        loop {
            if let Some(level) = self.levels.last_mut() {
                match level.pop() {
                    None => {
                        self.levels.pop();
                    }
                    Some((path, true)) => self.enter(path, options),
                    Some((path, false)) => return Some(Source::Path(path)),
                }
                continue;
            }
            let path = self.operands.pop()?;
            if path == b"-" {
                let again = self.gave_input;
                self.gave_input = true;
                return Some(if again { Source::InputAgain } else { Source::Input });
            }
            if !is_directory(&path) {
                return Some(Source::Path(path));
            }
            self.enter(path, options);
        }
    }

    /// Lists the regular files and directories of a directory, in the order of their bytes. Links aren't followed.
    fn enter(&mut self, directory: Vec<u8>, options: &Options) {
        let entries = match std::fs::read_dir(OsStr::from_bytes(&directory)) {
            Ok(entries) => entries,
            Err(error) => return self.refuse(&directory, &error, options),
        };
        let mut level: Vec<(Vec<u8>, bool)> = Vec::new();
        for entry in entries {
            let entry = match entry {
                Ok(entry) => entry,
                Err(error) => {
                    self.refuse(&directory, &error, options);
                    break;
                }
            };
            let mut path = directory.clone();
            if !path.ends_with(b"/") {
                path.push(b'/');
            }
            path.extend_from_slice(&entry.file_name().into_vec());
            match entry.file_type() {
                Ok(kind) => {
                    if kind.is_dir() || kind.is_file() {
                        level.push((path, kind.is_dir()));
                    }
                }
                Err(error) => self.refuse(&path, &error, options),
            }
        }
        level.sort();
        level.reverse();
        self.levels.push(level);
    }

    fn refuse(&mut self, path: &[u8], error: &std::io::Error, options: &Options) {
        self.failed = true;
        if !options.is_silent {
            complain(&format!("{}: {error}", String::from_utf8_lossy(path)));
        }
    }
}

// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! The command line.

use std::ffi::OsString;
use crate::unix::OsStringExt;

pub const HELP: &str = "\
Usage: riftgrep [OPTION]... PATTERN [PATH]...
Search for PATTERN in each PATH. Gzip files are recognized by their contents and searched in place.
A directory is searched with all that is below it. With no PATH, or for -, it reads standard input.

What to look for:
  -e, --regexp PATTERN    look for this too; needed for a PATTERN that starts with -
  -F, --fixed-strings     take PATTERN as it is; without this, one that has regular expression
                          syntax is refused, since that isn't supported yet
  -i, --ignore-case       ignore the case of ASCII letters
  -v, --invert-match      select the lines that don't match

What to print:
  -c, --count             only how many lines are selected in each file
  -l, --files-with-matches     only the names of files with a selected line
  -L, --files-without-match    only the names of files without one
  -q, --quiet             nothing, and stop at the first selected line
  -n, --line-number       each line's number, from 1
  -H, --with-filename     each line's file; the default for several files or a directory
  -h, --no-filename       no file names
  -m, --max-count COUNT   at most this many lines of each file
  -a, --text              lines of binary files too
  -Z, --null              a zero byte after each file name
      --json              a JSON object for each line, as ripgrep --json has them
  -s, --no-messages       no messages about files that can't be read

How to search:
  -j, --threads COUNT     how many files to search at once (default: one per processor)
      --help, --version

The output is in the same order for any number of threads. The status is 0 if a line was selected,
1 if none was, and 2 after an error. With -q, a selected line is all that counts.
";

pub const VERSION: &str = "riftgrep 0.1.0\n";

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Mode {
    Lines,
    Count,
    WithMatches,
    WithoutMatch,
    Json,
}

pub struct Options {
    pub patterns: Vec<Vec<u8>>,
    pub paths: Vec<Vec<u8>>,
    pub mode: Mode,
    pub ignores_case: bool,
    pub is_inverted: bool,
    pub is_quiet: bool,
    pub is_silent: bool,
    pub is_text: bool,
    pub numbers_lines: bool,
    pub ends_names_with_zero: bool,
    pub names_files: Option<bool>,
    pub most: Option<u64>,
    pub threads: usize,
}

pub enum Request {
    Search(Options),
    Show(&'static str),
}

pub fn to_bytes(word: OsString) -> Vec<u8> {
    word.into_vec()
}

fn shown(word: &[u8]) -> String {
    String::from_utf8_lossy(word).into_owned()
}

fn number(name: &str, word: &[u8]) -> Result<u64, String> {
    let digits = !word.is_empty() && word.iter().all(|byte| byte.is_ascii_digit());
    match std::str::from_utf8(word) {
        Ok(text) if digits => text.parse::<u64>().map_err(|_| format!("{name}: {text} is too large")),
        _ => Err(format!("{name} takes a number, and not '{}'", shown(word))),
    }
}

/// Whether some kind of regular expression gives any of these bytes a meaning.
fn has_syntax(pattern: &[u8]) -> bool {
    pattern.iter().any(|byte| b"\\.[](){}*+?^$|".contains(byte))
}

/// The long name of a short option.
fn long_name(letter: u8) -> Option<&'static str> {
    Some(match letter {
        b'e' => "regexp",
        b'F' => "fixed-strings",
        b'i' => "ignore-case",
        b'v' => "invert-match",
        b'c' => "count",
        b'l' => "files-with-matches",
        b'L' => "files-without-match",
        b'q' => "quiet",
        b'n' => "line-number",
        b'H' => "with-filename",
        b'h' => "no-filename",
        b'm' => "max-count",
        b'a' => "text",
        b'Z' => "null",
        b's' => "no-messages",
        b'j' => "threads",
        b'r' => "recursive",
        b'V' => "version",
        _ => return None,
    })
}

fn takes_value(name: &str) -> bool {
    matches!(name, "regexp" | "max-count" | "threads")
}

struct Parser {
    options: Options,
    counts: bool,
    lists: Option<Mode>,
    is_json: bool,
    is_fixed: bool,
    shows: Option<&'static str>,
}

impl Parser {
    fn set(&mut self, name: &str, value: &[u8]) -> Result<(), String> {
        let options = &mut self.options;
        match name {
            "regexp" => options.patterns.push(value.to_vec()),
            "fixed-strings" => self.is_fixed = true,
            "ignore-case" => options.ignores_case = true,
            "invert-match" => options.is_inverted = true,
            "count" => self.counts = true,
            "files-with-matches" => self.lists = Some(Mode::WithMatches),
            "files-without-match" => self.lists = Some(Mode::WithoutMatch),
            "json" => self.is_json = true,
            "quiet" => options.is_quiet = true,
            "line-number" => options.numbers_lines = true,
            "with-filename" => options.names_files = Some(true),
            "no-filename" => options.names_files = Some(false),
            "max-count" => options.most = Some(number("--max-count", value)?),
            "text" => options.is_text = true,
            "null" => options.ends_names_with_zero = true,
            "no-messages" => options.is_silent = true,
            "threads" => {
                let count = number("--threads", value)?;
                if count == 0 || count > 1024 {
                    return Err("--threads takes a number from 1 to 1024".to_string());
                }
                options.threads = count as usize;
            }
            // A directory is always searched with all that is below it.
            "recursive" => {}
            "help" => self.shows = Some(HELP),
            "version" => self.shows = Some(VERSION),
            _ => return Err(format!("unknown option '--{name}'")),
        }
        Ok(())
    }

    /// An option by its long name, maybe with `=` and a value. It says whether it took the next word.
    fn long(&mut self, word: &[u8], next: Option<&Vec<u8>>) -> Result<bool, String> {
        let end = word.iter().position(|&byte| byte == b'=').unwrap_or(word.len());
        let name = shown(&word[..end]);
        if !takes_value(&name) {
            if end < word.len() {
                return Err(format!("--{name} takes no value"));
            }
            self.set(&name, b"")?;
            return Ok(false);
        }
        if end < word.len() {
            self.set(&name, &word[end + 1..])?;
            return Ok(false);
        }
        let Some(value) = next else { return Err(format!("--{name} needs a value")) };
        self.set(&name, value)?;
        Ok(true)
    }

    /// Options by their letters, the last of which may be followed by its value.
    fn short(&mut self, letters: &[u8], next: Option<&Vec<u8>>) -> Result<bool, String> {
        for (at, &letter) in letters.iter().enumerate() {
            let Some(name) = long_name(letter) else {
                return Err(format!("unknown option '-{}'", shown(&[letter])));
            };
            if !takes_value(name) {
                self.set(name, b"")?;
                continue;
            }
            if at + 1 < letters.len() {
                self.set(name, &letters[at + 1..])?;
                return Ok(false);
            }
            let Some(value) = next else { return Err(format!("-{} needs a value", letter as char)) };
            self.set(name, value)?;
            return Ok(true);
        }
        Ok(false)
    }
}

pub fn parse(words: Vec<Vec<u8>>) -> Result<Request, String> {
    let mut parser = Parser {
        options: Options {
            patterns: Vec::new(),
            paths: Vec::new(),
            mode: Mode::Lines,
            ignores_case: false,
            is_inverted: false,
            is_quiet: false,
            is_silent: false,
            is_text: false,
            numbers_lines: false,
            ends_names_with_zero: false,
            names_files: None,
            most: None,
            threads: 0,
        },
        counts: false,
        lists: None,
        is_json: false,
        is_fixed: false,
        shows: None,
    };
    let mut operands: Vec<Vec<u8>> = Vec::new();
    let mut at = 0;
    while at < words.len() {
        let word = &words[at];
        at += 1;
        let next = words.get(at);
        if word.as_slice() == b"--" {
            operands.extend_from_slice(&words[at..]);
            break;
        }
        let took = if word.starts_with(b"--") {
            parser.long(&word[2..], next)?
        } else if word.len() > 1 && word[0] == b'-' {
            parser.short(&word[1..], next)?
        } else {
            operands.push(word.clone());
            false
        };
        if took {
            at += 1;
        }
        if let Some(text) = parser.shows {
            return Ok(Request::Show(text));
        }
    }

    if parser.is_json && (parser.counts || parser.lists.is_some()) {
        return Err("--json can't be used with -c, -l or -L".to_string());
    }
    // As for grep, names come before counts, and the last of -l and -L holds.
    parser.options.mode = match parser.lists {
        Some(mode) => mode,
        None if parser.counts => Mode::Count,
        None if parser.is_json => Mode::Json,
        None => Mode::Lines,
    };
    let is_fixed = parser.is_fixed;
    let mut options = parser.options;
    if options.patterns.is_empty() {
        if operands.is_empty() {
            return Err("there is no PATTERN".to_string());
        }
        options.patterns.push(operands.remove(0));
    }
    // As for grep, a pattern of several lines is several patterns.
    let mut patterns: Vec<Vec<u8>> = Vec::new();
    for pattern in &options.patterns {
        if !is_fixed && has_syntax(pattern) {
            return Err(format!(
                "'{}' has regular expression syntax, which isn't supported yet; add -F to look for the text itself",
                shown(pattern),
            ));
        }
        for line in pattern.split(|&byte| byte == b'\n') {
            patterns.push(line.to_vec());
        }
    }
    options.patterns = patterns;
    options.paths = operands;
    Ok(Request::Search(options))
}

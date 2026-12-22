// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Standard output and standard error.

use std::io::{ErrorKind, Write};

/// What a shell shows for a program that a closed pipe ended.
const PIPE_CLOSED: i32 = 141;

/// Writes all of it at once. Nothing is left to do when the output is closed or full, so it then ends the program.
pub fn write(bytes: &[u8]) {
    if bytes.is_empty() {
        return;
    }
    let mut stream = std::io::stdout().lock();
    let mut outcome = stream.write_all(bytes);
    if outcome.is_ok() {
        outcome = stream.flush();
    }
    if let Err(error) = outcome {
        if error.kind() == ErrorKind::BrokenPipe {
            std::process::exit(PIPE_CLOSED);
        }
        complain(&format!("write error: {error}"));
        std::process::exit(crate::FAILED);
    }
}

pub fn complain(message: &str) {
    let line = format!("riftgrep: {message}\n");
    // There is nowhere to report that this failed.
    let _ = std::io::stderr().write_all(line.as_bytes());
}

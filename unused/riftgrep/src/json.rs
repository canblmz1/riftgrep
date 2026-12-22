// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! JSON lines in the form that `ripgrep --json` has them, but without times.

use crate::needles::Needles;
use crate::pool::{LONG, Output, Totals};
use crate::search::put_number;
use crate::walk::Source;

const BASE64: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

fn put(buffer: &mut Vec<u8>, text: &str) {
    buffer.extend_from_slice(text.as_bytes());
}

fn put_escaped(buffer: &mut Vec<u8>, bytes: &[u8]) {
    for &byte in bytes {
        match byte {
            b'"' => put(buffer, "\\\""),
            b'\\' => put(buffer, "\\\\"),
            b'\n' => put(buffer, "\\n"),
            b'\r' => put(buffer, "\\r"),
            b'\t' => put(buffer, "\\t"),
            0..=31 => {
                put(buffer, "\\u00");
                buffer.push(b"0123456789abcdef"[(byte >> 4) as usize]);
                buffer.push(b"0123456789abcdef"[(byte & 15) as usize]);
            }
            _ => buffer.push(byte),
        }
    }
}

fn put_base64(buffer: &mut Vec<u8>, bytes: &[u8]) {
    for three in bytes.chunks(3) {
        let word = (three[0] as u32) << 16
            | (*three.get(1).unwrap_or(&0) as u32) << 8
            | *three.get(2).unwrap_or(&0) as u32;
        for at in 0..4 {
            let digit = BASE64[(word >> (18 - 6 * at) & 63) as usize];
            buffer.push(if at <= three.len() { digit } else { b'=' });
        }
    }
}

/// `{"text":".."}`, or `{"bytes":".."}` in base 64 for what isn't UTF-8. A long one goes out in parts.
fn data(output: &mut Output<'_>, bytes: &[u8]) {
    let is_text = std::str::from_utf8(bytes).is_ok();
    output.put(if is_text { "{\"text\":\"" } else { "{\"bytes\":\"" });
    for part in bytes.chunks(LONG / 3 * 3) {
        if is_text { put_escaped(output.buffer(), part) } else { put_base64(output.buffer(), part) }
        output.flush_if_long();
    }
    output.put("\"}");
}

fn path_data(output: &mut Output<'_>, source: &Source) {
    match source {
        Source::Path(path) => data(output, path),
        _ => data(output, b"<stdin>"),
    }
}

pub fn begin(output: &mut Output<'_>, source: &Source) {
    output.put("{\"type\":\"begin\",\"data\":{\"path\":");
    path_data(output, source);
    output.put("}}\n");
}

/// Writes a line, which has its newline if there is one, and gives how many matches it has. They don't overlap.
/// Without `needles`, it is a line that was selected for having none.
pub fn line(
    output: &mut Output<'_>,
    source: &Source,
    line: &[u8],
    number: u64,
    offset: u64,
    needles: Option<&mut Needles<'_>>,
) -> u64 {
    output.put("{\"type\":\"match\",\"data\":{\"path\":");
    path_data(output, source);
    output.put(",\"lines\":");
    data(output, line);
    output.put(",\"line_number\":");
    put_number(output.buffer(), number);
    output.put(",\"absolute_offset\":");
    put_number(output.buffer(), offset);
    output.put(",\"submatches\":[");
    let mut count = 0;
    if let Some(needles) = needles {
        needles.forget();
        let to = line.len() - line.ends_with(b"\n") as usize;
        let (mut at, mut last_end) = (0, None);
        while at < line.len() {
            let Some((start, len)) = needles.find(line, at, to) else { break };
            if start >= line.len() {
                break;
            }
            // An empty match right after another isn't one of its own.
            if len > 0 || last_end != Some(start) {
                output.put(if count > 0 { ",{\"match\":" } else { "{\"match\":" });
                data(output, &line[start..start + len]);
                output.put(",\"start\":");
                put_number(output.buffer(), start as u64);
                output.put(",\"end\":");
                put_number(output.buffer(), (start + len) as u64);
                output.put("}");
                output.flush_if_long();
                count += 1;
                last_end = Some(start + len);
            }
            at = start + len.max(1);
        }
    }
    output.put("]}}\n");
    count
}

pub fn end(output: &mut Output<'_>, source: &Source, lines: u64, matches: u64, bytes: u64) {
    output.put("{\"type\":\"end\",\"data\":{\"path\":");
    path_data(output, source);
    output.put(",\"binary_offset\":null,\"stats\":{\"searches\":1,\"searches_with_match\":1,\"bytes_searched\":");
    let buffer = output.buffer();
    put_number(buffer, bytes);
    put(buffer, ",\"matched_lines\":");
    put_number(buffer, lines);
    put(buffer, ",\"matches\":");
    put_number(buffer, matches);
    put(buffer, "}}}\n");
}

/// The last line, on all files together.
pub fn summary(totals: &Totals) -> Vec<u8> {
    let mut buffer = Vec::new();
    put(&mut buffer, "{\"type\":\"summary\",\"data\":{\"stats\":{\"searches\":");
    put_number(&mut buffer, totals.searches);
    put(&mut buffer, ",\"searches_with_match\":");
    put_number(&mut buffer, totals.searches_with_match);
    put(&mut buffer, ",\"bytes_searched\":");
    put_number(&mut buffer, totals.bytes);
    put(&mut buffer, ",\"matched_lines\":");
    put_number(&mut buffer, totals.lines);
    put(&mut buffer, ",\"matches\":");
    put_number(&mut buffer, totals.matches);
    put(&mut buffer, "}}}\n");
    buffer
}

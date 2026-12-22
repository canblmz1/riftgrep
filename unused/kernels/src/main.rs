// Copyright 2026 The RiftGrep authors
// SPDX-License-Identifier: Apache-2.0

//! Tests of the kernels under rustc, where arithmetic and indices are checked. See tools/as_rust.py.
//!
//! kernels gunzip INPUT_CHUNK WINDOW FILE...   prints each file's length, CRC-32 and outcome
//! kernels find SEED ROUNDS                    compares the search with a plain one
//! kernels crc SEED ROUNDS                     compares the checksum with a plain one
//! kernels lines SEED ROUNDS                   compares line ends and counts with plain ones
//! kernels mutate SEED ROUNDS FILE             damages a file, which may fail but must not panic
//! kernels time FILE NEEDLE                    prints throughputs

use gunzip::{Crc, Folding, Gunzip, HISTORY, LEAST_ROOM, Pause};
use scan::{Needle, count_newlines, line_end, line_start};
use std::time::Instant;

struct Random(u64);
impl Random {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn below(&mut self, limit: usize) -> usize {
        (self.next() % limit as u64) as usize
    }
}

/// Decodes as a reader with small buffers would, and hands each new part to `sink`.
fn decode(gunzip: &mut Gunzip, crc: &Crc, file: &[u8], chunk: usize, window: &mut [u8], sink: &mut dyn FnMut(&[u8])) -> String {
    gunzip.restart(file.len());
    let (mut input, mut read, mut end) = (Vec::new(), 0, 0);
    loop {
        let from = end;
        let outcome = gunzip.advance(crc, &input, read == file.len(), window, end);
        end = match &outcome { Ok((end, _)) | Err((end, _)) => *end };
        sink(&window[from..end]);
        match outcome {
            Err((_, problem)) => return format!("{problem:?}"),
            Ok((_, Pause::End)) => return "End".into(),
            Ok((_, Pause::Garbage)) => return "Garbage".into(),
            Ok((_, Pause::Input)) => {
                let taken = gunzip.keeps_from();
                input.drain(..taken);
                gunzip.input_moved(taken);
                let more = chunk.min(file.len() - read);
                input.extend_from_slice(&file[read..read + more]);
                read += more;
            }
            Ok((_, Pause::Room)) => {
                let dropped = end - HISTORY.min(end);
                assert!(dropped > 0 && window.len() - (end - dropped) >= LEAST_ROOM);
                window.copy_within(dropped..end, 0);
                gunzip.window_moved(dropped);
                end -= dropped;
            }
        }
    }
}

fn main() {
    let arguments: Vec<String> = std::env::args().skip(1).collect();
    let number = |at: usize| arguments[at].parse::<usize>().unwrap();
    let (crc, mut folding) = (Crc::new(), Folding::new());
    match arguments[0].as_str() {
        "gunzip" => {
            let (mut gunzip, mut window) = (Gunzip::new(), vec![0; number(2)]);
            for path in &arguments[3..] {
                let (mut sum, mut len) = (0, 0);
                let file = std::fs::read(path).unwrap();
                let outcome = decode(&mut gunzip, &crc, &file, number(1), &mut window, &mut |part| {
                    sum = crc.update(&mut folding, sum, part);
                    len += part.len();
                });
                println!("{len} {sum:08x} {outcome} {}", path.rsplit(['/', '\\']).next().unwrap());
            }
        }
        "find" => {
            let mut random = Random(number(1) as u64 | 1);
            for _ in 0..number(2) {
                let letters = [&b"ab"[..], b"aAbB@`", b"abcXYZ \n\xc3\xa9"][random.below(3)];
                let text: Vec<u8> = (0..random.below(300)).map(|_| letters[random.below(letters.len())]).collect();
                let longest = [3, 8, 40][random.below(3)];
                let needle: Vec<u8> = (0..random.below(1 + longest)).map(|_| letters[random.below(letters.len())]).collect();
                let ignores_case = random.below(2) == 0;
                let to = random.below(text.len() + 1);
                let from = random.below(to + 1);
                let same = |a: &[u8]| if ignores_case { a.eq_ignore_ascii_case(&needle) } else { a == needle };
                let expected = (from..=to).find(|&at| at + needle.len() <= to && same(&text[at..at + needle.len()]));
                assert_eq!(Needle::new(&needle, ignores_case).find(&text, from, to), expected, "{text:?} {needle:?} {from} {to} {ignores_case}");
            }
            println!("find agrees");
        }
        "crc" => {
            // A bit at a time, as the format defines it.
            let plain = |start: u32, data: &[u8]| !data.iter().fold(!start, |mut word, &byte| {
                word ^= byte as u32;
                for _ in 0..8 { word = if word & 1 == 1 { word >> 1 ^ 0xedb8_8320 } else { word >> 1 } }
                word
            });
            let mut random = Random(number(1) as u64 | 1);
            for _ in 0..number(2) {
                let len = [20, 9000, 9300, 40_000, 70_000][random.below(5)];
                let data: Vec<u8> = (0..random.below(len)).map(|_| random.next() as u8).collect();
                let start = random.next() as u32;
                assert_eq!(crc.update(&mut folding, start, &data), plain(start, &data), "{} bytes", data.len());
            }
            println!("crc agrees");
        }
        "lines" => {
            let mut random = Random(number(1) as u64 | 1);
            for _ in 0..number(2) {
                let often = 1 + random.below(90);
                let text: Vec<u8> = (0..random.below(400)).map(|_| if random.below(often) == 0 { b'\n' } else { random.next() as u8 }).collect();
                let to = random.below(text.len() + 1);
                let from = random.below(to + 1);
                let part = &text[from..to];
                assert_eq!(count_newlines(&text, from, to), part.iter().filter(|&&b| b == b'\n').count());
                assert_eq!(line_end(&text, from, to), part.iter().position(|&b| b == b'\n').map_or(to, |at| from + at));
                assert_eq!(line_start(&text, from, to), part.iter().rposition(|&b| b == b'\n').map_or(from, |at| from + at + 1));
            }
            println!("lines agree");
        }
        "mutate" => {
            let (mut random, file) = (Random(number(1) as u64 | 1), std::fs::read(&arguments[3]).unwrap());
            let (mut gunzip, mut window, mut failed) = (Gunzip::new(), vec![0; 70_000], 0);
            for _ in 0..number(2) {
                let mut damaged = file.clone();
                for _ in 0..1 + random.below(4) {
                    let at = random.below(damaged.len());
                    damaged[at] = random.next() as u8;
                }
                if random.below(3) == 0 { damaged.truncate(random.below(file.len())); }
                let chunk = 1 + random.below(5000);
                failed += (decode(&mut gunzip, &crc, &damaged, chunk, &mut window, &mut |_| ()) != "End") as usize;
            }
            println!("no panic, {failed} of {} refused", number(2));
        }
        "time" => {
            let file = std::fs::read(&arguments[1]).unwrap();
            let (mut gunzip, mut window) = (Gunzip::new(), vec![0; 160 << 10]);
            let mut text = Vec::new();
            decode(&mut gunzip, &crc, &file, 1 << 17, &mut window, &mut |part| text.extend_from_slice(part));
            let needle = Needle::new(arguments[2].as_bytes(), false);
            let best = |name: &str, work: &mut dyn FnMut() -> usize| {
                let times = (0..7).map(|_| { let start = Instant::now(); std::hint::black_box(work()); start.elapsed().as_secs_f64() });
                println!("{name:>16} {:8.0} MB/s", text.len() as f64 / 1e6 / times.fold(f64::MAX, f64::min));
            };
            best("gunzip with crc", &mut || { let mut n = 0; decode(&mut gunzip, &crc, &file, 1 << 17, &mut window, &mut |part| n += part.len()); n });
            best("crc", &mut || text.chunks(1 << 17).fold(0, |sum, part| crc.update(&mut folding, sum, part)) as usize);
            best("newlines", &mut || count_newlines(&text, 0, text.len()));
            best("find", &mut || { let (mut at, mut n) = (0, 0); while let Some(i) = needle.find(&text, at, text.len()) { at = i + 1; n += 1; } n });
        }
        other => panic!("unknown command {other}"),
    }
}

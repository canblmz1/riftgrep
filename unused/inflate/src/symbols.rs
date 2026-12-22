// Copyright 2026 Anthropic PBC
// SPDX-License-Identifier: Apache-2.0
// Modified by the RiftGrep authors: `any` and `symbols` stop where the input or the window ends.

//! The data of a block.

use bytes::store16;
use common::{Bits, SLACK, copy, copy_short};
use crate::table::{NUMBER, Step, Table};
use crate::tables::{AWAY, Tables, distances, lengths, literals};

/// What a loop keeps at hand of a table.
#[derive(Clone, Copy)]
struct View<'a> {
    table: &'a Table,
    mask: u64,
    steps: &'a [Step],
    totals: &'a [u8],


}

/// Literals or a short match, with no branch on which it is.
#[inline(always)]
fn write(window: &mut [u8], end: usize, step: &Step, distance: usize) -> usize





{
    store16(window, end, step.low);
    copy_short(
        window,
        end + step.count as usize,
        step.run as usize,
        distance,
    )
}

#[inline(always)]
fn view(table: &Table) -> View<'_>


{
    View {
        table,
        mask: table.mask(),
        steps: table.steps.as_slice(),
        totals: table.totals.as_slice(),
    }
}

/// A place in the input and the output, with the index of the next entry and its total.
#[derive(Clone, Copy)]
struct Place {
    bits: Bits,
    at: usize,
    total: u64,
    end: usize,
}

#[inline(always)]
fn place(view: View<'_>, bits: Bits, end: usize) -> Place



{
    let at = (bits.word & view.mask) as usize;
    Place {
        bits,
        at,
        total: view.totals[at] as u64,
        end,
    }
}

/// Takes an entry that is a whole step. The next lookup comes first, since everything waits for it.
#[inline(always)]
fn whole(main: View<'_>, p: Place, window: &mut [u8]) -> Option<Place>





{
    let mut next = place(main, p.bits.skip(p.total), p.end);
    let step = &main.steps[p.at];
    let distance = step.number(p.bits.word);
    if distance > p.end {
        return None;
    }
    next.end = write(window, p.end, step, distance);
    Some(next)
}

/// Takes a match whose length is at `p`, and whose distance is at `q`.
#[inline(always)]
fn split(main: View<'_>, back: View<'_>, p: Place, q: Place, window: &mut [u8]) -> Option<Place>



{
    let run = main.steps[p.at].number(p.bits.word);
    let mut next = place(
        main,
        p.bits.skip(p.total + q.total - 2 * NUMBER as u64),
        p.end,
    );
    let distance = back.steps[q.at].number(q.bits.word);
    if distance > p.end {
        return None;
    }
    next.end = copy(window, p.end, run, distance);
    Some(next)
}

/// Goes on while the tables have the symbols, the input has eight bytes and the output has room.
/// It also stops before a symbol that is invalid, for `symbols` to find.
#[inline(never)]
fn fast(
    tables: &Tables,
    input: &[u8],
    bits: Bits,
    window: &mut [u8],
    end: usize,
) -> (Bits, usize)




{
    let (stop, last) = (input.len() - 8, window.len() - SLACK);
    let (main, back) = (view(&tables.main), view(&tables.back));
    let mut p = place(main, bits, end);
    'steps: while p.bits.next <= stop && p.end <= last {
        p.bits = p.bits.refill(input);
        if p.total < NUMBER as u64 {
            let Some(next) = whole(main, p, window) else { break };
            p = next;
            if p.total < NUMBER as u64 {
                let Some(next) = whole(main, p, window) else { break };
                p = next;
            }
            continue;
        }
        if p.total == NUMBER as u64 {
            break;
        }
        let q = place(back, p.bits.skip(p.total - NUMBER as u64), p.end);
        if q.total == NUMBER as u64 {
            break;
        }
        let Some(next) = split(main, back, p, q, window) else { break };
        p = next;
    }
    (p.bits, p.end)
}

#[derive(Clone, Copy)]
enum Found {
    Entry(Step, u8),
    End(u64),
    Nothing,
}

/// The entry for the bits, also if the table has none.
#[inline(always)]
fn find(tables: &Tables, bits: Bits) -> Found


{
    let p = place(view(&tables.main), bits, 0);
    if p.total != NUMBER as u64 {
        return Found::Entry(tables.main.steps[p.at], p.total as u8);
    }
    let (symbol, length) = tables.main.code.find(bits.word);
    if length == 0 || symbol > 285 {
        Found::Nothing
    } else if symbol < 256 {
        Found::Entry(literals(symbol as u16, 1), length as u8)
    } else if symbol == 256 {
        Found::End(length as u64)
    } else {
        let (step, total) = lengths().entry(symbol - 257, length);
        Found::Entry(step, NUMBER + total)
    }
}

/// Why the decoder returned.
#[derive(Clone, Copy, Debug)]
pub enum Stop {
    /// It needs more input.
    Input,
    /// The window has less room than `SLACK`.
    Room,
    /// The block or the stream is over.
    End,
    /// The stream breaks the format's rules.
    Invalid,
    /// The input ends before the stream does.
    Truncated,
}

/// Takes an entry of any kind, or says why it can't. The window has room for the longest match and what its copy writes past the end.
#[inline(always)]
fn any(
    tables: &Tables,
    bits: Bits,
    step: Step,
    total: u8,
    window: &mut [u8],
    end: usize,
) -> Result<(Bits, usize), Stop>
{
    let (bits, run, step, total) = if total < NUMBER {
        (bits, step.run as usize, step, total)
    } else {
        if (total - NUMBER) as u64 > bits.count {
            return Err(Stop::Truncated);
        }
        let after = bits.skip((total - NUMBER) as u64);
        let Some((back, more)) = tables.back.number(distances(), after) else {
            return Err(Stop::Invalid)
        };
        (after, step.number(bits.word), back, more)
    };
    if total as u64 > bits.count {
        return Err(Stop::Truncated);
    }
    if run == 0 {
        store16(window, end, step.low);
        return Ok((bits.skip(total as u64), end + step.count as usize));
    }
    let distance = step.number(bits.word);
    if distance > end {
        return Err(Stop::Invalid);
    }
    Ok((bits.skip(total as u64), copy(window, end, run, distance)))
}

/// Decodes a block's symbols from where `bits` is, and stops only between two of them.
/// `is_last` says that no input follows `input`.
pub fn symbols(
    tables: &Tables,
    input: &[u8],
    is_last: bool,
    mut bits: Bits,
    window: &mut [u8],
    mut end: usize,
) -> (Bits, usize, Stop)
{
    'turns: loop {
        if window.len() - end < SLACK {
            return (bits, end, Stop::Room);
        }
        if !is_last && input.len() - bits.next < 8 {
            return (bits, end, Stop::Input);
        }
        bits = bits.fill(input);
        let (step, total) = match find(tables, bits) {
            Found::Entry(step, total) => (step, total),
            Found::End(length) => {
                return if length > bits.count {
                    (bits, end, Stop::Truncated)
                } else {
                    (bits.skip(length), end, Stop::End)
                };
            }
            Found::Nothing => {
                return (bits, end, if bits.count < 15 { Stop::Truncated } else { Stop::Invalid });
            }
        };
        let mut reached = match any(tables, bits, step, total, window, end) {
            Ok(reached) => reached,
            Err(stop) => return (bits, end, stop),
        };
        if input.len() - reached.0.next >= 8 && reached.1 > AWAY && window.len() - reached.1 >= SLACK {
            reached = fast(tables, input, reached.0, window, reached.1);
        }
        (bits, end) = reached;
    }
}

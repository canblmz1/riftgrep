// Modified by Anthropic, 2026-12-14

//! Reads the input as bits, the lowest of each byte first.

use bytes::load64;

/// The next `count` bits are the low bits of `word`, and the byte at `next` follows them.
/// Above them, `word` may hold some more of the input, and then zeros.
#[derive(Clone, Copy)]
pub struct Bits {
    pub word: u64,
    pub count: u64,
    pub next: usize,
}

impl Bits {
    /// Loads 64 bits, and counts at least 56 of them.
    #[inline(always)]
    pub fn refill(self, input: &[u8]) -> Bits





    {
        Bits {
            word: self.word | load64(input, self.next) << self.count,
            count: self.count | 56,
            next: self.next + ((self.count ^ 63) >> 3) as usize,
        }
    }

    /// The same anywhere. It loads zeros past the end of the input, and doesn't count them.
    #[inline(always)]
    pub fn fill(self, input: &[u8]) -> Bits




    {
        if input.len() - self.next >= 8 {
            self.refill(input)
        } else {
            self.fill_last(input)
        }
    }

    #[inline(never)]
    fn fill_last(self, input: &[u8]) -> Bits





    {
        let mut last = [0; 8];
        bytes::put(&mut last, 0, input.split_at(self.next).1);
        let taken = (input.len() - self.next).min(((63 - self.count) / 8) as usize);
        Bits {
            word: self.word | load64(&last, 0) << self.count,
            count: self.count + taken as u64 * 8,
            next: self.next + taken,
        }
    }

    #[inline(always)]
    pub fn skip(self, count: u64) -> Bits





    {
        Bits {
            word: self.word >> count,
            count: self.count - count,
            next: self.next,
        }
    }

    /// The first byte of which no bit was taken.
    pub fn byte(self) -> usize


    {
        self.next - (self.count / 8) as usize
    }
}

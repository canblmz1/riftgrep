# r/rust

*Draft. Ask the moderators first whether a post about a language that isn't Rust is welcome.*

**Title:** What it is like to write a fast command-line tool in Rattle, a Rust-like language with proofs

I wrote a small tool that searches gzip files, in Anthropic's research language Rattle. This is about how it differs from Rust. The project isn't
connected with Anthropic. Much of the code was written with an AI coding agent.

- **It looks like Rust, and much of it is.** A script takes out contracts and ghost code, and rustc then compiles the same sources. That gave me a
  second compiler for tests, with overflow checks, long before I had Rattle's own.
- **Two dialects.** In plain Rattle, `a + b` and `xs[i]` are things to prove. If you build without proofs, nothing checks them, and a mistake is undefined
  behaviour in safe code. In the "Rust dialect" they panic, and the compiler proved by itself that memory is safe.
- **Overflow checks cost at most a tenth of the time on compressed files**, even in the decoder's inner loop, and nothing on one of three processors. On plain text it was 14% once.
  That is with rustc, with and without `-Coverflow-checks`; the checks of indices stayed on. I had assumed much more, and written the kernels without any.
- **What I missed:** `core::arch`, `mmap`, crates, and a compiler that I didn't have to build for hours.
- **Its optimizer is good.** From the same sources, on compressed files, Rattle's program is as fast as rustc's on an AMD EPYC 9V45, and 2 to 8% slower on two Intel Xeons. If rustc
  has to check overflows too, as Rattle's dialect does, the two are about even. These were development builds without proofs, and
  [the table](https://github.com/canblmz1/riftgrep/blob/main/docs/performance-strategy.md#what-the-compiler-makes-of-it) is in the repository.

Rattle is a research preview, so neither it nor this tool is for production.

Things that I'd like to know from you: is there a crate that folds a CRC-32 with sparse multiples in portable SIMD? And what would you use for
searching thousands of small `.gz` files today?

https://github.com/canblmz1/riftgrep

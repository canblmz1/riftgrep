# r/rust

*Draft. Lines with RESULTS wait for measurements. Ask the moderators first whether a post about a language that isn't Rust is welcome.*

**Title:** What it is like to write a fast command-line tool in Rattle, a Rust-like language with proofs

I wrote a small tool that searches gzip files, in Anthropic's research language Rattle. This is about how it differs from Rust. The project isn't
connected with Anthropic.

- **It looks like Rust, and much of it is.** A script takes out contracts and ghost code, and rustc then compiles the same sources. That gave me a
  second compiler for tests, with overflow checks, long before I had Rattle's own.
- **Two dialects.** In plain Rattle, `a + b` and `xs[i]` are things to prove. If you build without proofs, nothing checks them, and a mistake is undefined
  behaviour in safe code. In the "Rust dialect" they panic, and the compiler can prove by itself that memory is safe.
- **Bounds checks cost me nothing that I could measure**, even in the decoder's inner loop. I had assumed the opposite and written the kernels without them.
- **What I missed:** `core::arch`, `mmap`, crates, and a compiler that I didn't have to build for hours.
- RESULTS: how fast Rattle's compiler makes the same code compared with rustc.

Things that I'd like to know from you: is there a crate that folds a CRC-32 with sparse multiples in portable SIMD? And what would you use for
searching thousands of small `.gz` files today?

https://github.com/canblmz1/riftgrep

# Security

**Don't use RiftGrep on files from people you don't trust, in production, or with elevated rights.** Rattle is a research
preview that upstream advises against for production, and neither it nor RiftGrep has had a security audit.

The decoder is where a hostile file could do harm. The program that the release workflow packages is proved to have no undefined behaviour, on the assumptions that
[docs/verification.md](docs/verification.md) names, and its decoder's arithmetic and indices
are checked at run time as well, so a mistake there should end the program and not corrupt memory. That relies on a young compiler and proof
checker. A program that you build with `tools/build.sh` has no such proof. [docs/verification.md](docs/verification.md) lists what is proved, what is
checked, what is only tested and what has to be trusted.

## Reporting

Please report a vulnerability privately with GitHub's "Report a vulnerability" button in the Security tab of this repository, and
not in a public issue. Add a file or a command that shows it, if you can. This is a small project without a
guaranteed response time.

A crash, a read or write out of bounds, or memory use that grows without a limit on some input all count.
A wrong search result is an ordinary bug.

<!-- Draft for cyrius: appended to docs/development/issues/2026-11-11-inline-refuses-small-numeric-helpers.md -->

## Also measured: jantu (2026-12-02, cyrius 6.7.18): Rust's NaN-semantic clamps stay calls

jantu (Rust 1.2.0 → Cyrius 2.0.0) calls `.clamp(` 97 times and `.max(` / `.min(` 21 times, all in f32. Its
NaN-semantic helpers (`jantu/src/mathx.cyr`) need an `if` to reproduce Rust's rules:
- `max` and `min` ignore a NaN operand;
- `clamp` passes NaN through;
- `clamp01` sends NaN to 0.

That `if` makes `#inline` refuse them, as ushma found. The single-expression helpers (`is_nan`, `is_finite`, `abs`)
inline.

**Measured** (probe P9, x86_64, 2 · 10⁶ calls). `_jnt_clamp` costs 14 ns and `_jnt_clamp01` 19 ns, against an 11 ns
loop floor: 3 and 8 ns a call. A transcription of 1.2.0's `StressState::recover` makes 2 clamp calls and takes 147 ns,
two `expf` calls included (Rust 1.2.0: 20 ns). The clamps are a small part of that gap; the correctly rounded `expf`
is most of it.

**Ask.** As ushma's: inline bodies with an `if` and a `var` when they are small.

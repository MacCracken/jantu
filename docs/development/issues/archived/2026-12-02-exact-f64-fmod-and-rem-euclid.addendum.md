<!-- Draft for cyrius: appended to docs/development/proposals/2026-12-02-exact-f64-fmod-and-rem-euclid.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). `lib/math.cyr` has the exact `f64_fmod` and `f32_fmod`
since cyrius 6.7.21. `_jnt64_fmod` and `_jnt_fmod` call them, and the transcription (`_jnt_fmod_core`) is gone. Old
and new agree on the special values and on 3,000,000 random triples, on x86_64 and aarch64. The zeitgeber keeps its
one-step path beside the full wrap, for the reason given below.

## A second consumer: jantu (2026-12-02), at binary32 too

jantu (Rust 1.2.0 → Cyrius 2.0.0) has the same need in circadian's `zeitgeber_correction`
(`jantu/rust-old/src/circadian.rs:164`). Its fallback is `rem_euclid(diff + half, period) − half`, with
`rem_euclid(x, m)` = `x % m`, plus m when that is negative. 1.2.0 is f32, so the remainder is binary32's in jantu's
f32 tier and binary64's in its f64 tier.

**Stand-in** (`jantu/src/mathx.cyr`, ledger L2). `_jnt_fmod_core` is hisab 3.5.0's exact `f64_fmod`, transcribed on
the bits. `_jnt64_fmod` is that function. `_jnt_fmod` widens two binary32 values, takes the binary64 remainder, and
narrows: exact, because the remainder of two binary32 values is itself a binary32 value.

**Measured** (probe P2, `jantu/docs/development/port-parity.md` §4.1). 10⁶ pairs per precision (raw patterns, phases
against periods, multiples of 24 moved by up to 3 ulps, extreme exponent gaps) hash identically to Python's
`math.fmod` on x86_64 ELF, aarch64 and PE.

**One thing for the proposal's Interactions section.** Callers that wrap with a one-step fast path before falling back
to `rem_euclid` cannot replace the pair with `rem_euclid` alone without changing results. In jantu's zeitgeber, 7,020
of the 118,209 sampled cases that take the fast path (5.9%) get different bits from the fallback alone: it rounds twice
(`+ half`, then `− half`) where the fast path rounds once.

**Ask.** The proposal as written, plus `f32_fmod` / `f32_rem_euclid`, or a documented statement that
`f32_from(f64_fmod(f32_to(x), f32_to(y)))` is exact.

<!-- Draft for cyrius: appended to docs/development/issues/2026-11-15-f32-returns-consts-and-f16.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). cyrius 6.7.23 accepts `: f32` returns and `const K:
f32`; the probe that pinned the refusals (`scripts/probes/p0_f32.cyr`) now pins that both work. jantu's public
functions keep returning the bits in an `i64`, and its f32 constants stay typed globals. With a typed return, integer
arithmetic on a result's bits (`f(x) + 1`) gives another answer with only a warning, and a `const` has no address to
take, so both wait for the next major version (`roadmap.md`).

## Also needed: jantu (2026-12-02, cyrius 6.7.18): a public API of 56 f32-returning functions

jantu (Rust 1.2.0 → Cyrius 2.0.0, ethology) keeps 1.2.0's f32 types in its 2.0.0. **56 of 1.2.0's 118 public functions
return an f32.** With `fn f(): f32` refused, every one returns its bits in an `i64`:

```cyrius
fn jnt_stress_drive_modifier(chronic_in: f32, is_anxiety_drive): i64 {  # f32
var m: f32 = jnt_stress_drive_modifier(c, 1);     # the caller must bind it to an f32
```

A consumer that binds the result to an untyped or f64 variable reads garbage silently. That is the main risk jantu's
port plan names for its public API (§11), and its migration guide and every example have to teach around it (ADR 002
row 1).

`const K: f32` is refused too. jantu's 10 f32 constants (the 8 `kin::Relatedness` values, `TAU` and `PI`) are typed
globals instead: `var JNT_KIN_RELATEDNESS_PARENT_OFFSPRING: f32 = 0.5;`. Probe P0 pins both refusals
(`jantu/scripts/probes/p0_f32.cyr`, `-D P0_F32_RETURN` and `-D P0_F32_CONST`).

**Ask.** As soorat's: `: f32` return types, and `const K: f32`. jantu would then add typed wrappers beside its `i64`
forms, keeping the `i64` forms until a major release.

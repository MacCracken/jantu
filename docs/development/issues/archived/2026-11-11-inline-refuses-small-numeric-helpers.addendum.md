<!-- Draft for cyrius: appended to docs/development/issues/2026-11-11-inline-refuses-small-numeric-helpers.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). cyrius 6.7.23 inlines a body with up to 6 parameters
and 64 tokens, `if`s and locals included. `_jnt_max`, `_jnt_min`, `_jnt_clamp`, `_jnt_sat_u32`, `_jnt_sat_u16` and the
f64 twins are `#inline` as written. The times before and after are in `docs/benchmarks-rust-v-cyrius.md`, 2.2.0.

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

## And on jantu's hot paths (2026-12-03, cyrius 6.7.18, M4)

By M4 the clamps are most of several functions' cost. A probe marks the four helpers `#inline` as written, and
6.7.18 refuses each with a warning:
- `max` and `min`: *body has control flow or a var declaration*;
- `clamp(x, lo, hi)`: *fn takes more than 2 parameters*;
- `clamp01`: *body exceeds 32 tokens*.

**max and min branch-free.** Rewritten as one expression, `b ^ ((a ^ b) & (0 - ((b != b) | (a > b))))` (Rust's NaN
rule, a selected on the bit patterns), they are taken. They give the same bits on every pair of the special binary32
and binary64 values, and jantu's 160,048 golden rows pass with them. But they buy nothing overall. In interleaved
pinned runs, `war_of_attrition_duration` (one `min`) went from 18 to 15 ns, while `producer_payoff` (one `max`) went
from 30–31 to 33–34 ns. max and min are 21 of jantu's 118 call sites. Not kept.

**The clamp is what matters.** The same functions with every clamp written in place as Rust's two `if`s give the same
bits and run in about half the time:
- `trait_pressure` (three clamps and a max): **25 → 14–15 ns**;
- `crossover` (five traits, each an `inherit_trait` with a clamp and a `HeritableTrait::new` with two): **145–147 →
  64–65 ns**.

Rust 1.2.0 runs them in 1 and 4 ns. jantu does not hand-inline: that would copy Rust's clamp rule to 97 sites.

**Ask** (adding to pravash's and ushma's): inline a body of three parameters with two `if`s and a local, about 20
tokens, as `clamp(x, lo, hi)` is. A pointer receiver (`new(out: *T, a, b)`) would take the next layer.

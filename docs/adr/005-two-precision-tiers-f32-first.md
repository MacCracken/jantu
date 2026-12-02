# 005 — Two precision tiers, f32 first

**Status**: Accepted (probe P6's full table is appended at M0 part 3)
**Date**: 2026-12-02

## Context

jantu 1.2.0 is f32 everywhere: state, parameters, `dt` and returns. Its consumers (bhava, kiran, joshua) use f32. The
Cyrius science stack it sits beside (rasayan, pramana, kimiya, mastishk 2.0) is f64.

**What Cyrius 6.7.18's `f32` can do** (probed on the installed toolchain, 2026-12-02; port plan §0.3):
- f32 is a first-class scalar: locals, parameters, globals and packed 4-byte struct fields, with single-precision
  arithmetic and comparisons bit-identical to binary32. soorat's P2 matched Rust on 15,318 values.
- `fn f(): f32` and `const K: f32` are refused; the bits returned in an `i64` and a typed global `var K: f32` work.
- An f64 literal right of an f32 is read as its low 32 bits, with a compile-time warning; an f32 copied into an f64
  keeps its bits silently.
- Correctly rounded binary32 functions can be built from correctly rounded binary64 (soorat's `crf32.cyr`, ADR 003).
- Generics refuse `f32` as a type argument, so one generic source cannot serve both precisions.

**What f32 costs 1.2.0** (measured 2026-12-02 with a Python model of the f32 path, port plan §3.2). Where a per-step
change falls below half a binary32 ulp of the state, the update rounds to nothing or to a whole ulp:

| Process | `dt` | f32 | Exact |
|---|---|---|---|
| `MemoryTrace::forget` at reinforcement count ≥ 27,958 | 1/60 | never decays | decays at 0.01 / (1 + 0.2·count) |
| … at count ≥ 55,920 / 167,768 / 1,677,717 | 1/30 / 0.1 / 1 | never decays | decays |
| … at count 100,000 | 0.1 | 19% fast | — |
| `StressState::recover`, resilience gain at safety 0.001 | 1/60 and 1/30 | 7.3% fast | +0.01·dt·safety per step |
| … at safety below ≈ 1.8e-4 | 1/60 | stops | grows |
| default habituation decay, unreinforced memory, chronic stress at safety 0.1 | 1/60 – 1 | within 0.7% | — |

The maintainer's direction (2026-12-02): "support both but lean into matching rust for time being".

## Decision

1. **2.0.0 is the f32 tier** (`jnt_*`, `Jnt*`): the same types as 1.2.0, every operation rounded to binary32 and
   every transcendental correctly rounded to binary32. It matches 1.2.0's bits wherever 1.2.0's libm rounded
   correctly, its JSON byte for byte (ADR 004) and its memory use. **It keeps the stalls above**, as 1.2.0 has them.
2. **2.1.0 adds the f64 tier** (`jnt64_*`, `Jnt64*`), the same formulas in binary64 with correctly rounded primitives.
   It removes the stalls.
3. **The f64 tier is generated, not written.** `scripts/gen_f64.py` transforms the hand-written f32 modules, tests and
   benches into `src/f64/` and their f64 twins, relying on the f32 conventions in `CLAUDE.md` (literals through
   `f32_from` or typed floats, results as bits in an `i64` marked `# f32` on the signature, transcendentals through
   `_jnt_cr_<fn>f`, widening only in the shims; no bit operations on floats in a module, which the script refuses). Anything it cannot express is a hand-written function in its exception list. From M1, every gate run
   checks `gen_f64.py --check` and that the generated files compile; f64 golden rows are gated from M8.
4. **One Python model, two precisions**: `gen.py --prec 32` rounds every operation to binary32 and uses MPFR at
   24 bits; `--prec 64` uses binary64 and 53 bits.
5. **Class F (measured, not gated)**: the f32 tier against 1.2.0's glibc bits (`libm_model.py`), and the f64 tier
   against the f32 tier, with every discrete flip listed here at M8.
6. **Names and bundles**: enum members, error codes and integer constants are `JNT_*`, shared. `[lib]` is the f32
   tier; `[lib.f64]` and `[lib.dual]` arrive with the f64 tier.

## Consequences

- **Positive**
  - Consumers keep 1.2.0's types, JSON and memory in 2.0.0, with correctly rounded results the same on every target.
  - Long-running consumers get an f64 tier without the stalls, from the same source and the same proof.
- **Negative**
  - The f32 tier's public functions return bits in an `i64`; a consumer that binds one to an untyped or f64 variable
    reads garbage silently. The migration guide and every example bind `var r: f32`.
  - jantu owns a source transform and a second bundle until Cyrius generics take `f32` (port plan L5).
  - The f32 tier keeps 1.2.0's stalls.
- **Neutral**
  - The model-change backlog (D11) moves to 2.2, after the f64 tier.
  - Probe P6 (M0 part 3) measures every stateful update in both tiers; its table is appended here.

## Alternatives considered

- **f64 only** (mastishk's D1). Rejected for now: it changes every type, doubles the soorat grid's memory and breaks
  1.x JSON compatibility.
- **f32 only.** Rejected: it leaves the stalls with no way out.
- **Two hand-written tiers.** Rejected: it doubles every review, and the copies would drift.
- **Generic functions over the precision.** Not possible at 6.7.18 (`f32` is refused as a type argument); revisit if
  L5 ships.

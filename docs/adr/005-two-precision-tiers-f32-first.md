# 005 — Two precision tiers, f32 first

**Status**: Accepted (probe P6's tables appended at M0 part 3)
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
  - The model-change backlog (D11) moves to 2.2, after the f64 tier. (To 2.3 since 2.2.0 went to the move to cyrius
    6.7.24.)
  - Probe P6 (M0 part 3) measured every stateful update in both tiers. Its tables are appended below, with the
    processes it found that the context table missed.

## As built (M2 part 1, 2026-12-02)

The first module, `stress`, settled three points the decision left open:
- **A module's precision-free part is a shared file.** Unit enums, their JSON codecs and Debug, and a struct's field-name
  lists depend on no precision. In a tier module, the transform would copy them, and `[lib.dual]` would define them
  twice. They go in `src/<module>_shared.cyr`, which both bundles take once, ahead of the tier module.
  `gen_f64.py` never transforms such a file, and keeps its names (`JntStressorType`, `jnt_stressor_type_to_json`) in
  tier code, as it keeps the shared files' helpers that have no `_jnt64_` twin.
- **Each module's suite is transformed with it.** `tests/<module>.tcyr` becomes `tests/f64/<module>.tcyr`, with its
  includes of tier modules pointed at their `src/f64/` twins. `cyrius test` runs both suites, so the f64 tier's code is
  executed and covered from the start; its golden rows still wait for M8.
- **The f64 tier compiles in every gate run** (`gen_f64.py --build`): `[lib]`'s list with each tier module replaced by
  its twin, compiled with no warning allowed. A float fault in a function nothing calls still warns, so the check
  covers all the code.

## Class F (1) report (M7 part 3, 2026-12-03)

**What 2.0.0 changes for a 1.2.0 user, bit for bit.** `scripts/oracle/libm_model.py` models 1.2.0's `std` build on
x86_64 Linux. It takes gen.py's f32 models and swaps in the host glibc's `expf`, `log1pf`, `sinf`, `cosf` and `powf`
(through ctypes) for MPFR's correctly rounded ones. That is what 1.2.0's math shim calls through `std`
(`rust-old/src/math.rs`). Its `sqrt` is `libm::sqrtf`, correctly rounded on both paths, and every binary32 operation
rounds on its own (SSE, and Rust never contracts to FMA).

Every golden module is regenerated under the model and compared row by row with the reference. The port equals the
reference at 0 ulp on every row (gated), so a row that differs is one where 2.0.0 and 1.2.0 give different bits. Two
NaNs compare equal, as in the harness.

The result is measured, not gated, and it depends on the glibc. The gates run the script so that it keeps working.
The model covers the calls 1.2.0 makes at run time: in the library, every transcendental's argument depends on a
parameter. 1.2.0's `no_std` build calls the `libm` crate instead, which is not modelled, since that would need Rust.

**glibc 2.44 against MPFR 4.2.2**, over the distinct arguments the corpus's generation calls each function with:

| glibc function | Distinct arguments | Misrounded | Share |
|---|---:|---:|---:|
| `expf` | 12,161 | 3 | 0.025% |
| `log1pf` | 1,270 | 0 | 0 |
| `sinf` | 803 | 14 | 1.7% |
| `cosf` | 7,377 | 120 | 1.6% |
| `powf` | 2,436 | 9 | 0.37% |

Every misrounding is 1 ulp. glibc misrounds 11 of P3's 32 midpoint arguments: 2 `sinf`, 4 `cosf` and 5 `powf`.

**The rows that differ: 33 of 177,169.**

| Module | Rows | Differ | Max ulp | Flips |
|---|---:|---:|---:|---:|
| math (the primitives' own rows) | 13,430 | 11 | 1 | 0 |
| midpoints (P3) | 32 | 11 | 1 | 0 |
| signals | 4,270 | 1 | 1 | 0 |
| lifecycle | 3,002 | 1 | 1 | 0 |
| circadian | 5,586 | 1 | 2 | 0 |
| migration | 2,979 | 8 | 1 | 0 |
| the 25 other modules | 147,870 | 0 | — | — |

- **Every difference is direct.** In each differing row the inputs agree and an output's last bit or two differs. No
  row's inputs carry a difference forward, so no session (class T) diverges.
- **There are no flips.** No integer, enum, boolean, error or text output differs, and no float changes sign or
  zero-ness or becomes NaN. So no threat response, dominant instinct, threshold test, season, count, JSON document or
  Debug text changes.
- **The examples print the same text.** Under the model, 1.2.0 prints byte for byte what 2.0.0 prints
  (`docs/examples/*.expected`, 4 of 4).
- **11 behaviour rows differ:** seven `migratory_urge` rows (`sinf` in the seasonal pulse), `migration_energy_cost`
  and `allometric_scale` (`powf`), `detection_probability` (`expf` in the sigmoid), and one `activity_level` row. That
  row is 2 ulp: its cosine is about −0.64, so `raw + 1` is about 0.36, a binade lower, where one ulp of the cosine is
  two ulps of the sum, and the normalization carries both through.
- **Most misroundings reach no row.** Of the 120 `cosf` misroundings, 9 are the primitives' own rows (math 5,
  midpoints 4) and 100 are the waveform scenario's per-minute samples. Those reach rows only as counts, the first peak
  and trough, a sum-based mean and the extremes, and none of them changes. Of the other 11, one changes the
  `activity_level` row above. The two `expf` misroundings met while generating `stress` change no row, and no
  `habituation` or `memory` row differs at all.

Every row that differs, the reference's value and the modelled 1.2.0 value:

| Module | Call | 2.0.0 (the reference) | 1.2.0 (modelled) | ulp |
|---|---|---|---|---:|
| math | `f32::cos(-5.2778463)` | 0.53580207 | 0.535802 | 1 |
| math | `f32::cos(4.8451486)` | 0.13236994 | 0.13236995 | 1 |
| math | `f32::sin(3.3663154)` | -0.22283605 | -0.22283606 | 1 |
| math | `f32::cos(-1.0536461)` | 0.49440506 | 0.49440503 | 1 |
| math | `f32::cos(-10.317044)` | -0.6276493 | -0.62764937 | 1 |
| math | `f32::sin(3.296343)` | -0.15413351 | -0.15413353 | 1 |
| math | `f32::sin(44.66588)` | 0.63157356 | 0.6315736 | 1 |
| math | `f32::sin(37.500477)` | -0.19733135 | -0.19733137 | 1 |
| math | `f32::cos(5.0154853)` | 0.2984768 | 0.29847682 | 1 |
| math | `f32::powf(0.056131277, -0.24521558)` | 2.0263498 | 2.02635 | 1 |
| math | `f32::powf(4134.6973, 0.086742945)` | 2.0592115 | 2.0592117 | 1 |
| midpoints | `f32::sin(9830.398)` | -0.34761325 | -0.34761328 | 1 |
| midpoints | `f32::sin(-9830.398)` | 0.34761325 | 0.34761328 | 1 |
| midpoints | `f32::cos(1.1004678e19)` | 0.9964101 | 0.99641013 | 1 |
| midpoints | `f32::cos(2.6364167e35)` | 0.98566973 | 0.9856698 | 1 |
| midpoints | `f32::cos(-1.1004678e19)` | 0.9964101 | 0.99641013 | 1 |
| midpoints | `f32::cos(-2.6364167e35)` | 0.98566973 | 0.9856698 | 1 |
| midpoints | `f32::powf(1.1312115e-33, -0.3)` | 7654860000.0 | 7654860300.0 | 1 |
| midpoints | `f32::powf(3.6680615e-26, 0.667)` | 1.0826282e-17 | 1.0826281e-17 | 1 |
| midpoints | `f32::powf(5.323034e-21, -0.3)` | 1208238.0 | 1208237.9 | 1 |
| midpoints | `f32::powf(2.178675e-14, 0.667)` | 7.7192375e-10 | 7.719238e-10 | 1 |
| midpoints | `f32::powf(3.4952205e24, 0.667)` | 2.3469153e16 | 2.3469155e16 | 1 |
| signals | `signals::detection_probability(0.7, 90.0, 100.0, 0.2)` | 0.057324193 | 0.05732419 | 1 |
| lifecycle | `lifecycle::allometric_scale(182.07257, 253.35872, 0.72264886)` | 10891.782 | 10891.783 | 1 |
| circadian | `circadian::CircadianClock::activity_level(ActivityPattern::Nocturnal, 11.749507, -11.573759, 0.96716845, 7.698371)` | 0.20875326 | 0.20875323 | 2 |
| migration | `migration::migratory_urge(40, 0.5, 0.5, MigrationStrategy::Obligate)` | 0.70834583 | 0.7083459 | 1 |
| migration | `migration::migratory_urge(42, 0.5, 0.5, MigrationStrategy::Obligate)` | 0.7293077 | 0.7293078 | 1 |
| migration | `migration::migratory_urge(198, 0.5, 0.5, MigrationStrategy::Obligate)` | 0.41093245 | 0.41093248 | 1 |
| migration | `migration::migratory_urge(40, 0.5, 0.5, MigrationStrategy::Partial)` | 0.55417293 | 0.554173 | 1 |
| migration | `migration::migratory_urge(156, 0.5, 0.5, MigrationStrategy::Partial)` | 0.47620752 | 0.4762075 | 1 |
| migration | `migration::migratory_urge(198, 0.5, 0.5, MigrationStrategy::Partial)` | 0.40546623 | 0.40546626 | 1 |
| migration | `migration::migratory_urge(345, 0.5, 0.5, MigrationStrategy::Partial)` | 0.43500906 | 0.4350091 | 1 |
| migration | `migration::migration_energy_cost(18.3409, 0, 0.6793087)` | 0.55971444 | 0.5597145 | 1 |

## As built (M8, 2.1.0, 2026-12-11)

The f64 tier ships as the decision has it, generated whole by `scripts/gen_f64.py` from the f32 source:
- **Bundles.** `[lib.f64]` is `[lib]` with each f32-tier module replaced by its twin (`dist/jantu-f64.cyr`, which
  stands alone), and `[lib.dual]` is `[lib]` then the twins (`dist/jantu-dual.cyr`). `gen_f64.py` writes both lists
  into `cyrius.cyml` from `[lib]`; `--build` compiles both warning-free and `scripts/dce_check.py` runs a consumer of
  each. A program takes one bundle, never two: each holds the shared files.
- **Golden rows.** `gen.py`'s module builders take the tier; at binary64 they write `tests/golden/f64/<module>.tsv`
  (92,768 rows, 23 modules: every module but bhava's, whose rows model bhava 2.1.0's binary32 bridge). The f32 rows
  are byte for byte 2.0.2's.
- **Harness.** The module dispatchers moved to `tests/parity_tier.cyr`, written under the f32 conventions (a result
  through `_par_got_g`, float slices as typed arrays and pointers), which `gen_f64.py` transforms into
  `tests/f64/parity_tier.cyr` (`_par_got_g` → `_par_got_f`, its one test-side twin) and drives from the generated
  `tests/f64/parity.tcyr`. Every f64 row is at 0 ulp.
- **What the transform could not carry**: the binary32 primitives' exact paths (`_jnt_cr_*f_exact`) have no f64 twin.
  Their benches moved to `tests/crf32.bcyr`, which is never transformed, and `gen_f64.py` refuses the call elsewhere.
  (Since 2.2.0 the exact paths are ganita's binary32 functions, and the same rule holds for them.)

**Class F (2), on the port.** P6's stall thresholds (the appendix) are the model's. `tests/precision.tcyr` runs the
port one step just past six of them, both tiers in one program: memory `forget` at count 30,000, chronic decay at
safety 0.0003, `apply_stressor(4e-7)`, `DriveLevel::increase(2e-8)` at 0.75, `Pheromone::evaporate(2e-8)` and
`expose(1e-5)` at sensitization 100, all at dt = 1/60 where it applies. At each the f32 tier leaves the state unchanged,
as 1.2.0 does, and the f64 tier moves it. `docs/guides/precision.md` names the stalls when it says which tier to choose.

## Alternatives considered

- **f64 only** (mastishk's D1). Rejected for now: it changes every type, doubles the soorat grid's memory and breaks
  1.x JSON compatibility.
- **f32 only.** Rejected: it leaves the stalls with no way out.
- **Two hand-written tiers.** Rejected: it doubles every review, and the copies would drift.
- **Generic functions over the precision.** Not possible at 6.7.18 (`f32` is refused as a type argument); revisit if
  L5 ships. It shipped in cyrius 6.7.21, and 2.2.0 keeps the generated tier: both tiers' structs and functions are
  public under their own names, so generic bodies would need a second set of names over them (`roadmap.md`).

## Appendix: probe P6 (M0 part 3, 2026-12-02)

`scripts/probes/p6_f32_stall.py` models every stateful update of 1.2.0 in the source's operation order, once in
binary32 (exp correctly rounded) and once in binary64. It bisects each update's stall threshold on the model, and
measures the effective rate over 1,000 steps at points near the thresholds. Nothing here runs Rust (ADR 001). The f64
tier's thresholds sit about 2²⁹ lower: no realistic parameter reaches them.

### Stall thresholds

One update leaves the state unchanged below these values (state near 0.75 for decays, at the value shown for additions).

| Update | Parameter | dt | f32 tier | f64 tier |
|---|---|---|---|---|
| any `x *= exp(−k·dt)` decay | rate k | 1/60 | k ≤ 1.79e-06 | k ≤ 3.33e-15 |
| any `x *= exp(−k·dt)` decay | rate k | 1/30 | k ≤ 8.94e-07 | k ≤ 1.67e-15 |
| any `x *= exp(−k·dt)` decay | rate k | 0.1 | k ≤ 2.98e-07 | k ≤ 5.55e-16 |
| any `x *= exp(−k·dt)` decay | rate k | 1 | k ≤ 2.98e-08 | k ≤ 5.55e-17 |
| memory `forget`: k = 0.01/(1 + 0.2·count) | reinforcement count | 1/60 | ≥ 27,958 | ≥ 15,011,998,757,897 |
| memory `forget`: k = 0.01/(1 + 0.2·count) | reinforcement count | 1/30 | ≥ 55,920 | ≥ 30,023,997,515,799 |
| memory `forget`: k = 0.01/(1 + 0.2·count) | reinforcement count | 0.1 | ≥ 167,768 | ≥ 90,071,992,547,405 |
| memory `forget`: k = 0.01/(1 + 0.2·count) | reinforcement count | 1 | ≥ 1,677,717 | ≥ 900,719,925,474,095 |
| stress `recover`, chronic: k = 0.005·safety·resilience | safety·resilience | 1/60 | ≤ 0.000358 | ≤ 6.66e-13 |
| stress `recover`, chronic: k = 0.005·safety·resilience | safety·resilience | 1/30 | ≤ 0.000179 | ≤ 3.33e-13 |
| stress `recover`, chronic: k = 0.005·safety·resilience | safety·resilience | 0.1 | ≤ 5.96e-05 | ≤ 1.11e-13 |
| stress `recover`, chronic: k = 0.005·safety·resilience | safety·resilience | 1 | ≤ 5.96e-06 | ≤ 1.11e-14 |
| stress `recover`, resilience += 0.01·dt·safety·(1 − acute), at 0.75 | safety·(1 − acute) | 1/60 | ≤ 0.000179 | ≤ 3.33e-13 |
| stress `recover`, resilience += 0.01·dt·safety·(1 − acute), at 0.75 | safety·(1 − acute) | 1/30 | ≤ 8.94e-05 | ≤ 1.67e-13 |
| stress `recover`, resilience += 0.01·dt·safety·(1 − acute), at 0.75 | safety·(1 − acute) | 0.1 | ≤ 2.98e-05 | ≤ 5.55e-14 |
| stress `recover`, resilience += 0.01·dt·safety·(1 − acute), at 0.75 | safety·(1 − acute) | 1 | ≤ 2.98e-06 | ≤ 5.55e-15 |
| `DriveLevel` ± a, `TerritoryMark::decay(a)`, at 0.1 | amount a per call | any | ≤ 3.73e-09 | ≤ 6.94e-18 |
| `DriveLevel` ± a, `TerritoryMark::decay(a)`, at 0.5 | amount a per call | any | ≤ 2.98e-08 | ≤ 5.55e-17 |
| `DriveLevel` ± a, `TerritoryMark::decay(a)`, at 0.75 | amount a per call | any | ≤ 2.98e-08 | ≤ 5.55e-17 |
| stress `apply_stressor`: chronic += 0.05·i·(2 − resilience), at 0.5, resilience 1 | intensity i | — | ≤ 5.96e-07 | ≤ 1.11e-15 |
| habituation `expose`: sensitization += 0.3·i, at 1 (no ceiling) | intensity i | — | ≤ 1.99e-07 | ≤ 3.7e-16 |
| habituation `expose`: sensitization += 0.3·i, at 10 (no ceiling) | intensity i | — | ≤ 1.59e-06 | ≤ 2.96e-15 |
| habituation `expose`: sensitization += 0.3·i, at 100 (no ceiling) | intensity i | — | ≤ 1.27e-05 | ≤ 2.37e-14 |
| pheromone `evaporate(r)`: x *= 1 − r | rate r | any | ≤ 2.98e-08 (1 − r rounds to 1) | ≤ 5.55e-17 |

### Rate errors over 1,000 steps (effective rate against exact)

| Update | Point | dt | f32 tier | f64 tier |
|---|---|---|---|---|
| memory `forget` | count 1,000 (k = 4.98e-05) | 1/60 | +0.7% | -5e-11% |
| memory `forget` | count 1,000 (k = 4.98e-05) | 0.1 | -0.3% | -1e-09% |
| memory `forget` | count 10,000 (k = 5e-06) | 1/60 | -28.4% | -3e-08% |
| memory `forget` | count 10,000 (k = 5e-06) | 0.1 | -4.6% | -3e-09% |
| memory `forget` | count 100,000 (k = 5e-07) | 1/60 | -100.0% | +4e-07% |
| memory `forget` | count 100,000 (k = 5e-07) | 0.1 | +19.2% | +9e-08% |
| stress resilience gain | safety 0.01, acute 0 | 1/60 | +0.1% | +7e-10% |
| stress resilience gain | safety 0.01, acute 0 | 0.1 | +0.1% | -5e-10% |
| stress resilience gain | safety 0.001, acute 0 | 1/60 | +7.3% | +1e-08% |
| stress resilience gain | safety 0.001, acute 0 | 0.1 | +1.3% | +3e-09% |
| stress resilience gain | safety 0.0002, acute 0 | 1/60 | +78.8% | -5e-08% |
| stress resilience gain | safety 0.0002, acute 0 | 0.1 | -10.6% | +3e-09% |
| habituation decay (default 0.003) | k = 0.003 | 1/60 | +0.02% | +8e-11% |
| sensitization decay (default 0.05) | k = 0.05 | 1/60 | -0.00% | +6e-12% |
| acute stress, safety 1 | k = 0.1 | 1/60 | +0.00% | -2e-12% |
| chronic stress, safety 0.1, resilience 0.5 | k = 0.00025 | 1/60 | +0.35% | -1e-09% |

### What P6 adds to the context table

The context table holds for memory and resilience. P6 confirms these, at the thresholds above:
- `forget` stops at reinforcement count ≥ 27,958 at dt = 1/60, and decays 19% fast at count 100,000 and dt = 0.1;
- resilience gain is 7.3% fast at safety 0.001 and stops below safety·(1 − acute) ≈ 1.8e-4 at dt = 1/60.

The model also found processes the context table did not list. Each one is a behaviour the f32 tier keeps, as 1.2.0
does, and the f64 tier removes:
- **Memory decays too slowly well before it stops**: 28% slow at count 10,000 and dt = 1/60.
- **Chronic stress stops decaying** at safety·resilience ≤ 3.6e-4 (dt = 1/60), for example safety 0.0003 at full
  resilience. A chronically stressed animal in a nearly unsafe place keeps its chronic stress forever. At safety 0.1
  and resilience 0.5 it is within 0.35%.
- **Small per-call amounts vanish.** `DriveLevel::increase` / `decrease` and `TerritoryMark::decay` do nothing for
  amounts ≤ 3.0e-8 near 0.5–0.75 (≤ 3.7e-9 near 0.1). So `apply_stressor` adds no chronic stress below intensity
  6e-7, and `Pheromone::evaporate(r)` does nothing for r ≤ 3.0e-8, because 1 − r rounds to 1.
- **Sensitization stops growing** as it climbs, since `expose` has no ceiling. At sensitization 100, an exposure below
  intensity 1.3e-5 adds nothing.

None changes a discrete outcome at 1.2.0's defaults. Each needs a rate, an amount or a dt far below them, or a count
in the tens of thousands. Each is a class F row at M8, in both tiers, and `docs/guides/precision.md` (M8) names them
when it says which tier to choose.


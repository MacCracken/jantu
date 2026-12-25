# 003 — Correct rounding at both precisions

**Status**: Accepted
**Date**: 2026-12-02

## Context

jantu 1.2.0 calls these through its private `src/math.rs`: glibc's f32 functions when built with `std`, the `libm`
crate without, so its bits depend on the build and the host:

- `exp` at 10 sites (stress, habituation and memory decay, `social_recognition`, hunt success, the signal sigmoid,
  the bridge's temperature curve);
- `ln_1p` at 3 (mating competition, the refuge penalty);
- `cos` at 3 (circadian activity), `sin` at 1 (the seasonal pulse);
- `powf` at 2 (Kleiber scaling, migration energy cost).

Neither is correctly rounded everywhere: soorat measured glibc's `cosf` misrounding about 1 argument in 75. The Cyrius
6.7.18 builtins are within 1 ulp but not correctly rounded, and `exp` / `ln` give different bits on x86 (x87) and
aarch64 (a polyfill); ganita's `ganita_f32_*` narrow those builtins. The stdlib has no `log1p` or `fmod`, and its
`f64_min` / `f64_max` ignore a NaN only as the first operand, where Rust ignores it in either position; jantu has 116
`min` / `max` / `clamp` sites and 4 NaN-sanitising `clamp01`s.

The maintainer's standing policy, shared by kimiya, ushma, rasayan, pramana and mastishk, is to be better than glibc.
Under ADR 001 the golden values are correctly rounded at each tier's precision, so the port's primitives must be too.

## Decision

1. **Every transcendental jantu calls is correctly rounded and target-independent, in both tiers.**
   - **binary64**: `exp`, `pow`, `sin` and `cos` vendored from kimiya 2.0.1, and `log1p` from pramana 2.0.1's
     `crmath_ext.cyr` (both 2.0.2 from jantu 2.0.2: the same results but for a signaling NaN, now quieted, and kimiya's
     tables as `const` string literals), by `scripts/vendor_crmath.py` (pramana's and mastishk's tool): the dependency
     closure of those roots, renamed `_km_` → `_jnt_km_` and `_pmn_` → `_jnt_`, in `src/crmath.cyr` and
     `src/crmath_data.cyr`. `--check` re-derives both from the tags. The f64 tier calls them as `_jnt64_cr_*`. (From
     2.2.0 they are ganita's; see "the primitives from ganita" below.)
   - **binary32**: `_jnt_cr_expf`, `_jnt_cr_log1pf`, `_jnt_cr_sinf`, `_jnt_cr_cosf` and `_jnt_cr_powf` in
     `src/crf32.cyr`, by soorat's method: evaluate the correctly rounded binary64 function on the widened argument and
     narrow it. The narrowing is the correctly rounded binary32 unless the binary64 result is exactly an f32
     midpoint; then the function's accurate path settles the tie. Probe P3 enumerates every such argument over all
     2³² inputs for the one-argument functions, and each becomes a golden row.
   - `sqrt` and `ceil` go through f64 (`f32_from(f64_sqrt(f32_to(x)))`), which is correctly rounded in binary32 too,
     since 53 ≥ 2·24 + 2.
   - `UPSTREAM(L1)` until ganita's correctly rounded tier lands, with a binary32 tier.
2. **Rust's semantics where they are load-bearing**, in jantu's own `src/mathx.cyr`, at both precisions:
   `_jnt_min`, `_jnt_max` and `_jnt_clamp` follow Rust's NaN rules; `_jnt_clamp01` keeps 1.2.0's NaN → 0;
   `_jnt_is_finite` and `_jnt_is_nan` are bit tests; `_jnt_fmod` is exact (`UPSTREAM(L2)`, after mastishk's
   stand-in), and an f32 `fmod` computed exactly in f64 narrows exactly.
3. **Class C compares at 0 ulp against the MPFR-evaluated reference at the tier's precision.** There is no "accepted
   where glibc misrounds" category. A port value that matches glibc's misrounding on a row is a failure. 1.2.0's glibc
   bits are measured as class F, not gated.
4. **Functional parity is unchanged.** Results, error codes, check order and branches follow the spec. If a correctly
   rounded primitive changes a branch, the reference takes the other branch, and so must the port.

## Consequences

- **Positive**
  - Results are the best each precision can hold, and identical on x86_64 ELF, PE and aarch64. The 1.2.0 backlog item
    "force libm for bit-identical results" is met by construction.
- **Negative**
  - jantu carries another private copy of the primitives, plus a binary32 narrowing layer, larger than jantu itself,
    until ganita's correctly rounded tier lands. It joins that issue as a consumer. (Over since 2.2.0.)
  - A correctly rounded `exp` costs several times glibc's `expf`. This is measured (probe P9), not gated.
- **Neutral**
  - Bit-identical speedups stay in scope: caching `exp(−rate·dt)` per (`rate`, `dt`), or later a dedicated binary32
    algorithm per function, checked against the narrowing over all 2³² inputs.

## As built: the binary32 exp's fast path (M2, 2026-12-02)

The decision fixes what the binary32 functions return, not how. `_jnt_cr_expf` now evaluates e^x in binary64 to
under 2⁻⁴⁵ (kimiya's reduction and table, a degree-3 polynomial). It narrows that value only when it lies more than
1,024 binary64 ulps from a binary32 midpoint; otherwise it takes the exact path, M0's function. An exhaustive
comparison of all 2³² binary32 arguments (probe P12, port-parity.md §4.8) found no difference from the exact path. The
fast value's largest error is 165 ulps. It halves `expf`'s cost (52 to 26 ns). The other binary32 functions keep the
exact path; the same method, with its own exhaustive scan, would serve each.

## As built: the binary32 log1p's fast path (M4, 2026-12-03)

`_jnt_cr_log1pf` takes the same method: ln(1 + x) in binary64 to under 2⁻⁴⁸ (a degree-6 series below |x| = 2⁻⁸,
kimiya's ln reduction and table with a degree-5 polynomial above), narrowed unless within 1,024 binary64 ulps of a
binary32 midpoint, the exact path for everything else. Probe P13 (port-parity.md §4.9) compared all 2³² binary32
arguments with the exact path: no difference, the fast value's largest error 5 ulps, 5,771 fallbacks. It cuts
`log1pf` from 98 to 35 ns and landscape's `perceived_risk` from about 143 to 68 ns. `sinf`, `cosf` and `powf` keep the
exact path.

## As built: the binary32 pow's fast path (M4, 2026-12-03)

`_jnt_cr_powf` takes the same method for a binary32 x > 0 and y ≠ 0, both finite, whose x^y is a binary32 normal in
[2⁻¹²⁵, 2¹²⁷). ln x is a double-double from kimiya's ln table, exact in its reduction for x's 24 bits. The product
y·ln x keeps its high part exact by y's 24 bits. e^t comes from kimiya's exp table with a degree-4 polynomial. The
result, under 2⁻⁵⁰ of x^y, narrows unless it lies within 1,024 binary64 ulps of a binary32 midpoint; everything else
takes the exact path. With two arguments the proof cannot be exhaustive. Probe P14 (port-parity.md §4.10) compared
every binary32 x at jantu's four exponents and at 0.5 and 2, and 2³⁰ seeded pairs, with the exact path: no
difference, and the fast value's largest error 1 ulp. It cuts `powf` from 145 to 89 ns and lifecycle's three laws from
about 160 to 97 ns.

## As built: the binary32 sin's and cos's fast path (M5, 2026-12-03)

`_jnt_cr_sinf` and `_jnt_cr_cosf` take the same method for 0 < |x| < 2²⁰ with a result at least 2⁻¹²⁵ in size. The
value comes from kimiya's Cody–Waite reduction by π/2 (no binary32 below 2²⁰ lies within 2⁻²⁷·⁸ of a multiple of π/2)
and its sin/cos table at i/256 with short polynomials, in plain binary64, under 2⁻⁴⁹ of f(|x|). It narrows unless it
lies within 1,024 binary64 ulps of a binary32 midpoint; everything else takes the exact path. Probe P15
(port-parity.md §4.11) compared all 2³² binary32 arguments of each with the exact path: no difference, and the fast
value's largest error 3 ulps. It cuts `sinf` and `cosf` from about 95 to 45 ns and circadian's `activity_level` from
about 125 to 70 ns. Every binary32 transcendental of the f32 tier now has a proven fast path.

## As built: the primitives from ganita (2.2.0, 2026-12-24)

ganita has a correctly rounded tier at both widths since its 1.5.0 (cyrius 6.7.19), so the vendored copies are gone:
`src/crmath.cyr`, `src/crmath_data.cyr`, `scripts/vendor_crmath.py`, and the narrowing with its midpoint tie-break in
`src/crf32.cyr`. `UPSTREAM(L1)` is closed. The decision stands; only who provides the functions changes:
- **binary64:** `_jnt64_cr_exp`, `_log1p`, `_sin`, `_cos` and `_pow` are `ganita_f64_*_cr` under the names the f64
  tier's transform writes.
- **binary32:** the fast paths above stay, and where one cannot decide it calls `ganita_f32_*_cr`, where the sections
  above say "the exact path". They stay for speed: ganita's binary32 functions take 1.8 to 2.6 times as long
  (`docs/benchmarks-rust-v-cyrius.md`, 2.2.0). The three tables and the constants the fast paths read are
  `src/crf32_data.cyr`, which `gen.py` writes, each entry rounded once from its exact value.
- **The remainder** (decision 2, `UPSTREAM(L2)`) is `lib/math.cyr`'s `f64_fmod` and `f32_fmod`, exact since cyrius
  6.7.21.
- **What changed for a caller:** `pow(+1, sNaN)` and `pow(sNaN, ±0)` in the f32 tier are a quiet NaN, as glibc gives
  them and as the f64 tier gave them already; 2.1.0's f32 tier gave 1. `docs/development/port-parity.md` §44 has the
  comparison with 2.1.0's functions.

## Alternatives considered

- **The stdlib builtins or ganita's f32 functions (≤ 1 ulp).** Rejected: not correctly rounded, and not the same bits
  on every target. (ganita's `_cr` functions, which did not exist then, are both: see 2.2.0 above.)
- **Matching glibc's bits.** Rejected: it defines correct as one implementation's output, which ADR 001 rules out.
- **Narrowing the binary64 result without the midpoint test.** Rejected: double rounding gives the wrong binary32 at
  every argument whose binary64 result is an exact midpoint.

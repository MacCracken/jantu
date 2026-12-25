<!-- Draft for ganita: appended to docs/development/issues/2026-11-09-correctly-rounded-exp-sin-cos-hypot.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). ganita has the correctly rounded tier since 1.5.0
(cyrius 6.7.19), at both widths. jantu calls `ganita_f64_exp_cr`, `_log1p_cr`, `_sin_cr`, `_cos_cr` and `_pow_cr` for
its f64 tier and their `ganita_f32_*_cr` twins for its f32 tier. The vendored copies (`src/crmath.cyr`,
`src/crmath_data.cyr`), `scripts/vendor_crmath.py` and the narrowing functions (`_jnt_cr_expf_exact` and its four
siblings, `_jnt_f32_pick`) are gone. All 32 midpoint arguments below are correctly rounded by ganita. jantu keeps its
binary32 fast paths, because ganita's binary32 functions take 1.8 to 2.6 times as long
(`docs/benchmarks-rust-v-cyrius.md`, 2.2.0); they fall back on ganita.

## An eighth consumer: jantu (2026-12-02), and the binary32 tier at five functions

jantu (Rust 1.2.0 → Cyrius 2.0.0, ethology; `jantu/docs/development/jantu-port-plan.md` §3.4, ledger L1) is f32
throughout. Its 2.0.0 ships an f32 tier with 1.2.0's types, and 2.1.0 a generated f64 tier (its ADR 005). It calls
`exp`, `ln_1p`, `sin`, `cos` and `powf`, so it needs all five correctly rounded **at binary32 and at binary64**.
Meanwhile it vendors kimiya's exp, pow, sin and cos and pramana's log1p (tags 2.0.1, then 2.0.2 from jantu 2.0.2): 54
functions, 6 tables and 33 scalars (`jantu/scripts/vendor_crmath.py`). It builds binary32 from them by soorat's
narrowing method (`jantu/src/crf32.cyr`).

**Why the binary32 tier needs more than narrowing** (probe P3, `jantu/docs/development/port-parity.md` §4.2). Narrowing
a correctly rounded binary64 result to binary32 is correctly rounded except where that result lands exactly on a
binary32 midpoint. There, only the accurate path's unrounded value can decide the side. jantu enumerated every such
argument:
- `expf`, `log1pf`, `sinf`, `cosf`: all 2³² binary32 inputs;
- `powf`: every positive base at the library's five exponents, 10.7 · 10⁹ arguments.

The scan found **32 midpoint arguments, and plain narrowing misrounds 18 of them**: log1p 9 of 11, sin 2 of 4, cos 4
of 8, powf 3 of 9; exp has none. jantu decides each from the accurate path's triple-double, and all 32 agree with MPFR
at 24 bits. The list is `jantu/scripts/oracle/f32_midpoints.tsv`, and each entry is a golden row on three targets.

**What it costs** (P9, x86_64, 2 · 10⁶ calls on jantu's ranges, an 11 ns loop floor included):

| | binary32 (narrowed, tie-broken) | binary64 | the builtin, narrowed (not CR) |
|---|---|---|---|
| exp | 65 ns | 59 ns | 30 ns |
| log1p | 106 ns | 104 ns | 38 ns |
| sin | 113 ns | 101 ns | 55 ns |
| cos | 109 ns | 100 ns | 55 ns |
| pow | 159 ns | 154 ns | 86 ns |

The tie-break costs about 6 ns per binary32 call, once a two-test fast path on the result's bits rules out a midpoint
for every normal result.

**Ask.** Add the binary32 tier to the shared correctly rounded tier soorat asked for: `exp`, `log1p`, `sin`, `cos` and
`pow` at least, each narrowing plus the accurate-path tie-break, with the 32 arguments above as test rows. jantu would
then drop its private copy of the binary64 functions (vendored from kimiya and pramana) and `crf32.cyr`.

**Since M2 (2026-12-02): a binary32 fast path.** jantu's `_jnt_cr_expf` now evaluates e^x in binary64 to 2⁻⁴⁵ and
narrows it when the result's low 29 bits are more than 1,024 ulps from a binary32 midpoint (CORE-MATH's method). Else
it falls back to the narrowing above, about 1 argument in 10⁶. An exhaustive comparison of all 2³² binary32 arguments
found no difference, with a largest error of 165 ulps, and the call went from 52 to 26 ns. A binary32 tier in ganita
could take that shape for each function, with the narrowing as the fallback.

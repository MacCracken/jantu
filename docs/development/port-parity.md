# jantu port parity — measured baselines and probe results

The record of what the port's checks measured, milestone by milestone: the math check, the generated data, the
harness baselines on three targets, the probes, then each module's parity. The port plan
([`jantu-port-plan.md`](jantu-port-plan.md)) says what to measure, and this file says what was found.

## 0. Math check: the stdlib against Rust's float semantics (M0 step 4, 2026-12-02)

**Probe:** `scripts/probes/p0_math.cyr` (`cyrius build scripts/probes/p0_math.cyr build/p0_math && ./build/p0_math`,
Cyrius 6.7.18, x86_64 Linux). It is mastishk's probe 0 (rasayan 2.0.1's before it) without its `powi` and `as u64`
sections, which jantu does not need, plus jantu's `as usize`, `%` and f32 sections. **The 108 lines the two probes
share are byte-identical** to mastishk's run on this toolchain, and mastishk's were byte-identical to rasayan's, so
their findings ([mastishk §0](../../../mastishk/docs/development/port-parity.md),
[rasayan §0](../../../rasayan/docs/development/port-parity.md)) hold for jantu exactly. **The reference side** is the
golden `math` rows (`tests/golden/math.tsv`, M0 part 2c), which `scripts/oracle/gen.py` writes from Rust 1.100's
recorded semantics, the rules below.

### 0.1 What carries over from mastishk's and rasayan's §0

- **`min` / `max`.** Rust ignores a NaN operand in either position, and on (±0, ∓0) returns the second operand. The
  stdlib's `f64_min` / `f64_max` (`a < b ? a : b`) agree except for a NaN in the **second** slot, which they return.
  The same holds for Rust's `f32::min` / `f32::max`.
- **`clamp`.** Rust's `x < lo → lo`, then `x > hi → hi`. NaN passes through, and −0 stays −0. `f64_clamp` is the same.
  Every one of jantu's 97 clamps has literal bounds with lo ≤ hi, so Rust's panic branch is unreachable.
- **Comparisons.** Typed float comparisons are IEEE: NaN compares false, and `+0 == −0`.
- **`is_nan` / `is_finite`.** Neither is in the stdlib. They are bit tests, or `x != x` and `(x − x) == 0`.
- **`round`.** Cyrius's `f64_round` rounds ties to even, unlike Rust's `round`. jantu's library calls no `round`.
- **`ceil`** is IEEE: `ceil(−0.5)` is −0.
- **Signed zeros.** `+ − × ÷` are IEEE. The trap is negation: Rust's `-z` for z = +0 is −0, and so is Cyrius's unary
  minus on a typed float, but `0.0 - z` is +0. The port writes unary minus wherever Rust writes `-x`.

### 0.2 jantu's additions

**`as usize` from a float.** soorat's grid binning (`fx as usize`, `cells as usize`) casts only after `>= 0` and
finiteness checks, so its values are small and non-negative there. `f64_to` truncates like Rust inside that range
(`63.99999999999999` → 63), keeps negatives negative where Rust gives 0, and gives i64::MAX from 2⁶³ on where Rust
goes to u64::MAX. The port's `_jnt_to_usize` / `_jnt64_to_usize` transcribe Rust's cast: NaN and negatives give 0,
and 2⁶³ and past give i64::MAX (ADR 002 row 7).

**`%` on float values compiles silently, at both precisions.** `7.5 % 2.0` on two f64 gives 8444249301319680 and
`7.5f % 2.0f` on two f32 gives 15728640: the integer remainders of the bit patterns, with no warning. jantu's one float
remainder (circadian's `rem_euclid` fallback) is ported on the exact `_jnt_fmod` / `_jnt64_fmod`, after mastishk's
stand-in (`UPSTREAM(L2)`).

**f32, the f32 tier's arithmetic.**

| Case | Result | Rust 1.100 |
|---|---|---|
| `0/0`, `1/0`, unary `-(+0)` | `0xffc00000`, `0x7f800000`, `0x80000000` | NaN, +inf, −0 |
| NaN `>` / `<` 0; NaN `!=` NaN; `+0 == −0` | 0, 0; 1; 1 | the same |
| `var x: f32 = 0.1;` / `= 0.15;` | `0x3dcccccd` / `0x3e19999a` | rustc's literals: the same |
| `1.5 * 0.1` in binary32 | `0x3e19999a` | the same |
| `(−0) + (−0)`, `(+0) − (+0)`, `1 + (−0)` | −0, +0, 1 | the same |
| `f32_to(0.1f)` | `0x3fb99999a0000000` | the exact widening |
| `var y: f64 = 0.1f` | `0x3dcccccd` in the f64's bits | Rust has no such implicit copy; the port widens only with `f32_to` |
| `f32_from(f64_from(u32::MAX))`, `… (2²⁴ + 1)` | `0x4f800000`, `0x4b800000` | `as f32`: the same (one rounding, ties to even) |
| `var x: f32 = 1.0000000596046448;` | **`0x3f800000`** | rustc's nearest binary32 is **`0x3f800001`** |

The last row is the decimal → f64 → f32 double rounding of I/2026-11-12-no-f32-decimal-parse: that text's binary64 is
exactly the binary32 midpoint above 1, and the tie goes to even. It is why D9 checks every f32 literal against MPFR at
24 bits and writes the bit pattern for any that would round differently.

**The toolchain facts the f32 helpers rely on** (scratch probes, 2026-12-02, kept as P0 at M0 part 3): an f32 returned
from a `: i64` function comes back as its bits with the upper 32 bits clear; an `i64` call result passed straight to an
`f32` parameter keeps its bits; an untyped word assigned to `var r: f32` keeps its bits; `load32(&x)` on an `f32`
parameter gives its bits; generics refuse `f32` as a type argument.

### 0.3 The helpers the port needs (`src/mathx.cyr`)

Both tiers, hand-written (`_jnt_*` take `: f32` and return the bits; `_jnt64_*` take and return `f64`). A scratch
check of 28 cases against Rust's rules passed on 2026-12-02; the golden `math` rows gate them from M0 part 2c.

| Helper | Must reproduce | Form |
|---|---|---|
| `_jnt_max` / `_jnt_min` (+ `64`) | Rust: a NaN operand is ignored; (±0, ∓0) gives the second | `b` NaN → `a`; else `a > b ? a : b` / `a < b ? a : b` |
| `_jnt_clamp` (+ `64`) | Rust's two comparisons; NaN and −0 pass through | `f64_clamp`'s form |
| `_jnt_clamp01` (+ `64`) | 1.2.0's `x.max(0.0).min(1.0)`: NaN → 0, −0 → +0 | the two helpers above |
| `_jnt_is_nan` / `_jnt_is_finite` (+ `64`) | Rust's predicates on every bit pattern | `x != x`; the exponent bit test (f32), `(x − x) == 0` (f64) |
| `_jnt_abs` (+ `64`) | the sign bit cleared, NaN payload kept | bit mask (f32), `f64_abs` (f64) |
| `_jnt_to_usize` (+ `64`) | Rust's saturating cast, i64::MAX from 2⁶³ | NaN or negative → 0; else `f64_to` |
| `_jnt_of_int` (+ `64`) | `n as f32` / `n as f64` | `f32_from(f64_from(n))` (one rounding below 2⁵³) / `f64_from` |
| `_jnt_sqrt` (+ `64`) | correctly rounded √ | `f64_sqrt`, narrowed (exact since 53 ≥ 2·24 + 2) |
| `_jnt_ceil` (+ `64`) | IEEE ceil, −0 kept | `f64_ceil`, narrowed (exact) |
| `_jnt_fmod` (+ `64`) | C's exact `fmod` | `_jnt_fmod_core`, hisab 3.5.0's `f64_fmod` transcribed (`UPSTREAM(L2)`); a binary32 remainder narrows exactly |
| negation | Rust's `-x` | unary minus on a typed float |

The correctly rounded transcendentals are `src/crmath.cyr` (binary64) and `src/crf32.cyr` (binary32), M0 part 2b (§1).

## 1. Correctly rounded primitives (M0 part 2b, 2026-12-02)

**Vendored binary64** (`scripts/vendor_crmath.py`, `--check` re-derives both files from the tags): 48 functions and 39
tables from kimiya 2.0.1 (tag `2.0.1`, `9cb3936`): `exp`, `pow`, `sin`, `cos` with their `_fast` and `_acc` paths,
and the accurate-path internals the binary32 tie-break reads; plus pramana 2.0.1's `log1p` (tag `2.0.1`, `4a3d02e`,
6 functions), whose references to pramana's vendored kimiya resolve to kimiya's own functions and tables from the same
tag. Renamed `_km_` → `_jnt_km_`, `_KM_` → `_JNT_KM_`, `_pmn_` → `_jnt_pmn_`; no original name is left in code.

**Binary32 by narrowing** (`src/crf32.cyr`, soorat's method, ADR 003): `_jnt_cr_expf`, `_log1pf`, `_sinf`, `_cosf`,
`_powf` narrow the correctly rounded binary64 result; only when that is an exact binary32 midpoint does the function's
accurate path decide the side (`_jnt_*_side`, the triple-double before its final rounding). `pow`'s exact cases come
from `_jnt_km_pow_exact`.

**Sample check against MPFR** (a scratch test, x86_64 ELF, 2026-12-02; the full gate is the golden `math` rows at
part 2c and P3's enumeration at part 3), **0 failures**:

| What | Cases |
|---|---|
| Binary32 and binary64 results, bit for bit against MPFR at 24 and 53 bits | `exp` 1,268, `log1p` 1,220, `sin` 1,318, `cos` 1,318 arguments, each in both tiers; `pow` 1,391 pairs in both tiers. Edges, jantu's ranges, random bit patterns |
| The accurate-path sides `sign(f(x) − CR64(f(x)))`, against MPFR at 300 bits | 400 each for `exp`, `log1p`, `sin`, `cos`, `pow` (2,000) |
| `_jnt_f32_is_mid` / `_jnt_f32_pick` on constructed midpoints | 1 + 2⁻²⁴ (both sides and the tie), 3·2⁻¹⁵⁰ (subnormal), 2¹²⁸ − 2¹⁰³ (overflow boundary), −(1 + 2⁻²⁴), −2⁻¹⁵⁰; non-midpoints 1, 1 + 2⁻²⁵, 2¹²⁸ |
| `pow`'s exact tie | (1 + 2⁻¹²)² = 1 + 2⁻¹¹ + 2⁻²⁴ rounds to even, `0x3f801000` |

The side functions were checked directly because midpoint arguments are rare (about 1 in 2²⁹ per argument): P3
enumerates them over all 2³² inputs of each one-argument function.

## 2. Generated data (M0 step 6, 2026-12-02)

`src/constants.cyr` holds every scalar const of the spec's library code: the 8 `kin::Relatedness` values as typed
globals in both tiers (`JNT_…: f32`, `JNT64_…: f64`) and `SwarmField::MAX_CELLS` as a shared integer const.
`tests/parity_const.cyr` replays them, and `scripts/oracle/gen.py` generates both; it proves every one of the spec's 9
`const` / `static` items is covered. Each module's `Default` and `new` literals are generated with that module.

**D9's literal check** (`rustsrc.double_rounding_literals`): the spec's library code has 509 float literals of 37
distinct values (`0.0` 181 times, `1.0` 170, `0.5` 41, …). For each, rustc's nearest binary32 of the decimal text (MPFR
`mpfr_set_str` at 24 bits) equals Cyrius's route, the nearest binary64 then `f32_from`. **None double-rounds**, so none
needs a bit pattern; `gen.py` re-checks on every run and refuses to write if one appears.

## 3. Baselines (M0 step 8)

### 3a. The parity harness (M0 part 2c, 2026-12-02)

`tests/parity.tcyr` runs on mastishk's copy of rasayan 2.0.1's `tests/parity_core.cyr` and `tests/ulp.cyr`, with the
binary32 `g:` token added (parsing, `_par_got_g`, the class rules in binary32 ulps). It replays the 13,447 rows of
`constants` and `math`, both tiers:

| Target | Summary |
|---|---|
| x86_64 ELF | 2 modules, 0 failing; 13,447 ok, 0 failed, 0 measured, 0 pending |
| x86_64 ELF `--bounds` | the same line |
| x86_64 PE (wine), aarch64 (qemu) | M0 part 3 (`scripts/gates.sh`) |

`mpfr_ref.py --check` re-evaluates all 6,298 class-C rows independently of `gen.py`: 0 differ.

**Class C, at 0 ulp, both tiers:** `exp` 825 rows per tier, `ln_1p` 522, `sin` 423, `cos` 423, `powf` 956: every
binary32 row through `src/crf32.cyr`'s narrowing and every binary64 row through the vendored primitives.

**The stdlib's counterparts** run as shadow lines on the f64 tier's rows, ungated:

| Candidate | x86_64 ELF |
|---|---|
| `f64_exp` builtin | 1 row at 1 ulp (824 at 0) |
| `f64_sin` builtin | 8 rows at 1 ulp |
| `f64_cos` builtin | 13 rows at 1 ulp |
| `f64_min` / `f64_max` | 45 rows each differ from Rust: a NaN second operand |
| `f64_to` for `as usize` | 25 rows differ: negatives, and 2⁶³ and past |
| `f64_clamp` | agrees on all 272 rows |

### 3b. The two-tier transform (M0 part 2c, 2026-12-02)

`scripts/gen_f64.py --self-test` transforms a sample f32-tier module (a struct with f32 fields, an f32 return through
the `# f32` marker, `f32_from` literals, `_jnt_cr_expf`, `_jnt_clamp`, a float constant beside a shared enum member) and
compares it with the expected f64 text: identical. Both the sample and its f64 twin compile without warnings, and both
give the MPFR model's bits at their own precision (impact `0x3ecccccd` / `0x3fd999999999999a`; a decayed state
`0x3e3c5ab2` / `0x3fc78b56362cef38`). Probe P11 (part 3) repeats this on the real `stress` module with its golden rows.

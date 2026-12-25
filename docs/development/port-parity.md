# jantu port parity — measured baselines and probe results

The record of what the port's checks measured, milestone by milestone: the math check, the generated data, the
harness baselines on three targets, the probes, then each module's parity. The port plan
([`jantu-port-plan.md`](jantu-port-plan.md)) says what to measure, and this file says what was found.

Each section says what held at its date. Up to §43 that is cyrius 6.7.18, with the vendored primitives, the vendored
float printer and the JSON pre-pass; 2.2.0 removed all three, and §44 says what that changed. In particular, the "exact
path" of the binary32 fast paths (§4.8 to §4.11) is ganita's binary32 function since then.

## 0. Math check: the stdlib against Rust's float semantics (M0 step 4, 2026-12-02)

**Probe:** `scripts/probes/p1_math.cyr` (`cyrius build scripts/probes/p1_math.cyr build/p1_math && ./build/p1_math`,
Cyrius 6.7.18, x86_64 Linux). It is mastishk's probe 1 (rasayan 2.0.1's before it) without its `powi` and `as u64`
sections, which jantu does not need, plus jantu's `as usize`, `%` and f32 sections. **The 108 lines the two probes
share are byte-identical** to mastishk's run on this toolchain, and mastishk's were byte-identical to rasayan's, so
their findings ([mastishk §0](../../../mastishk/docs/development/port-parity.md),
[rasayan §0](../../../rasayan/docs/development/port-parity.md)) hold for jantu exactly. **The reference side** is the
golden `math` rows (`tests/golden/math.tsv`, M0 part 2c), which `scripts/oracle/gen.py` writes from Rust 1.100's
recorded semantics, the rules below.

### 0.1 What carries over from mastishk's and rasayan's §0

- **`min` / `max`.** Rust ignores a NaN operand in either position. On (±0, ∓0) the port returns the second operand.
  Rust leaves that case unspecified: rustc returns the second where it is a constant that is no NaN, and otherwise its
  lowering varies by target (2.0.1, audit X5; ADR 002 row 19). The stdlib's `f64_min` / `f64_max` (`a < b ? a : b`)
  agree except for a NaN in the **second** slot, which they return. The same holds for Rust's `f32::min` /
  `f32::max`. (Since cyrius 6.7.21 the stdlib's two ignore a NaN in either slot, §44.)
- **`clamp`.** Rust's `x < lo → lo`, then `x > hi → hi`. NaN passes through, and −0 stays −0. `f64_clamp` is the same.
  96 of jantu's 97 clamps have literal bounds with lo ≤ hi, so Rust's panic branch is unreachable there. The
  97th, habituation's `expose`, clamps by the parameter `habituation_max`, and Rust panics when it is below 0
  or NaN; the port runs the two comparisons without the panic (ADR 002 row 18, §11).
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
stand-in (`UPSTREAM(L2)`; `lib/math.cyr`'s own since 2.2.0). (`%` on two floats is a warning since cyrius 6.7.23.)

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
24 bits and writes the bit pattern for any that would round differently. (Since cyrius 6.7.23 the last row reads
`0x3f800001`, as rustc does, and `var y: f64 = 0.1f` widens exactly: §44.)

**The toolchain facts the f32 helpers rely on** (scratch probes, 2026-12-02, kept as P0 at M0 part 3): an f32 returned
from a `: i64` function comes back as its bits with the upper 32 bits clear; an `i64` call result passed straight to an
`f32` parameter keeps its bits; an untyped word assigned to `var r: f32` keeps its bits; `load32(&x)` on an `f32`
parameter gives its bits; generics refuse `f32` as a type argument.

### 0.3 The helpers the port needs (`src/mathx.cyr`)

Both tiers, hand-written (`_jnt_*` take `: f32` and return the bits; `_jnt64_*` take and return `f64`). A scratch
check of 28 cases against Rust's rules passed on 2026-12-02; the golden `math` rows gate them from M0 part 2c.

| Helper | Must reproduce | Form |
|---|---|---|
| `_jnt_max` / `_jnt_min` (+ `64`) | Rust: a NaN operand is ignored; (±0, ∓0) unspecified, the port gives the second (ADR 002 row 19) | `b` NaN → `a`; else `a > b ? a : b` / `a < b ? a : b` |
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
jantu 2.0.2 moves both to tag 2.0.2, kimiya's tables becoming `const` string literals (§43).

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
| x86_64 PE (wine), aarch64 (qemu) | M0 part 3, below |

**M0 part 3** (`scripts/gates.sh`, 2026-12-02). The corpus is now 13,479 rows: P3's `midpoints` module adds 32. Each
target runs on its own, and all four print one summary line: **3 modules, 0 failing; 13,479 ok, 0 failed**, with 0
warning lines. Apart from the ungated builtin shadow lines, their per-function lines match ELF's.
`cr_verify.py --quick` finds every result of the vendored binary64 primitives correctly rounded and identical on ELF,
aarch64 and PE (51 s).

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
`0x3e3c5ab2` / `0x3fc78b56362cef38`). Probe P11 repeats this on the real `stress` module, its tests and its bench (§4.7).

## 4. The probes (M0 part 3, 2026-12-02)

`scripts/probes/run.sh --gate`, step 5 of `scripts/gates.sh`, builds every probe and checks each one against its
reference, target by target. `run.sh` without `--gate` adds the measurements. All runs used Cyrius 6.7.18 on an
x86_64 Linux host, with aarch64 under qemu-user and x86_64 PE under wine. Timings were taken at a load average of
about 7, so treat them as ratios, not records.

| Probe | Question (port plan §5 step 9) | Result | Gated |
|---|---|---|---|
| P0 | the f32 language facts (§0.3) | 18 run-time facts hold on ELF, aarch64 and PE. Four compile-time variants: `fn f(): f32` and `const K: f32` are refused, `f32` as a type argument is refused, and an f64 literal right of an f32 warns. One of the facts: no FMA contraction at either precision | yes |
| P1 | Rust's float semantics in the stdlib | §0; the golden `math` rows (13,430) gate the helpers on four targets | through the corpus |
| P2 | `_jnt_fmod` and the zeitgeber | 10⁶ pairs per precision, then 200,000 zeitgeber quadruples: identical to Python on three targets (§4.1) | yes |
| P3 | the binary32 narrowing's midpoints | 32 midpoint arguments, all decided correctly, from an exhaustive scan. A 10⁷ sample hashes the same on three targets (§4.2) | the list and the sample |
| P4 | slices and out-pointer payloads | 412 instinct arrays and 406 influence lists: 0 differences on three targets. `sizeof` 16 and 12 | yes |
| P5 | soorat's memory | the full `MAX_CELLS` grid (50,331,648 B) allocates, holds and frees; 2⁴⁷ B returns 0; 10⁴ cycles grow neither the bump heap nor the address space (§4.3) | yes |
| P6 | what binary32 costs the stateful updates | the stall and rate tables, now in ADR 005 | measurement |
| P7 | JSON and Debug text; 1.x documents | byte-identical text at both precisions; every 1.x f32 text reads exactly; 19 document shapes through bayan (§4.4) | yes |
| P8 | float hygiene | 10 diagnostics as recorded. An exponent literal is a compile error. No FMA in Cyrius (P0) or in the Python model | yes |
| P9 | what correct rounding costs | §4.5 | measurement |
| P10 | bare metal and AGNOS userspace | `[lib]` builds warning-free for both; the stdlib leaves are listed in §4.6 | the `[lib]` build |
| P11 | the f64 transform on a real module | stress.rs's numeric surface, its 10 numeric tests and its bench, each with a generated f64 twin: 0 differences across 12,012 steps, 308 states and 354 pairs per tier; 15/15 assertions per tier on three targets (§4.7) | yes |
| P12 (M2) | the binary32 exp's fast path | `_jnt_cr_expf` against its exact path over all 2³² binary32 patterns: 0 differences; the fast value's largest error is 165 binary64 ulps, under the guard of 1,024; a 10⁶ sample gives the same line on three targets (§4.8) | the sample |

### 4.1 P2: the exact remainder and the zeitgeber

`_jnt64_fmod` and `_jnt_fmod` were run on 10⁶ pairs each, drawn from one xorshift64* stream: raw bit patterns (NaN, ±inf,
subnormals), phase-sized values against period-sized ones, exact multiples of 24 moved by up to 3 ulps, and extreme
exponent gaps. On x86_64 ELF, aarch64 and PE they hash identically to Python's `math.fmod`:
`0xe9604e727c853b62` (binary64) and `0x3f8991b0c103cc68` (binary32).

The second half of P2 is circadian's `zeitgeber_correction`, transcribed to the f32 conventions with its fast path and
its `rem_euclid` fallback on `_jnt_fmod`. It ran on 200,000 quadruples: phases within a cycle, large un-normalized
phases, raw bit patterns, and light phases a few ulps from multiples of half a period. Its results match the Python
model of the source on all three targets, with hash `0x96dd9d9d2c55b6b5`.

The fast path is not an optimisation the port may drop. Of the 118,209 quadruples that take it, **7,020 (5.9%) get
different bits from the fallback alone**: `rem_euclid(diff + half, period) − half` rounds twice where `diff ± period`
rounds once. CLAUDE.md's rule to transcribe the zeitgeber's fast path and fallback exactly rests on this.

### 4.2 P3: the binary32 midpoints

`scripts/probes/p3_midpoints.py --scan` ran `src/crf32.cyr` over:
- all 2³² binary32 inputs of `expf`, `log1pf`, `sinf` and `cosf` (11.8 · 10⁹ arguments after symmetry);
- every positive binary32 base of `powf` at each exponent the library passes: 0.75, 0.25, −0.25, −0.3 and the
  documented 0.667 (10.7 · 10⁹ arguments).

It lists every argument whose correctly rounded binary64 result is an exact binary32 midpoint. Those are the only
arguments where narrowing needs the accurate path's tie-break. Each listed argument was checked against MPFR at 53 and
24 bits.

| Function | Arguments scanned | Midpoints | Decided correctly | Plain narrowing would misround |
|---|---|---|---|---|
| `expf` | 4,278,190,082 | 0 | — | — |
| `log1pf` | 3,204,448,258 | 11 | 11 | 9 |
| `sinf` | 2,139,095,041 (plus mirrors) | 4 | 4 | 2 |
| `cosf` | 2,139,095,041 (plus mirrors) | 8 | 8 | 4 |
| `powf` (5 exponents) | 10,695,475,205 | 9 (at −0.3 and 0.667) | 9 | 3 |

The 32 arguments are `scripts/oracle/f32_midpoints.tsv`, committed. They become the golden `midpoints` rows (class C),
which run on every target. The scan takes 3 minutes for the one-argument functions and 5 minutes for `powf`, on 8
processes, and runs by hand. The gate runs `--check`, which re-verifies the list against MPFR.

The gate also runs a strided sample: every 2063rd binary32 pattern through each of the five functions (`powf` at 0.75),
10,368,860 arguments, NaN canonicalised and hashed. The five hashes are identical on x86_64 ELF, aarch64 and PE.

`powf` at other exponents is two-argument and is not enumerated. It is covered by the golden `math` rows (156 special
pairs and 800 draws over the Kleiber and migration ranges) and by §1's side-function checks.

### 4.3 P5: soorat's memory

The probe uses the f32 tier's layout through the stdlib freelist: a density f32 and a velocity `[f32; 2]` per cell,
12 bytes a cell.
- A full grid at `MAX_CELLS` = 2048² (4,194,304 cells, 50,331,648 B) allocates, holds sampled words and frees, 21
  times.
- A 2⁴⁷-byte request returns 0. The out-of-memory path is a value (`JNT_ERR_OUT_OF_MEMORY` in the port), never an
  abort.
- 10,000 build-and-drop cycles of a 64 × 64 grid leave the bump heap where ten cycles left it. Every one of 20,000
  frees of a grid buffer (larger than 4,096 B, so its own mapping) returned 0, meaning the mapping was released. A
  freed 4,096-byte class block is reused on every one of 10,000 cycles.
- Address space before and after 10,000 cycles, from `/proc/self/statm`, gated on native ELF only: 65,679 pages both
  times. Under qemu-user and wine the file describes the emulator's process, which grows on its own.

"One past `MAX_CELLS`" is a property of `SwarmField::from_agents`'s cap, not of memory. It is a row with the module at
M6.

**Through the module (M6 part 1).** The probe now also includes `src/soorat.cyr` and builds with
`jnt_swarm_field_from_agents`:
- a full `MAX_CELLS` field with an agent in its first and last cells builds, holds them and drops, three times;
- one row past the cap is the empty field, with nothing allocated;
- 10,000 build-and-drop cycles of the bench's 64 × 64 field of 1,000 agents leave the freelist's arena and the bump
  heap where ten cycles left them;
- the process's mapped size before and after is printed, and `run.sh` gates its equality on native ELF: 65,712 pages
  both times.

`alloc_used()` counts the bump heap only, which the freelist does not use: its small blocks come from its own mapped
arena (`_fl_arena_pos`), and its large ones are mappings of their own. The arena position, and for large buffers the
mapped size, are what show growth.

### 4.4 P7: JSON, Debug, and 1.x documents

- **Writers.** `src/fmtf.cyr` is vendored from selah 1.0.1, whose model was checked against selah's 24,060 recorded
  Rust rows (0 differ). For binary32, its serde_json, Display and Debug forms of 12,425 values are byte-identical to
  the model. For binary64, its serde_json and Display forms of 15,597 values are byte-identical.
- **f32 reads.** 24,812 texts of 1.x f32 values, in serde_json's form and the other layout, each read through
  `bayan_f64_parse` then `f32_from`, give the nearest binary32 of the text. The same texts as one array through bayan's
  tree give the same.
- **Document shapes** (`forms.tsv`, 19 documents). bayan's tree must print the tree each document's reference gives,
  on all three targets.

| Document | bayan 1.11.1 | serde_json 1.0.154 |
|---|---|---|
| an `Instinct` as 1.x writes it (`"Fear"`, a bare `DriveLevel`) | read; keys in order | the same |
| `drive` 1.5, `priority` `-0.0` | read; −0.0 keeps its sign | the same (the reader clamps `drive`) |
| an integer `1` where an f32 goes; `1e-7` | an int node; a float node | reads both as f32 |
| `1e39`, `-1E-45`, an unknown field | read | `as f32` gives inf and −1.4e-45; the field is ignored |
| `JantuError` tagged, with escapes, raw UTF-8, a surrogate pair, `\u0000` | read exactly | the same |
| a bare unit enum, the literals, i64::MAX and MIN, 2³² and 2⁵³ + 1 | read exactly | the same |
| `[9223372036854775808]`, `[18446744073709551615]` (u64 `owner_id`s) | **refuses the document** | reads them |
| a duplicate field; trailing characters; a lone surrogate; `\x`; `01`; `NaN` | refuses | refuses |
| a raw control byte in a string | **reads it** | refuses |
| `[1e400]` | **reads +inf** | refuses ("number out of range") |
| `[-0]` | **reads integer 0** | reads −0.0 |

The four bold cells were open bayan issues, all closed since (§44), and other ports already had sections on them. pramana's pre-pass
(`_pmn_json_lift`) closes three of them before bayan sees the text, and its readers refuse a non-finite number. M1
takes both (`UPSTREAM(L7)`, port plan §10), so every document above reads as 1.x reads it.

One more note for M1's readers, separate from the pre-pass. serde reads a JSON integer into an f32 with Rust's
`as f32`, which rounds once. Converting through an f64 first can round twice for an integer past 2⁵³, so the readers
convert integer nodes to binary32 directly.

### 4.5 P9: what correct rounding costs

Per call on jantu's argument ranges, 2 · 10⁶ calls each, including an 11 ns loop floor:

| Function | f32 tier (`_jnt_cr_*f`) | builtin, narrowed (not correctly rounded) | f64 tier (`_jnt64_cr_*`) |
|---|---|---|---|
| exp | 65 ns | 30 ns | 59 ns |
| log1p | 106 ns | 38 ns (`f64_ln(1 + x)`) | 104 ns |
| sin | 113 ns | 55 ns | 101 ns |
| cos | 109 ns | 55 ns | 100 ns |
| pow | 159 ns | 86 ns (`exp(y·ln x)`) | 154 ns |

- **The binary32 tie-break.** It costs about 6 ns over the binary64 primitive, after `_jnt_f32_is_mid`'s fast path
  (two integer tests on the bits for every normal binary32 result). Before that path the cost was about 50 ns.
- **The helpers.** `_jnt_clamp` costs 14 ns and `_jnt_clamp01` 19 ns (3 and 8 ns over the floor). Both stay calls,
  because `#inline` refuses a body with `if` or `var` (cyrius issue 2026-11-11-inline-refuses-small-numeric-helpers).
  The single-expression helpers (`is_nan`, `is_finite`, `abs`) inline.
- **`StressState::recover`.** The f32 tier's transcription takes 147 ns, against Rust 1.2.0's recorded 20 ns. Its
  two `expf` calls are about 110 ns of that. P11's bench (§4.7) agrees. Since M2, the binary32 exp's fast path (§4.8) takes `expf` from 52 to 26 ns and
  `recover` to 92 ns.

### 4.6 P10: bare metal and AGNOS userspace

`[lib]` builds warning-free for `x86_64-bare-metal-elf`, `aarch64-bare-metal-elf` and `--agnos`: constants, the
vendored primitives, `crf32` and `mathx`, both tiers. The smoke binary `src/main.cyr` uses `alloc_init` and
`println`, so it builds for AGNOS userspace only.

A bare-metal build does not resolve the manifest's `[deps] stdlib`, so each stdlib leaf a later module needs is
undefined there until it is included by name:

| Leaf (a later module's need) | bare metal | bare metal, included by name | AGNOS userspace |
|---|---|---|---|
| `alloc` | undefined | builds | builds |
| `fl_alloc` / `fl_free` (soorat) | undefined | builds | builds |
| `str_builder` (JSON writers) | undefined | builds | builds |
| `bayan_json_v_parse_buf` (JSON readers) | undefined | builds (x86_64: 84 warnings that unicode table initializers run after the program in a kernel build) | builds |
| `src/fmtf.cyr` (float text) | undefined | builds | builds |
| `println` (logging) | undefined | builds | builds |

Included by name, every leaf compiles, but what is behind it is the host's. `lib/alloc.cyr` has Linux, Windows,
macOS, AGNOS and cyrius-x arms and no kernel one, so the heap, the freelist and output are host syscalls that a kernel
does not serve.

For a bare-metal consumer, then:
- the math core and every function that neither allocates, logs nor reads or writes JSON (all of 1.2.0's behaviour
  modules) is usable;
- `soorat`, the JSON codecs and `jnt_log_init` need a heap and I/O the kernel would have to supply.

ADR 002 row 15 records this. AGNOS userspace builds everything.

### 4.7 P11: the transform on a real module

`scripts/probes/p11_stress.cyr` is stress.rs's numeric surface hand-written to the f32 conventions:
`StressState::new`, `apply_stressor`, `recover`, the two predicates, `behavioral_impact`, `stress_drive_modifier` and
`immune_function`. `gen_f64.py --file` writes its f64 twin. The driver checks both against `p11_stress.py`'s model of
the source, at each tier's precision: 64 sessions (12,012 steps, dt from 1/60 to 600, with NaN, ±inf and negative
inputs), 308 states and 354 pairs. **0 differences in either tier on ELF, aarch64 and PE.**

The module's 10 numeric `#[test]`s (`p11_tests.cyr`) and its criterion group (`p11_bench.cyr`) are written the same
way and transformed the same way, and both build warning-free. In both tiers, 15 of 15 assertions pass on all three
targets.

| Bench | f32 tier | f64 tier | Rust 1.2.0 |
|---|---|---|---|
| `stress/apply_stressor` | 28 ns | 28 ns | 3 ns |
| `stress/recover` | 148 ns | 136 ns | 20 ns |

The Rust figures are 1.2.0's recorded benches (`rust-old/bench-history.csv`). `apply_stressor` is three clamps and six
flops. Its clamps stay calls, because `#inline` refuses their bodies (§4.5), and Rust inlines the whole function into
its loop. `recover` is dominated by its two correctly rounded `expf` calls. Both gaps are M2's benchmark work: the
record (`docs/benchmarks-rust-v-cyrius.md`) takes them with the module.

The transform rewrites `f32` and `jnt_` in comments and strings too. A test comment that named `f32::EPSILON` became
a false `f64::EPSILON` in the twin, which is now a CLAUDE.md rule. The two serde round-trip tests port with the
module's JSON codecs at M2.

### 4.8 P12: the binary32 exp's fast path (M2, 2026-12-02)

`_jnt_cr_expf` was kimiya's correctly rounded binary64 exp, narrowed, with the rare midpoint settled by the accurate
path: 52 ns a call, most of `StressState::recover`'s cost (§8). A binary32 result needs far less: a binary64 value
within 2⁻⁴⁵ of e^x rounds correctly to binary32 unless it lies that close to a binary32 midpoint (CORE-MATH's method
for binary32 functions). Since M2 `_jnt_cr_expf` takes that path first, for x in (−87, 88), where e^x is a normal
binary32:
- **The value** (`_jnt_expf_fast`): kimiya's reduction, on its own constants and table, in plain binary64. That is
  k = round(x·512/ln 2), r = x − k·RN(ln 2/512), 2^(j/512) as kimiya's A_j + B_j, e^r − 1 by its degree-3 Taylor
  polynomial, and the power of two added to the exponent bits. Its error is under 2⁻⁴⁵ of e^x by the bound in its
  comment: the reduction 2⁻⁴⁶·⁴, the truncation 2⁻⁴⁶·⁷, a few roundings of 2⁻⁵³. That is 256 binary64 ulps.
- **The rounding test** reads the result's low 29 bits: a binary32 midpoint is exactly the pattern `0x10000000`. A
  result more than `_JNT_EXPF_GUARD` = 1,024 ulps from it narrows to the correctly rounded binary32. Anything nearer,
  and every x outside (−87, 88) or NaN, takes the exact path (`_jnt_cr_expf_exact`, the M0 function).

**The proof is exhaustive.** `scripts/probes/p12_expf.py --scan` runs `scripts/probes/p12_expf.cyr` over all 2³²
binary32 patterns, in 64 chunks on 12 processes (58 s), and compares the two functions bit for bit:

| What | Result |
|---|---|
| patterns compared | 4,294,967,296, **0 differ** |
| answered by the fast path | 2,237,528,074 |
| fell back to the exact path | 2,038 (9.1 · 10⁻⁷ of the fast path's domain) |
| the fast value's largest distance from the correctly rounded binary64 e^x | 165 ulps (the bound: 256; the guard: 1,024) |

It also checks that `RN(ln 2/512)`, typed as a bit pattern, is kimiya's L1 + L2 rounded once. `run.sh --gate` runs a
strided sample (every 4,099th pattern, 1,047,809 of them) on x86_64 ELF, aarch64 and PE: 0 differences, and the same
line on all three. Every golden row is unchanged: `f32::exp`'s 825 rows, the 32 midpoint rows and stress's `recover`
and sessions.

**Cost** (pinned, three rounds, at a load average of 8): `expf` 26 ns against the exact path's 52 ns, and `recover`
92 ns against 148 ns. The rest is Cyrius's float code, about 1.4 ns an operation, each a memory round trip; the fast
path is 13 of them, plus the call.

### 4.9 P13: the binary32 log1p's fast path (M4, 2026-12-03)

`_jnt_cr_log1pf` was pramana's correctly rounded binary64 log1p, narrowed, with the rare midpoint settled by the
accurate path: 98–99 ns a call, about two thirds of landscape's `perceived_risk` (§23), and mating's competition terms
take it too. It now takes the same route as the exp (§4.8): a binary64 value within 2⁻⁴⁸ of ln(1 + x), and the same
rounding test. For a binary32 x of size at least 2⁻¹²⁵, finite and above −1, ln(1 + x) is a normal binary32, which the
test needs:
- **The value** (`_jnt_log1pf_fast`). Below |x| = 2⁻⁸, the series to x⁶/6 by Horner's rule (truncation under
  |x|⁶/7 < 2⁻⁵⁰·⁸ of the result). From 2⁻⁸ on, kimiya's ln reduction on its table, in plain binary64: s = 1 + x is
  exact below 2²⁴ (s has at most 32 significant bits there), s = 2^e·m with m in [0.7495, 1.499), and
  ln s = e·ln 2 − ln c_j + ln(1 + r), where c_j is the table's 1/m (short enough that r = m·c_j − 1 is exact), |r| <
  2⁻⁹, −ln c_j the table's high and middle words, e·ln2h exact, and ln(1 + r) to r⁵/5 (truncation under 2⁻⁵⁶·⁶,
  under 2⁻⁴⁸·⁶ of a result above 2⁻⁸·⁰¹). With the roundings, under 2⁻⁴⁸ of the result: 32 binary64 ulps.
- **The rounding test** is the exp's: a result more than `_JNT_LOG1PF_GUARD` = 1,024 ulps from the binary32 midpoint
  pattern (the low 29 bits `0x10000000`) narrows to the correctly rounded binary32. Anything nearer, and ±0 and the
  subnormals, −1 and below, ±inf and NaN, take the exact path (`_jnt_cr_log1pf_exact`, the M0 function).

**The proof is exhaustive.** `scripts/probes/p13_log1pf.py --scan` runs `scripts/probes/p13_log1pf.cyr` over all 2³²
binary32 patterns, in 64 chunks on 12 processes (minutes), and compares the two functions bit for bit:

| What | Result |
|---|---|
| patterns compared | 4,294,967,296, **0 differ** |
| answered by the fast path | 3,170,888,053 |
| fell back to the exact path | 5,771 (1.8 · 10⁻⁶ of the fast path's domain) |
| the fast value's largest distance from the correctly rounded binary64 ln(1 + x) | 5 ulps (the bound: 32; the guard: 1,024) |

`run.sh --gate` runs a strided sample (every 4,099th pattern, 1,047,809 of them) on x86_64 ELF, aarch64 and PE: 0
differences, and the same line on all three. Every golden row is unchanged: `f32::ln_1p`'s 522 rows, its 11 midpoint
rows (each a fallback) and landscape's `perceived_risk`.

**Cost** (pinned, three rounds; `expf` at its recorded 26 ns in the same rounds): `log1pf` 35–37 ns at 25 (the
table reduction) and 23–24 ns at 0.003 (the series), against the exact path's 98–99 ns; landscape's
`perceived_risk` 67–68 ns against 139–147 ns.

### 4.10 P14: the binary32 pow's fast path (M4, 2026-12-03)

`_jnt_cr_powf` was kimiya's correctly rounded binary64 pow, narrowed, with the rare midpoint settled by the accurate
path: 145 ns a call, all of lifecycle's three Kleiber laws (§28), and migration's cost takes it at M5. kimiya's pow
works to about 2⁻⁶³ (a double-double ln to degree 8, Dekker's product, a double-double exp) because a binary64 result
needs it. A binary32 result needs about 2⁻⁴⁵. `_jnt_cr_powf` now takes the method of §4.8 and §4.9 for a binary32
x > 0 and y ≠ 0, both finite, whose x^y lies in [2⁻¹²⁵, 2¹²⁷), a binary32 normal with room on both sides:
- **ln x as a double-double** (`_jnt_powf_fast`). kimiya's reduction on its table: x = 2^e·m with m in [0.7495,
  1.499), ln x = e·ln 2 − ln c_j + ln(1 + r). x's 24-bit m and c_j's at most 10 significant bits make r = m·c_j − 1
  exact, with |r| < 2⁻⁹·⁴. e·ln2h is exact (|e| ≤ 150). s0 = e·ln2h + lh and s1 = s0 + r are Fast2Sums: |e·ln2h| >
  |lh| unless e = 0, and every −ln c_j off interval 256 is at least 2⁻⁹ > |r|. ln(1 + r) − r = r²·(−1/2 + r/3 − r²/4 +
  r³/5 − r⁴/6 + r⁵/7) by Horner's rule (truncation under 2⁻⁷⁸·⁴, roundings under 2⁻⁷¹·²). The low word adds e·ln2m,
  the table's middle word (−ln c_j to 2⁻¹⁰⁸ with the high word) and the two sums' errors, and a last Fast2Sum
  normalises the pair. The table's interval 256 is m in [1 − 2⁻¹¹, 1 + 2⁻¹⁰) with c = 1, so for e = 0 there ln x is
  ln(1 + r) alone and its error is under 2⁻⁶² of it. Everywhere else |ln x| ≥ 2⁻¹¹ (checked over the table) and the
  absolute error under 2⁻⁷⁰·³ is under 2⁻⁵⁹·³ of it.
- **t = y·ln x without a product's rounding.** h1 is h with its low 24 bits cleared (29 significant bits), so y·h1 is
  exact for y's 24 bits, and so is y·(h − h1). Only y·l and the low sum round, under 2⁻⁸⁰ of t. With ln x's error,
  th + tl is within 2⁻⁵⁹·²·|t| of y·ln x: 2⁻⁵²·⁶ at |t| ≤ 100, past which the fast path declines.
- **e^t** by kimiya's exp reduction. k = round(th·512/ln 2) with |k| < 2¹⁷, so k·L1 is exact (L1 has 33 bits) and
  th − k·L1 is exact by Sterbenz. Then r = (th − k·L1) − (k·L2 − tl) to 2⁻⁶³·⁴ with |r| < 2⁻¹⁰·⁵, e^r − 1 by its
  degree-4 Taylor polynomial (truncation under 2⁻⁵⁹·⁵), 2^(j/512) as A_j + B_j rounded once, and the power of two
  added to the exponent bits: under 2⁻⁵¹·⁹⁷.
- **In all**, under 2⁻⁵¹·² of x^y, stated as 2⁻⁵⁰ (8 binary64 ulps). A binary64 transcription in Python of the same
  operations, run against MPFR during development, gave at most 1 ulp on 175,006 pairs (subnormal x, x near 1 with y
  up to 2¹⁷, jantu's exponents). Its rounding test agreed with MPFR's binary32 pow on all 243,620 pairs it answered.
- **The rounding test** is the exp's: a result more than `_JNT_POWF_GUARD` = 1,024 ulps from the binary32 midpoint
  pattern narrows to the correctly rounded binary32. Anything nearer takes the exact path (`_jnt_cr_powf_exact`, the
  M0 function), and so does every other (x, y): x ≤ 0, ±inf or NaN; y ±0, ±inf or NaN; |t| > 100; and a result
  outside [2⁻¹²⁵, 2¹²⁷). Exact results that are binary32 midpoints (x² of a 12-bit x, say) lie within the guard of
  the midpoint pattern and go to the exact path, where kimiya's exactness test settles them.

**The proof.** Two arguments cannot be scanned exhaustively, so P14 (`scripts/probes/p14_powf.py`) scans every
binary32 x at each exponent jantu calls `powf` with, and at 0.5 and 2 (exact results and midpoints), and samples
pairs. It compares `_jnt_cr_powf` with `_jnt_cr_powf_exact` bit for bit, and the fast value with kimiya's correctly
rounded binary64 x^y. The full run took 20 minutes on 12 processes:

| Run | Compared | Differ | Fast path | Fell back | Largest error |
|---|---|---|---|---|---|
| `--scan`, y = 0.75 (Kleiber's metabolic rate), every x | 4,294,967,296 | **0** | 2,139,086,816 | 8,223 | 1 ulp |
| y = 0.25 (lifespan) | 4,294,967,296 | **0** | 2,139,085,736 | 9,303 | 1 ulp |
| y = −0.25 (heart rate) | 4,294,967,296 | **0** | 2,139,086,366 | 8,673 | 1 ulp |
| y = −0.3 (migration's cost) | 4,294,967,296 | **0** | 2,139,086,878 | 8,161 | 1 ulp |
| y = 0.5 | 4,294,967,296 | **0** | 2,139,086,122 | 8,917 | 1 ulp |
| y = 2 | 4,294,967,296 | **0** | 1,056,853,224 | 111,384 | 1 ulp |
| `--pairs`: 2³⁰ seeded (x, y), a quarter each: any x and y; any x, y in [2⁻³⁰, 2⁸); x in [½, 2), y in [2⁻³⁰, 2¹⁷); x in [½, 2), y in [2⁷, 2²⁴) | 1,073,741,824 | **0** | 597,005,849 | 1,772 | 1 ulp |

The guard is 1,024 ulps and the bound 8; the largest error measured anywhere is 1. y = 2 falls back 25 times as often
as the rest: a binary32 x's square is exact in binary64 and its low bits are structured, and the true midpoints among
them must take the exact path. `run.sh --gate` runs a sample of both modes on x86_64 ELF, aarch64 and PE (every 4,099th
x at y = 0.75, and 10⁶ pairs): 0 differences, and the same lines on all three. Every golden row is unchanged:
`f32::powf`'s 956 rows, its 9 midpoint rows (each a fallback) and lifecycle's 2,924 class-C rows.

**Cost** (pinned, three rounds, `expf` at its recorded 25 ns and memory's `reinforce` at 20–21 ns in the same
rounds): `powf` at (70, 0.75) 88–89 ns against the exact path's 145 ns; lifecycle's three laws 96–97 ns against
157–165 ns.

### 4.11 P15: the binary32 sin's and cos's fast path (M5, 2026-12-03)

`_jnt_cr_sinf` and `_jnt_cr_cosf` were kimiya's correctly rounded binary64 sin and cos, narrowed, with the rare
midpoint settled by the accurate path: 94–96 ns a call, nearly all of circadian's `activity_level` (§31), and
migration's urge takes `sin` at M5. kimiya's binary64 path works to about 2⁻⁶⁸ (a double-double reduction and
evaluation, then its own rounding test). Both now take the method of §4.8 to §4.10 for 0 < |x| < 2²⁰, a result at
least 2⁻¹²⁵ in size:
- **The value** (`_jnt_sincosf_fast`, shared by both, the quadrant choosing).
  - **Reduction:** kimiya's Cody–Waite reduction by π/2 in plain binary64. k = round(|x|·2/π) with |k| < 2²⁰, so k·P1
    and k·P2 are exact (33 bits each) and |x| − k·P1 is exact. r rounds twice, to under 2⁻⁵² of it, and leaves out
    k·(P4 + P5), under 2⁻¹⁰³.
  - **The closest approach:** a search in exact arithmetic over every multiple of π/2 below 2²⁰ finds no binary32
    within 2⁻²⁷·⁸ of one. The closest is 252.89820861816406, 4.19·10⁻⁹ from 161·π/2. So r is within 2⁻⁵¹·⁹ of
    |x| − k·π/2.
  - **Table:** r = i/256 + θ with |θ| ≤ 2⁻⁹, and kimiya's table gives sin(i/256) and cos(i/256) (A + B, each rounded
    once to binary64).
  - **Polynomials:** cos θ − 1 = θ²(θ²/24 − ½) and sin θ − θ = θ³(−⅙ + θ²/120), each truncating under 2⁻⁶³.
  - **Combination:** U + (V·θ + (U·(cos θ − 1) + V·(sin θ − θ))). Cancellation costs at most a factor 2: |V·θ| ≤
    |U|/2 off row 0, where U is 0 or ±1. In all, under 2⁻⁵⁰·⁴, stated as 2⁻⁴⁹ (16 binary64 ulps).
- **The rounding test** is the exp's: a result more than `_JNT_SINCOSF_GUARD` = 1,024 ulps from the binary32
  midpoint pattern narrows to the correctly rounded binary32 (sin's sign restored). Anything nearer takes the exact
  path (`_jnt_cr_sinf_exact`, `_jnt_cr_cosf_exact`, the M0 functions), and so do ±0, |x| ≥ 2²⁰, ±inf, NaN and
  results below 2⁻¹²⁵.
- **Development check:** a binary64 transcription in Python of the same operations agreed with MPFR's binary32 sin and
  cos on all 706,195 cases it answered. Its largest error was 2 and 3 ulps, over 450,000 arguments that include those
  nearest every 37th multiple of π/2.

**The proof is exhaustive.** `scripts/probes/p15_sincosf.py --scan` runs `scripts/probes/p15_sincosf.cyr` over all 2³²
binary32 patterns for each function, in 64 chunks on 12 processes (18 minutes for both). It compares the fast
functions with the exact paths bit for bit, and the fast value with kimiya's correctly rounded binary64 f(|x|):

| What | sinf | cosf |
|---|---|---|
| patterns compared | 4,294,967,296, **0 differ** | 4,294,967,296, **0 differ** |
| answered by the fast path | 2,432,694,240 | 2,466,248,704 |
| fell back to the exact path | 2,080 (8.6 · 10⁻⁷) | 2,046 (8.3 · 10⁻⁷) |
| the fast value's largest distance from the correctly rounded binary64 f(\|x\|) | 3 ulps | 3 ulps |

The bound is 16 ulps and the guard 1,024. `run.sh --gate` runs a strided sample of each (every 4,099th pattern) on
x86_64 ELF, aarch64 and PE: 0 differences, and the same lines on all three. Every golden row is unchanged: `f32::sin`'s
and `f32::cos`'s 423 rows each, their 12 midpoint rows (each a fallback) and circadian's 3,104 class-C rows.

**Cost** (pinned, three rounds, `expf` at its recorded 25 ns and memory's `reinforce` at 21 ns in the same rounds):
`sinf` 45–46 ns and `cosf` 44–46 ns at 0.75 and at 100, against the exact paths' 94–96 ns; circadian's
`activity_level` 70–71 ns against 123–128 ns.

## 5. Logging: `JANTU_LOG` against Rust's filter (M1 part 2, 2026-12-02)

1.2.0's `try_init` installs `EnvFilter::try_from_env("JANTU_LOG").unwrap_or_else(|_| EnvFilter::new("warn"))` as the
process's subscriber. jantu emits no events of its own, so the filter decides only the level of the host's events,
under targets no `jantu` directive matches. The port sets sakshi's one level (ADR 002 row 13).

**The rows.** `tests/golden/logging.tsv` pins the port's level for 140 forms: the variable unset, and 139 values. The
values are rasayan 2.0.1's form list, in its order, with the crate's name, its prefixes and its modules carried over
to jantu's. They cover level names in every case, digits, blanks, empty items, `jantu` items, other targets, module,
span and field directives, malformed text and bytes that are not UTF-8. The port reads 59 and refuses 80.

**The cross-check** (`scripts/oracle/logging_xcheck.py`, in the gates). No Rust runs, so it reads rasayan's frozen
rows. rasayan's generator compiled the same statement against tracing-subscriber 0.3 and recorded, for each form, the
level Rust's filter gave every rasayan target. A form's effect on a target depends only on the target's text. A host
target matches a form's level words alone, so Rust's level for the host's events under a form is rasayan's measurement
of that form with its crate items dropped. Results:

| What | Forms |
|---|---|
| The variable unset: Rust's `EnvFilter::new("warn")` (rasayan's `init_with_level(None, "warn")`) against the port's WARN | identical |
| Read by the port: its level for the host's events against Rust's | 59 of 59 identical, each against a measured form |
| Refused, where rasayan's measurement is INFO: Rust fell back to its default (jantu's: `warn`, the port's level) or read INFO for every target | 27 |
| Refused, where Rust reads per-target directives the port doesn't carry: a misspelled level (`deb`, `6`, ` debug`), another target (`other=debug`, `jant=debug`), a module (`jantu::stress=debug`) or a span | 53 |

The 53 are the accepted divergence of ADR 002 row 13. In Rust, most of them leave the host's events OFF. A misspelled
level, for example, is read as a target that matches nothing. The port warns once and applies `warn`.

**The `jantu=<level>` reading.** rasayan's and mastishk's grammar lets a crate item's level win, because their events
carry their crate's target. jantu has no events. Rust's filter applies a `jantu` item to jantu's own targets only, and
leaves the host's events at the level words' level, or OFF when there is none. The port reads it that way:
- `jantu=debug` leaves the host OFF;
- `info,jantu=debug` gives INFO.

The cross-check above confirms all 59.

**Once only.** Rust keeps the first global subscriber. The port keeps a flag: a second `jnt_log_init` changes nothing,
and `jnt_log_try_init` returns `Err(JNT_ERR_ALREADY_INITIALIZED)`. `tests/logging.tcyr` (75 assertions) holds
logging.rs's test and doc test, every read and refused form by name, the level sakshi gets, and the refusal's one
warning through sakshi's emit hook. The fuzz harness runs 50,000 values through the reader.

## 6. JSON: serde_json's text, and serde's derive on read (M1 part 3, 2026-12-02)

`src/json.cyr` holds the helpers every codec is built from, for both tiers, and `JantuError`'s codec (ADR 004, as
built). `tests/golden/json.tsv` pins each helper against gen.py's model of serde_json 1.0.154; JantuError's codec rows
are in `error.tsv`. All rows are class A, and all are ok on the four targets.

| Rows | Count | What |
|---|---|---|
| `json::f32::to_json` | 10,212 | serde_json's text of binary32 values: the spec's 509 literals, specials and NaN payloads, the layout's edges (positional for decimal exponents −6 … 12), every binade's first value with its neighbours, the binary32 nearest every power of ten with its neighbours, integers about 2²⁴, seeded draws; both signs |
| `json::f64::to_json` | 15,046 | The same choice in binary64, every binade included, and binary32 values widened |
| `json::f32::from_json` | 9,071 | The texts 1.x writes for those values in both layouts; 157 binary32 midpoints, each as its shortest binary64 digits, exactly, just above, just below and past 800 digits, both signs; integers beside a midpoint and past 2⁶³ and 2⁶⁴; the range edges; malformed numbers |
| `json::f64::from_json` | 7,453 | The same, in binary64 |
| `json::u32` / `u64::from_json`, `u64::to_json`, `bool` | 98, 98, 9, 14 | The integer and bool forms serde_json takes and refuses |
| `json::String::to_json` / `from_json` | 75, 101 | serde_json's escapes, U+2028, DEL, every C0 control, ill-formed UTF-8 (written as `from_utf8_lossy`); escapes, surrogate pairs, NUL, and refused strings |
| `error::JantuError::to_json` / `from_json` | 180, 210 | Each variant over the text rows' payloads; read back, and refused shapes |

**The reference for a float read** is the value nearest the number's decimal text, at the tier's precision (MPFR's
correctly rounded conversion). bayan's tree holds the nearest binary64. In the f32 tier, narrowing that is the nearest
binary32 except when the binary64 is exactly a binary32 midpoint: then the text decides, compared exactly with the
midpoint (pravash's stand-in, `UPSTREAM(L10)`). 1.x's serde_json without `float_roundtrip` parses to binary64 and
narrows, which misreads such a text; no text a 1.x writer produces is one (P7's 24,812). An integer converts once, as
`as f32` does: an exact integer rounding, not through binary64, which would round twice past 2⁵³.

**Against serde_json itself** (`scripts/oracle/json_xcheck.py`, in the gates and CI). No Rust runs, so the models are
checked against what three sibling ports recorded from serde_json 1.0.154 and serde 1.0.229 when they still ran Rust:

| Recorded by | Rows | Differences |
|---|---|---|
| selah 1.0.1 (tag): `f32::to_json`, `f64::to_json` | 5,418 + 6,612 | 0 |
| rasayan 2.0.1: `to_string` of f64, String, u32, usize, `[f64; 5]`; `from_slice` of the same; `MembranePermeability` (an all-f64 struct) through jantu's struct model; Rust's Display of 9,262 f64s | 19,922 | 0, and 5 mapped |
| pravash: its unit enums read (`"Name"`, `{"Name":null}`, refused shapes) through jantu's unit-variant model | 20 | 0 |

The 5 mapped rows are bayan's gaps in a member serde's derive skips unread, where serde_json reads the document and
bayan refuses it: a lone surrogate escape (1), a repeated key (1), nesting past 128 containers (3). Each is a filed
bayan issue (§4.4); none appears in a document serde_json writes. (Since 2.2.0 the repeated key is read, and four are
left.)

**What the port does with 1.x's shapes** (§4.4's table, as read):

| Document | serde_json 1.0.154 | The port |
|---|---|---|
| `[9223372036854775808]`, `[18446744073709551615]` (u64) | reads them | reads them: the pre-pass gives bayan the word (`UPSTREAM(L7)`) |
| a raw control byte in a string | refuses | refuses (the pre-pass) |
| `[1e400]`, `1.7976931348623159e308` | refuses ("number out of range") | refuses |
| `[-0]` | −0.0 (a float; a u64 refuses) | the same |
| `1e39` read as an f32 | +∞ (`as f32`) | +∞ |
| `0.`, 999,700 zeros, `1e1000000` (exactly 1e299) | reads it | reads it (`UPSTREAM(L9)`: the stdlib's parse cuts an exponent past six digits) |
| bytes that are not UTF-8 in an unread string | reads it (`from_slice`) | reads it; a read string or any struct key refuses |
| a repeated key, a lone surrogate escape, nesting past 128, in an unread member | reads it | refuses (bayan; mapped above); since 2.2.0 it reads the repeated key |

**Memory** (D8). A read holds memory only during its call. bayan's tree goes into a 4 KiB arena inside the document's
own storage, on the caller's stack, which holds a `JantuError` or a struct of a few dozen fields. A larger tree goes
into a freelist block of 24 times the rewritten text, doubling to 128 times, released at close; the rewritten text is a
freelist block too. `tests/json.tcyr` reads a 2,000-number document and a `JantuError` 5,000 times each: the big tree
takes a freelist block, the small one stays inline, and the global heap does not move. The document-size guard
(`UPSTREAM(L11)`) refuses, with `JNT_ERR_OUT_OF_MEMORY`, a document whose arrays could outgrow `VEC_CAP_MAX`, where
`vec_push_a` would end the process.

**Writers** append to the caller's buffer (`jnt_sb_on`), never grow it, and return the whole length: a float goes
through a 32-byte scratch builder on the stack, so fmtf's printer never meets a builder that could grow.
`tests/json.tcyr` (139 assertions) checks each writer on a buffer too small, the pre-pass's rewrites, the struct and
variant readers on §4.4's document shapes, a midpoint found by its place among numbers in a document full of strings
with digits and escaped quotes, and the million-digit mantissa. The fuzz harness reads 50,000 inputs as documents:
every number read writes back to text that reads to the same bits, and every `JantuError` read round-trips.

## 7. Debug: Rust's `{:?}` and `{:#?}` (M1 part 4, 2026-12-02)

`src/debug.cyr` holds the primitives every `jnt_<type>_debug` writer is built from, for both tiers (ADR 004 point 5,
as built): the float forms, and core::fmt's struct, tuple and list builders, with the PadAdapter's indentation
written by each value from its depth. Every helper appends to the caller's buffer and returns the whole length.
`JantuError` keeps its own writer in `src/error.cyr`: its text is the same, and no jantu type holds one as a field.

| Rows (`tests/golden/debug.tsv`, class A) | Count | What |
|---|---|---|
| `f32::debug` | 10,212 | `{:?}` of the binary32 values the JSON rows write: positional with `.0` from 1e-4 to below 1e16 (the bounds as binary32 values), else `d.ddde<k>`; NaN payloads, ±0, ±inf |
| `f64::debug` | 15,046 | The same in binary64, through `_jnt_fmt_f64_debug`: the vendored printer has an f32 Debug form only, so jantu adds the f64 one beside it (`UPSTREAM(L12)`) |
| `Debug<Instinct>`, `Debug<Instinct (f64)>` | 24, 8 | 1.2.0's Instinct: a unit variant, the `DriveLevel` newtype and an f32, in both forms; the newtype nests at depth 1 |
| `Debug<DriveLevel>`, `Debug<[f32; 3]>`, `Debug<Vec<f32>>`, `Debug<Vec<f64>>` | 12, 8, 5, 4 | A newtype, a fixed array, Vecs of 0 to 12 entries |
| `Debug<Vec<[f32; 3]>>`, `Debug<Vec<Instinct>>` | 4, 4 | Lists nested two and three levels deep |
| `Debug<Scalars>` | 15 | A u32, a u64 (past 2⁶³ too), a bool and a String (escapes, grapheme extenders, bytes that are not UTF-8): soorat's field kinds |

The harness builds each shape from the helpers, as a type's writer will, and compares both forms.

**Against rustc** (`scripts/oracle/debug_xcheck.py`, in the gates and CI):

| Recorded by | Rows | Differences |
|---|---|---|
| pravash 2.0.0 (frozen): rustc's `{:?}` of f32s and f64s | 2,565 + 6,871 | 0 |
| pravash: its types' derived Debug, `{:?}` and `{:#?}`: all-f64 and all-integer structs, and FluidParticle (a nested tuple struct, an integer, an array) | 40 + 9 | 0 |
| selah 1.0.1 (tag): Rust's Display of f32s and f64s, the same shortest digits and tie rule as Debug | 5,418 + 6,612 | 0 |

**Tests and fuzz.** `tests/debug.tcyr` (34 assertions) holds what rows can't: the f64 form at the bit patterns either
side of its two bounds, empty structs, tuples and lists in both forms, three levels of nesting, and every helper on a
buffer too small. The fuzz harness writes each input's first bytes as an f32 and an f64 into a buffer of random room.

## 8. stress (M2 part 1, 2026-12-02)

`src/stress.cyr` is the first f32-tier module: probe P11's transcription of stress.rs's numeric surface, plus
`StressorType` and the serde codecs and Debug of both types. The precision-free part (the enum, its codec and Debug,
the field names) is `src/stress_shared.cyr`, which both tiers share (ADR 005, as built). `gen_f64.py` writes
`src/f64/stress.cyr` and `tests/f64/stress.tcyr` from them. The f64 suite passes, and the f64 tier compiles in every
gate run.

| Rows (`tests/golden/stress.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `StressState::new`, `default` | A | 1, 1 |
| `apply_stressor`: 40 states × 34 intensities (NaN, ±inf, ±0, the smallest subnormal, 1e-7, 1e-6, 0.5, 0.6, 0.7, 1, 2, seeded draws), then a draw each for the rest | B | 1,455 |
| `recover`: 30 states × 13 time steps (±0, 1/60 to 600, −1, 1e30, inf, NaN) × 12 safeties, then a draw each | C (0 ulp) | 2,835 |
| `is_distressed`, `is_chronically_stressed` (0.7 and 0.6 and their binary32 successors), `behavioral_impact` | A, A, B | 135 each |
| `stress_drive_modifier`, `immune_function` | B | 148, 158 |
| sessions: 60 seeded runs of 200 steps (a quarter stressors) at dt 1/60 to 600, and 4 through non-finite inputs, in frames of 20 steps from the state the last frame reached | T | 604 |
| StressState's codec and Debug; StressorType's codec and Debug | A | 26, 38, 26; 6, 23, 6 |

The states cover the 1e-6 floors exactly (the binary32 nearest 1e-6, and the one below it, at dt 0, where exp is 1),
NaN in each field, and seeded states in [−0.5, 1.5]. Every row passes at 0 ulp on the four targets.

**What the module adds to M1's helpers.** jantu has 24 unit enums and many all-f32 structs, so their codecs and Debug
are a line each on new helpers:
- `src/json.cyr`: `_jnt_jw_fields`, `_jnt_jr_fields` and `_jnt_fields_from_json`, a struct of n float fields named by
  a NUL-separated list, with `_jnt64_` twins; and `_jnt_jw_variant` / `_jnt_variant_from_json` for a unit enum. The
  readers read every field before storing any, so a refused document leaves the caller's struct as it was.
- `src/debug.cyr`: `_jnt_dbg_fields` and `_jnt_dbg_variant`.

**Tests.** `tests/stress.tcyr` (50 assertions) holds stress.rs's twelve tests and four doc tests as written, and the
Cyrius surface: default, the documents, a short buffer, values that are no variant, and a refused document. Both
serde round trips read back exactly, not just within EPSILON. The fuzz harness reads every input as a StressState and
a StressorType: 1,220 values of 50,000 inputs, each round-tripped bit for bit, unless an infinite field writes as
`null`, which no f32 field reads.

**mpfr_ref --check** re-evaluates every primitive row against MPFR. It now counts a module's class C and T rows (a
method calling those primitives), which `gen.py --check` re-derives (mastishk's rule): 3,439 of them.

## 9. instinct (M2 part 2, 2026-12-02)

`src/instinct.cyr`, the f32 tier, with `src/instinct_shared.cyr` (InstinctType, its codec and Debug, the field names)
and the generated `src/instinct_data.cyr`, which holds `PriorityWeights::default()`'s nine weights and `Instinct::new`'s
two literals in both tiers. Every module's `Default` and `new` literals now come from the spec's text this way. stress's
`new` moved to its own `src/stress_data.cyr` here, as CLAUDE.md asks. `gen_f64.py` renames the generated names to
their f64 twins, and its suite `tests/f64/instinct.tcyr` passes.

| Rows (`tests/golden/instinct.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `DriveLevel::new`, `is_critical`, `is_sated` over NaN (with a payload), ±inf, ±0, the smallest subnormal, 0.2, 0.8 and 1 with their binary32 neighbours, and draws | A | 51 each |
| `increase`, `decrease` (every clamped value against 13 amounts, NaN and ±inf among them) | B | 182 each |
| `eq`, `cmp` (Rust's `partial_cmp`: −1, 0, 1, or 2 for `None`) | A | 147 each |
| `PriorityWeights::default`, `for_type` (default, drawn and edge weights, every type) | A | 1, 27 |
| `Instinct::new`, `update_priority`, `update_priority_with` | A, B, B | 9, 81, 162 |
| `dominant_instinct`: empty, ties, ±0, infinities, a NaN at each of six positions, all-NaN, drawn and quantized priorities | A | 31 |
| the codecs and Debug of DriveLevel, InstinctType, PriorityWeights and Instinct | A | 27 + 18 + 27; 9 + 24 + 9; 7 + 9 + 7; 24 + 12 + 24 |

`for_type`'s map from InstinctType to a field is read from the spec's `match` arms, not assumed. Every row passes at 0
ulp on the four targets.

**What 1.2.0 does that the port keeps, and the one change.**
- **The clamped drive.** `DriveLevel` clamps in its constructor, its two updates and its JSON reader, NaN to 0:
  `"5.0"` reads as 1.0, `1e39` as 1.0, and a drive nested in an Instinct document too.
- **Its comparison.** Its derived `PartialOrd` is `jnt_drive_level_cmp`, which returns 2 (`JNT_CMP_UNORDERED`) for
  Rust's `None`, through `_jnt_partial_cmp` in `src/mathx.cyr` (ADR 002 row 16, as built).
- **The one change, D11.** `dominant_instinct` returns an index, or −1 for none (ADR 002 row 5). It keeps `max_by`'s
  last of equal maxima, but a NaN priority now ranks below every number (row 10). In 1.2.0 a NaN at the end of the
  slice won and one at the start lost.

**Tests.** `tests/instinct.tcyr` has 78 assertions: instinct.rs's twelve tests and eight doc tests, the NaN rule at both
ends, an empty slice, an unordered comparison, and a type that is no variant (−1 from the writers, NaN from
`for_type`). The fuzz harness reads every input as each of the four types: a drive read from anywhere is in [0, 1],
and every value read round-trips.

## 10. survival (M2 part 3, 2026-12-02)

`src/survival.cyr`, the f32 tier, with `src/survival_shared.cyr` (SurvivalState and ThreatResponse, their codecs and
Debug). Its f64 twin and suite are generated, and the suite passes.

**`select_threat_response`, transcribed exactly.** It computes four scores in survival.rs's operation order. Freeze's
`(1 − size).max(0)` takes Rust's NaN-dropping max (`_jnt_max`). Then `max_by` with `partial_cmp(…).unwrap_or(Equal)`
runs over fight, flight, freeze and fawn: the later score replaces the best unless the best compares greater. So an
exact tie goes to the later response, and a NaN score lets the later one through. D11 changes only `dominant_instinct`'s
NaN rule, so this one keeps 1.2.0's behaviour.

| Rows (`tests/golden/survival.tsv`, the f32 tier, class A) | Count |
|---|---|
| a grid of quarters (size up to 2), 74 of its 875 sets tied at the top score | 875 |
| an edge grid: NaN, ±inf, −0, −1, 0.3, 1, 2 in every trait | 2,048 |
| seeded draws in the documented ranges, then past them | 1,800 |
| SurvivalState's and ThreatResponse's codecs and Debug | 7 + 21 + 7, 4 + 15 + 4 |

Every row passes on the four targets. `tests/survival.tcyr` (41 assertions) holds survival.rs's six tests and three
doc tests, and the tie and NaN rule by hand: flight and fawn tied at 1.0 give fawn, and a NaN speed hands the choice
along to fawn. `tests/integration.tcyr` starts with 1.2.0's first integration test, `fearful_fast_creature_flees`
(instinct and survival together). The fuzz harness reads every input as both enums, and runs
`select_threat_response` on its first 16 bytes as four traits' bits: always a variant.

## 11. habituation (M2 part 4, 2026-12-02)

`src/habituation.cyr`, the f32 tier, with `src/habituation_shared.cyr` (the two structs' field names) and the generated
`src/habituation_data.cyr` (`HabituationParams::default()`'s five rates and `StimulusResponse::new()`'s literals; the
count's `0` is the first integer literal there, one shared `const`). Its f64 twin and suite are generated, and the suite
passes.

**`expose` and `decay`, transcribed exactly.** `expose` clamps the intensity, counts the exposure, builds habituation
toward its ceiling, `h + rate·(max − h)·(1 − 0.8·i)` in habituation.rs's order, clamps it to [0, max], and adds
`rate·i` to sensitization, with no ceiling (the ceiling D11 defers to 2.2 is not here). `decay` multiplies each level by
its correctly rounded `expf(−k·dt)`, then drops each to 0 below 1e-6, both decays before both floors, as written.

| Rows (`tests/golden/habituation.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `StimulusResponse::new`, `default`; `HabituationParams::default` | A | 1 each |
| `expose`: 102 states (each level at NaN, ±inf, ±0, −1, the smallest subnormal, 1e-7, 0.5, 1, 2, and 1e-6 and 0.9 with their neighbours; the count at 0, 1, 7, u32's maximum and the value below it, −1, 2³² and 2⁴⁰) at 11 intensities, then 11 parameter sets (`habituation_max` −0.5, NaN, +inf and 0 among them) and draws | B | 3,629 |
| `decay`: the same states at 14 steps (±0, 1/60 to 1,000, −1, 10³⁰, +inf, NaN), then the 11 sets, and draws | C | 3,473 |
| `response_multiplier`, `is_habituated`, `is_sensitized`: the states, and ±3 ulps about the 0.2 and 1.5 thresholds | B, A, A | 287 each |
| `dishabituation_boost` (21 intensities under the 11 sets), `generalized_habituation` (27 sources × 23 similarities) | B | 231, 621 |
| 68 sessions in frames of 20 steps: 56 seeded (200 steps at `dt` from 1/60 to 600, a third of them exposures, under four parameter sets), the 1.2.0 tests' runs, and short sessions through NaN, ±inf, negative inputs and edge parameters | T | 577 |
| the codecs and Debug of StimulusResponse and HabituationParams | A | 38 + 41 + 38; 17 + 22 + 17 |

Every row passes at 0 ulp on the four targets.

**Two port rules.**
- **The count** is a u32 held in an i64 (ADR 002 row 7, as built): `_jnt_sat_u32` saturates it into u32's range, so
  `saturating_add(1)` stops at 4294967295, and a negative value counts from 0. The writers write the saturated value.
  The reader takes a JSON integer from 0 to 4294967295, and refuses `7.0`, `-0`, `-1`, `1e2` and 4294967296, as
  serde does.
- **The clamp by a parameter** (ADR 002 row 18). `expose` is the one site of jantu's 97 clamps whose bound is not a
  literal, `clamp(0.0, params.habituation_max)`. Rust's `f32::clamp` panics when `habituation_max` is below 0 or NaN.
  The port runs the clamp's two comparisons without the assertion. A negative ceiling is where habituation ends up,
  and a NaN one passes the sum through, which is NaN because the room is. No value 1.2.0 returns changes.

**Tests.** `tests/habituation.tcyr` has 49 assertions: habituation.rs's eleven tests and four doc tests as written,
the count's saturation, `expose` under a negative and a NaN ceiling, and the surface. It also checks the default
documents and Debug, a short buffer, and refused counts that leave the response untouched. Both serde round trips
read back exactly. The fuzz harness reads every input as a StimulusResponse and a HabituationParams: each value read
round-trips bit for bit, a count read is in u32's range, a refused document leaves the response as it was, and
`expose` and `decay` run under any parameters read, the input's first four bytes as the intensity's and the step's
bits.

## 12. memory (M2 part 5, 2026-12-02)

`src/memory.cyr`, the f32 tier, with `src/memory_shared.cyr` (MemoryType, its codec and Debug, the field names) and
the generated `src/memory_data.cyr` (`new`'s reinforcement count, 1). Its f64 twin and suite are generated, and the
suite passes. The struct puts its two 8-byte fields first, since Cyrius packs with no padding; its codecs and Debug
keep Rust's field order.

**`reinforce` and `forget`, transcribed exactly.** `reinforce` clamps the amount, counts, and adds half the amount of
the room to 1, clamped. `forget` converts the count to a float once (`as f32`, `_jnt_of_int`), takes the protection
`1 / (1 + 0.2·count)` and the rate `0.01·protection`, multiplies the strength by the correctly rounded `expf(−rate·dt)`
and drops it to 0 below 1e-6. `social_recognition` is `(1 − exp(−0.3·n)) · exp(−0.01·max(t, 0))`, two correctly
rounded `expf` calls, with Rust's NaN-dropping max on the time.

| Rows (`tests/golden/memory.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `MemoryTrace::new`: every type, 19 strengths (NaN, ±inf, ±0, −1, 2, the smallest subnormal, 1e-7, 0.5, 0.8, 1 and the value below it, 1e-6 and 0.1 with their neighbours) and 5 of 15 valences each (−0.3 and 0.3 with their neighbours among them) | A | 665 |
| `reinforce`: 209 states (the 19 strengths, each with 11 counts: 0, 1, 2, 10, 27,957, 27,958, u32's maximum and the value below it, −1, 2³², 2⁴⁰) at 10 amounts, and drawn states | B | 2,210 |
| `forget`: the 209 states at 16 steps (±0, 1/60 to 600, −1, 10³⁰, +inf, NaN), and drawn states | C | 3,464 |
| `is_accessible`, `is_aversive`, `is_appetitive` (their thresholds ±1 ulp among the states) | A | 329 each |
| `neophobia_modifier`, `spatial_reliability` | B | 25, 325 |
| `social_recognition`: 24 counts (0, 2²⁴ and 2²⁴ + 1, u32's maximum, negative and past the range among them) at 19 times (NaN, ±inf, ±0 and −1 among them) | C | 456 |
| 65 sessions in frames of 20 steps: 56 seeded (200 steps at `dt` from 1/60 to 600, a third of them reinforcements), the 1.2.0 tests' runs, runs from counts 27,957, 27,958 and u32's maximum less one at `dt` 1/60, and short runs through NaN, ±inf and negative inputs | T | 572 |
| the codecs and Debug of MemoryType and MemoryTrace | A | 7 + 24 + 7; 48 + 43 + 48 |

Every row passes at 0 ulp on the four targets.

**The D11 change: the reader clamps** (ADR 002 row 11, as built). 1.2.0's `new` already clamped strength to [0, 1] and
valence to [−1, 1], and the port keeps those clamps as they are, NaN passing through. Its derived reader took any value.
The port's reader applies the same two clamps after reading every field, so `{"strength":1.5,…,"valence":-3}` reads
as 1 and −1, `-0.5` as 0, and `1e39`, infinite in binary32, as the bound. The count is read as written, a JSON integer
in u32's range (row 7), and saturates into it wherever the port uses it.

**What binary32 does at a count of 27,958.** `forget`'s step factor at `dt` 1/60 rounds to 1 from that count on, so
such a memory stops fading step by step (ADR 005's table). The port keeps that in the f32 tier, as 1.2.0 has it; the
f64 tier keeps the memory fading, which is why it exists. Sessions from 27,957 and 27,958 pin both sides, and the
suite checks each tier's behaviour, telling the tiers apart by the trace's size.

**Tests.** `tests/memory.tcyr` has 71 assertions: memory.rs's fourteen tests and five doc tests as written, the
reader's clamps, the counts' saturation (a negative encounter count recognizes no one), the 27,958 boundary, and the
surface (the document and Debug, a short buffer, a type that is no variant, refused documents leaving the trace
untouched). Both serde round trips read back exactly. The fuzz harness reads every input as a MemoryType and a
MemoryTrace: a trace read is within its ranges and round-trips bit for bit. It also runs `social_recognition` on the
input's first 12 bytes, which stays in [0, 1].

## 13. The M2 exit: reference scenarios and bhava's call shapes (2026-12-02)

Port plan §6.2 asks for two more kinds of evidence beside the per-function rows: scenarios from the literature jantu
implements, and the calls its consumers make. M2's are below. Both are class T rows replayed frame by frame, and the
scenarios also run as suite tests in both tiers.

**Allostatic load** (McEwen & Stellar 1993; McEwen 1998): `stress::scenario::allostatic_load`, 59 frames of one
script, a step an hour (gen.py's `allostatic_load_script`). The suite test `allostatic_load_scenario` asserts the three
properties in both tiers:

| Phase | Script | What the model shows |
|---|---|---|
| one acute stressor | 0.8, then two safe days (safety 0.9) | acute stress spikes to 0.4 and is gone within a day; chronic stress stays near 0.03 |
| repeated hits | 14 days of four stressors of 0.7 a day, six unsafe hours (safety 0.1) after each | chronic stress passes 0.6 on day 4 and saturates; resilience erodes from 1 to 0.28; immune function falls to 0.32; anxiety drives ×1.5, luxury drives ×0.4 |
| recovery | 30 safe days (safety 1) | acute stress clears in a day; chronic stress stays above 0.6 for five days and above 0.2 for two weeks; resilience is restored within a week |

**Dual-process habituation** (Groves & Thompson 1970, with Thompson & Spencer's 1966 properties):
`habituation::scenario::dual_process`, 17 frames of four sessions under the default parameters, a trial every 10 time
units (gen.py's `dual_process_scripts`). A third op adds `dishabituation_boost` to sensitization, as 1.2.0's
dishabituation test does. The suite test `dual_process_scenario` asserts, in both tiers:
- **decrement:** a weak stimulus (0.2) gives 0.94 on the first trial and 0.29 on the fortieth, each trial below the
  last;
- **intensity:** a strong one (0.8) habituates less, 0.69 after 40 trials;
- **spontaneous recovery:** a rest of 500 brings the weak series back to 0.84;
- **re-habituation:** the series then falls faster than the first time (0.42 against 0.46 on the tenth trial);
- **dishabituation:** a strong extraneous stimulus (0.9) lifts a habituated response from 0.30 to 0.41;
- **sensitization:** five intense exposures give 2.18; over 20 units of rest sensitization keeps 37% where
  habituation keeps 94%.

Both scenarios were checked on the binary32 and binary64 models before the tests were written: the properties and
their margins are the same in both tiers.

**bhava's call shapes** (port plan §2 item 10). bhava 2.0.0 (tag 2.0.0, `src/compat.rs`) converts jantu's types into
its mood model (2.0.2 re-transcribes every bhava shape to bhava 2.1.0: §43). Its six conversions over M2's types are bhava's code, not jantu's, so they are transcribed twice, as
rasayan did sharira's: by hand in `gen.py` (the model) and in `tests/bhava_compat.cyr` over the port's API (the
harness). `tests/golden/bhava.tsv` pins them:

| Rows (`tests/golden/bhava.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `load_from_stress`: a grid of 12 × 6 × 6 edge states, and draws | B | 492 |
| `mood_shift_from_instinct`: every type at 18 priorities (the emotion and the magnitude, rest's `-intensity * 0.5` keeping −0) | B | 162 |
| `instinct_layer_score`, `energy_drain_from_drives`: slices empty, single, tied, with NaN, with Rest among them, all nine types, and drawn | B | 105 each |
| `reactivity_from_habituation`: 10 habituations × 9 sensitizations | B | 90 |
| `actr_seed_from_memory`: 11 strengths × 11 valences | A | 121 |
| bhava's sessions, each frame's state with bhava's value of it: its tests' and doc examples' runs, and 60-Hz loops of 1,200 frames (a stressor every 2 s; an exposure every half second; a reinforcement every 5 s from a threat and a food memory) | T | stress 62, habituation 63, memory 120 |

Every row passed on the first run. `instinct_layer_score` goes through the port's `dominant_instinct`, so a NaN
priority is ranked lowest there too (D11). `mood_from_threat_response` reads only the enum, which the survival rows
pin; bhava's other shapes join at M3 to M5. `tests/bhava.tcyr` runs bhava's own 13 tests and 6 doc examples of the six
conversions on the port (25 assertions); `scripts/rust_test_ledger.py` doesn't count them, since they are bhava's.

**M2 is complete:** five modules (instinct, survival, stress, habituation, memory), all 79 of their Rust tests and the
first integration test ported, 13 of 13 benches twinned, the two reference scenarios, and bhava's M2 shapes. The corpus
is 113,916 rows.

## 14. social (M3 part 1, 2026-12-03)

`src/social.cyr`, the f32 tier, with `src/social_shared.cyr` (SocialRole, its codec and Debug). social.rs has no
`Default` or `new` literal, so no generated data file. Its f64 twin and suite are generated, and the suite passes.

**HierarchyPosition** is `JntHierarchyPosition { value: f32; }`, as DriveLevel is built: its constructor clamps with
`math::clamp01` (NaN to 0, −0 to +0), and its reader goes through the constructor as 1.2.0's validating `Deserialize`
does, a bare number only (`42.0` reads as 1, `1e39`, infinite in binary32, as 1, `[0.5]` and `"0.5"` are refused).
`eq` and `cmp` are the derived `PartialEq` and `PartialOrd`, `cmp` answering `JNT_CMP_UNORDERED` for a NaN set by
hand. `contest` compares the two rounded products, so a tie and a NaN lose both ways.

**group_cohesion, transcribed exactly.** 0 for no distances or a maximum ≤ 0 (a NaN maximum passes that test and gives
NaN, as in Rust). The distances are summed left to right from −0.0, the seed of Rust's float `Sum` (P1), the count
converts once (`len() as f32`), and `1 − avg / max` is clamped with Rust's clamp, a NaN passing through. Order shows:
`[2²⁴, 1, 1]` sums to 2²⁴ in binary32 where `[1, 1, 2²⁴]` sums to 2²⁴ + 2, and the rows hold both; `[10²⁰, 1, −10²⁰]`
against `[10²⁰, −10²⁰, 1]` shows it in either tier, which the suite checks.

**Slices.** 1.2.0's `&[f32]` is a pointer and a count. A tier module may not load 32 bits (gen_f64.py refuses it), so
it reads element i through `_jnt_at(p, i)` in `src/mathx.cyr`, which the transform renames to `_jnt64_at`, an 8-byte
load. A caller builds the slice in a `var a: f32[N]` with `_jnt_put`, and the transform makes both `f64`. The first
`&[f32]` came here; the later ones (swarm's, genetics') read through the same pair. `_jnt_at` is `#inline`, as the cohesion's bench showed.

| Rows (`tests/golden/social.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `HierarchyPosition::new`, `is_dominant`, `is_subordinate`: 52 values (two NaN patterns, ±inf, ±0, −1, the smallest subnormal, 1e-7, 0.3, 0.7 and 1 with their neighbours, 1.5, 2, and draws) | A | 52 each |
| `eq`, `cmp`: 22 × 8 pairs | A | 176 each |
| `contest`: 10 positions against 10 at 13 × 3–4 aggressions (NaN, ±inf, ±0, −1, the smallest subnormal, 0.3 to 2), 200 draws, 150 near ties (the opponent's aggression at the tie and a step either side, so the products round together or apart), and the tests' four | B | 4,879 |
| `group_cohesion`: 35 shaped slices (empty, single, tied, NaN, ±inf, ±0, negative, cancelling, absorbing, the bench's) and 16 drawn of 2 to 1,000 distances, at 13 maxima (NaN, ±inf, ±0, −1, the smallest subnormal, 1e-7 to 10³⁰) or half of them, and 60 drawn | B | 697 |
| the codecs and Debug of SocialRole and HierarchyPosition | A | 10 + 30 + 10; 25 + 23 + 25 |

Every row passes at 0 ulp on the four targets. No D11 change: nothing in social.rs panics, and its one order-sensitive
step, the sum, is transcribed.

**bhava's `dominance_from_rank`** (`position.value() * 2.0 - 1.0`) joins the call shapes: 59 rows over the positions
HierarchyPosition's constructor makes, appended to `tests/golden/bhava.tsv` (now 1,379) so that the M2 exit's 1,320
stay byte for byte as they were; `_bh_dominance_from_rank` in `tests/bhava_compat.cyr` and bhava's two tests and doc
example in `tests/bhava.tcyr`. It is bhava's only call into social.rs.

**Tests.** `tests/social.tcyr` has 82 assertions: social.rs's eight tests and three doc tests as written, the strict
thresholds (0.7 is not dominant, 0.3 not subordinate), −0 made +0, the comparisons with a NaN, Debug in both forms, a
short buffer, refused documents leaving the position untouched, the contest's ties and NaN, the cohesion's edges (no
distances, a maximum of ±0 or NaN, a NaN distance, both clamps, the bench's group at exactly 0.7525 in both tiers) and
the sum's order. `tests/integration.tcyr` gains `social_dynamics`. The fuzz harness reads every input as a SocialRole
and a HierarchyPosition (a position read is in [0, 1] and round-trips), runs `group_cohesion` over the input's bytes
as distances (the answer is in [0, 1] or NaN), and contests on its first 16 bytes (never both sides winning).

## 15. contagion (M3 part 2, 2026-12-03)

`src/contagion.cyr`, the f32 tier, with `src/contagion_shared.cyr` (EmotionalState, its codec and Debug, and
Susceptibility's field names). contagion.rs has no `Default` or `new` literal, so no generated data file. Its f64
twin and suite are generated, and the suite passes.

**Transcribed in contagion.rs's order.** `effective` is `(base · (1 − rank·0.5)) · (1 + arousal·0.5)`, clamped.
`emotional_influence` returns 0 when `distance >= max_range || max_range <= 0` (a NaN on either side passes that test
and gives NaN, as in Rust), then clamps the intensity and rank and takes `(intensity · (1 − d/max)²) · (0.5 +
rank·0.5)`, clamped. `contagion_transfer` is `(influence · susceptibility) · 1.5`, or `· 1.0` without a match, clamped;
the match is any nonzero value.

**aggregate_pressure** (ADR 002 row 5, as built). The slice is `JntInfluence { state; magnitude }`, Rust's
`(f32, EmotionalState)` with its 8-byte field first. The four totals start at +0 (`0.0_f32`, not the −0.0 of `Sum`)
and are held in a typed `f32[4]`, which the transform makes `f64[4]` (probe P4's form). They are ranked in
declaration order as `max_by` with `partial_cmp(…).unwrap_or(Equal)` ranks them: a later total is taken unless the one
kept compares greater, so the last of equal totals wins and a NaN total gives way to the next one (it is kept only
when it comes last). No D11 change. Rust's `Option<(EmotionalState, f32)>` is the answer 1 with a `JntPressure`
filled, or 0 for none; a state that is no variant answers −1 and writes nothing.

| Rows (`tests/golden/contagion.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `Susceptibility::new`: a grid of 14 values per field (NaN, ±inf, ±0, −1, the smallest subnormal, 0.1 to 1.5), the third field at every fourth | A | 687 |
| `Susceptibility::effective`: the same states, as stored, and 100 drawn | B | 787 |
| `emotional_influence`: 12 distances × 10 ranges (NaN, ±inf, ±0, −1, the smallest subnormal, 1e30 among them) × 20 intensity and rank pairs; a distance at, below and above the range and its half; 300 drawn; the tests' eight | B | 2,771 |
| `aggregate_pressure`: empty; one influence of each state at 9 magnitudes; ties in both orders, NaN first, last and alone, ±0, all negative, ±inf, cancelling `[10³⁰, 1, −10³⁰]` and absorbing `[2²⁴, 1, 1]` sums, the tests' slices and the bench's 20; drawn slices of 1 to 40 | B | 100 |
| `contagion_transfer`: 14 × 7 values, matched and not, 100 drawn, the tests' | B | 300 |
| the codecs and Debug of EmotionalState and Susceptibility | A | 4 + 18 + 4; 43 + 47 + 43 |

Every row passes at 0 ulp on the four targets.

**The D11 change: the reader clamps** (ADR 002 row 11, as built). `new` keeps 1.2.0's clamps, Rust's clamp passing
a NaN through. The derived reader took any value; the port's reads all three fields, then clamps each to [0, 1]
through `new`, so `{"base":1.5,"rank":-0.5,"arousal":1e39}` reads as 1, 0 and 1. A refused document leaves the
profile untouched.

**bhava's contagion and cohesion shapes.** `mood_from_contagion(state, magnitude)` scales the magnitude, clamped to
[0, 1], by each state's six coefficients into a MoodVector (`BhMood` in `tests/bhava_compat.cyr`; a negative
coefficient is bhava's negative literal, so a zero magnitude gives −0 there). `trust_from_cohesion` is
`cohesion.clamp(0, 1) − 0.5`; bhava documents it over `group_cohesion`'s answer, so part 1 should have carried it,
and it lands here. Each has rows alone (96 and 35), and `bhava::flow::` rows run bhava's documented chain through the
port: `aggregate_pressure` into `mood_from_contagion` (32, presence included) and `group_cohesion` into
`trust_from_cohesion` (27). The 190 rows are appended to `bhava.tsv`, the earlier 1,379 unchanged, and bhava's eight
tests and two doc examples of the two shapes run in `tests/bhava.tcyr`.

**Tests.** `tests/contagion.tcyr` has 64 assertions: contagion.rs's ten tests and five doc tests as written (the
Susceptibility round trip reads back exactly), the constructor keeping a NaN against the reader clamping, the
document and Debug in both forms, a short buffer, refused documents, the influence at the range, with a range of −0,
a NaN distance and a negative distance (clamped to 1), the pressure's ties, a NaN total kept when last and giving way
when first, congruent sums and a state that is no variant, and the transfer's match and clamps. The fuzz harness reads
every input as an EmotionalState and a Susceptibility (a profile read is in [0, 1] and round-trips bit for bit), runs
the influence and the transfer on its first 16 bytes and the pressure over its bytes as influences.

## 16. kin (M3 part 3, 2026-12-03)

`src/kin.cyr`, the f32 tier, with `src/kin_shared.cyr` (Relatedness, its codec and Debug). kin.rs's eight
coefficients are M0's generated constants (`JNT_KIN_RELATEDNESS_*` and their `JNT64_` twins in `src/constants.cyr`,
ADR 002 row 17), so the module needs no data file. Its f64 twin and suite are generated, and the suite passes.

**Transcribed in kin.rs's order.** `hamiltons_rule` rounds `relatedness · benefit` and compares it with the cost: a
tie or a NaN refuses the act. `inclusive_fitness` is `direct + indirect · r.clamp(0, 1)`, the product rounded before
the sum (Rust contracts nothing into a fused multiply-add), the clamp Rust's, so a NaN relatedness passes through.
`should_alarm_call` clamps the survival reduction and the lethality, takes their product as the cost and 0.8 of the
reduction per member, scales it by the group size `as f32`, and applies Hamilton's rule. The group size, a u32 in
1.2.0, is an i64 saturated into u32's range (ADR 002 row 7), so 2⁴⁰ counts as 4,294,967,295 and −1 as 0.

**Relatedness, a unit struct.** 1.2.0's `pub struct Relatedness;` carries only associated constants. The port keeps
the type, `struct JntRelatedness { }`, which the toolchain takes at size 0, so surface parity finds it by name. serde
writes a unit struct as `null` and reads one only from `null` (serde_json's `deserialize_unit`; whitespace around it
allowed, anything else refused), and the derived Debug writes its name in both forms. The codec reads the document's
root through `src/json.cyr`'s open and close and checks for bayan's null tag; it is the only unit struct in 1.2.0.

| Rows (`tests/golden/kin.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `hamiltons_rule`: 13 relatedness values (NaN, ±inf, −0, −1, the smallest subnormal, 2, the coefficients) × 14 benefits × a third of 14 costs (NaN, ±inf, ±0, −1, the smallest subnormal, 0.01 to 10³⁰); 150 drawn with the cost at the rounded product and a step either side; the tests' and doc's | B | 1,308 |
| `inclusive_fitness`: 14 × 14 direct and indirect values × a quarter of the relatedness values; 200 drawn; the tests' and two cancellations | B | 841 |
| `should_alarm_call`: 12 group sizes (0, 1, 2, 5, 8, 100, 2²⁴ and 2²⁴ + 1, u32's maximum, −1, 2³², 2⁴⁰) × 11 reductions × a quarter of 8 lethalities × a quarter of 11 relatedness values; 300 drawn; 150 near ties (the relatedness at cost / benefit and a step either side); the tests' | B | 1,545 |
| Relatedness's `to_json`, `debug` and `from_json` (17 documents: `null` with whitespace, near misses, other values, trailing text) | A | 1 + 1 + 17 |

Every row passes at 0 ulp on the four targets. No D11 change.

**Tests.** `tests/kin.tcyr` has 44 assertions: kin.rs's nine tests and four doc tests as written, the eight
coefficients, Hamilton's rule at a tie (`0.5 · 10 = 5`), with a NaN either side and a negative cost, the relatedness
clamp at 2, −1 and NaN, a negative indirect part, the alarm call with no group, a negative size, 2⁴⁰ against u32's
maximum, no risk and clamped inputs, and the unit struct's codec (`null`, a short buffer, whitespace, refusals). The
fuzz harness reads every input as a Relatedness and runs the rule and the alarm call on its first 24 bytes (each 0 or
1 for any bits and any group size).

## 17. pack (M3 part 4, 2026-12-03)

`src/pack.cyr`, the f32 tier, with `src/pack_shared.cyr` (HuntPhase, its codec and Debug). pack.rs has no `Default`
or `new` literal, so no generated data file. Its f64 twin and suite are generated, and the suite passes.

**Transcribed in pack.rs's order.** `hunt_success_probability` converts the pack size once (`as f32`), takes the size
factor `1 − exp(−0.3 · n)` on the correctly rounded `expf` (1.2.0's `−0.3` is the negated literal 0.3), divides it by
the difficulty floored at 0 with Rust's max (which drops a NaN, so a NaN difficulty reads as 0) plus 0.01, and clamps
to [0, 0.95]. `food_share` is 0 for an empty pack, else `(rank + 0.1) / ((n − 1)·0.5 + 0.1·n)`, 1.2.0's closed form of
the series `Σ (i/n + 0.1)`. Both pack sizes, u32s in 1.2.0, are i64s saturated into u32's range (ADR 002 row 7): −1
is an empty pack and 2⁴⁰ counts as 4,294,967,295.

| Rows (`tests/golden/pack.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `hunt_success_probability`: 18 pack sizes (0 to 10,000, 2²⁴ and 2²⁴ + 1, u32's maximum, −1, 2³², 2⁴⁰) × 16 difficulties (NaN, ±inf, −1, −0.01, ±0, the smallest subnormal, 0.01 to 10³⁰), 300 drawn, the tests' | C | 596 |
| `food_share`: 15 ranks (NaN, ±inf, −1, −0.1, ±0, the smallest subnormal, 0.1 to 2) × the 18 sizes; every pack of 1 to 500 at ranks 0, 0.3 and 1 (the Rust test's grid); 200 drawn sizes to 100,000 | B | 1,970 |
| HuntPhase's codec and Debug | A | 6 + 22 + 6 |

Every row passes at 0 ulp on the four targets, the exponential's against MPFR. No D11 change.

**Tests.** `tests/pack.tcyr` has 44 assertions: pack.rs's eight tests and three doc tests as written. The series test
sums `i/n + 0.1` from −0.0 as Rust's `Sum` does and finds the closed form within 1e-4 relative for every pack of 1 to
500 at the three ranks, in both tiers. Beside them: no pack and a negative one have no chance, the cap is exactly
0.95, a NaN difficulty reads as 0 and an infinite one gives 0, 2⁴⁰ counts as u32's maximum, one hunter's chance is
`(1 − e^−0.3) / (2 + 0.01)` to the bit, the ten shares of a pack ranked 0 to 0.9 sum to 1 within 10⁻⁶, a lone hunter
gets 10, and a NaN rank passes through. `tests/integration.tcyr` gains `alpha_predator_hunts_successfully`. The fuzz
harness reads every input as a HuntPhase and runs both functions on its first 12 bytes: the chance stays in [0, 0.95]
for any bits, and a share is 0 for an empty pack and NaN only from a NaN rank.

## 18. swarm (M3 part 5, 2026-12-03)

`src/swarm.cyr`, the f32 tier, with `src/swarm_shared.cyr` (SwarmBehavior and PheromoneType, their codecs and Debug,
and Pheromone's field names). swarm.rs has no `Default` or `new` literal, so no generated data file. Its f64 twin and
suite are generated, and the suite passes.

**Transcribed in swarm.rs's order.** `evaporate` is `strength *= 1 − rate.clamp(0, 1)`, one rounded product (Rust's
clamp, so a NaN rate spoils the strength); `is_detectable` is `strength > 0.01`. `path_selection_probability` sums
the pheromones left to right from −0.0, the seed of Rust's float `Sum` (P1), over a `&[f32]` read through `_jnt_at`,
returns 0 for a total ≤ 0 (a NaN total passes that test and gives NaN) and else the path's share. `quorum_reached` is
false for no voters and else `votes as f32 / total as f32 >= threshold`, the share rounded before the comparison; both
counts, u32s in 1.2.0, are i64s saturated into u32's range (ADR 002 row 7).

**Pheromone's `[f32; 3]` position.** Cyrius struct fields cannot be arrays (port plan §2), so the position is three
consecutive fields, `position_x`, `position_y` and `position_z`, the form garjan's and bijli's soorat types use; the
8-byte type field comes first. The codec copies the three into a local `f32[3]` and hands it to `src/json.cyr`'s and
`src/debug.cyr`'s array helpers (`_jnt_jw_nums`, `_jnt_jr_nums`, `_jnt_dbg_nums`, each renamed to its f64 twin by the
transform), so the document is serde's three-number array (exactly three on read: two or four refuse) and the Debug
text the nested list, a level deeper in `{:#?}`. The values are read as written; 1.2.0 validates nothing here.

| Rows (`tests/golden/swarm.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `Pheromone::evaporate`: 14 strengths (NaN, ±inf, −1, ±0, the smallest subnormal, 0.01 and its neighbours, 0.5 to 2) × 13 rates (NaN, ±inf, −1, ±0, the smallest subnormal, 0.05 to 2); 150 drawn | B | 332 |
| 18 sessions of repeated evaporation in frames of 20 steps: 20 steps at 0.3, 400 at 0.05, 200 at 0.5 and 0.001, 60 at 0.95 (into the subnormals and 0), 12 drawn, one through NaN, ±inf and out-of-range rates | T | 105 |
| `Pheromone::is_detectable` at 0.01 and its neighbours | A | 24 |
| `path_selection_probability`: 31 slices (empty, single, tied, negative, ±0, NaN first and last, ±inf, cancelling `[10³⁰, 1, −10³⁰]` against `[10³⁰, −10³⁰, 1]`, absorbing `[2²⁴, 1, 1]`, 10 and 100 tenths, drawn up to 1,000 long) × 12 path values or half of them; 100 drawn | B | 466 |
| `quorum_reached`: 12 vote counts × 8 voter counts (0 to u32's maximum, −1, 2⁴⁰) × 11 thresholds (NaN, ±inf, −1, 0, the smallest subnormal, 0.3 to 1.5); 150 near ties, the threshold at the rounded share and a step either side; the tests' | B | 1,512 |
| the codecs and Debug of SwarmBehavior, PheromoneType and Pheromone | A | 5 + 18 + 5; 4 + 16 + 4; 20 + 36 + 20 |

Every row passes at 0 ulp on the four targets. No D11 change.

**Tests.** `tests/swarm.tcyr` has 70 assertions: swarm.rs's seven tests and five doc tests as written (the doc's two
evaporations multiply to 0.49), evaporation at a rate of 2, −1 and NaN, a hundred 5% steps falling below detection
with the position kept, 0.01 itself undetectable, path choice with no paths, a negative total, a NaN pheromone and a
sum whose order shows in either tier (`[10²⁰, 1, −10²⁰]` totals 0, `[10²⁰, −10²⁰, 1]` totals 1), the quorum at a
rounded share of 6/10 against 0.6, votes past the total, no votes against a threshold of 0, negative and 2⁴⁰ counts and
a NaN threshold, and the codecs (the document, both Debug forms, a short buffer, a position of two or four numbers
refused, serde's sequence form, a type that is no variant). `tests/integration.tcyr` gains `swarm_decision_making`.
The fuzz harness reads every input as the three types (a deposit read with finite numbers round-trips bit for bit),
runs path choice over its bytes (a NaN path gives NaN, or 0 when the total is not above 0) and the quorum on its first
20 bytes.

## 19. territory (M3 part 6, 2026-12-03)

`src/territory.cyr`, the f32 tier, with `src/territory_shared.cyr` (TerritoryMark's field names). territory.rs has no
`Default` or `new` literal and no enum, so the shared file holds only the names. Its f64 twin and suite are
generated, and the suite passes.

**Transcribed in territory.rs's order.** `decay` is `(strength − rate).max(0.0)`, Rust's max dropping a NaN, so a NaN
strength or rate decays to 0 and a negative rate adds strength, uncapped; `is_active` is `strength > 0.05`.
`territorial_response` is `own.max(0) / (intruder.max(0) + 0.01) · aggression`: both strengths floored, a NaN as 0,
the aggression's sign and NaN carried through.

**TerritoryMark.** Its `[f32; 3]` position is three fields, `position_x`, `position_y` and `position_z`, as Pheromone's
(§18), written and read as serde's three-number array. Its owner id is a u64 in 1.2.0. The port holds it as the
64-bit word in an i64: `_jnt_jr_uint` with a maximum of −1 reads any JSON integer from 0 to 2⁶⁴ − 1 (2⁶³ and up become
negative words), and `_jnt_jw_u64` and `_jnt_dbg_u64` write the word unsigned, so the text is 1.2.0's over u64's whole
range. A float, a negative number, `-0` or 2⁶⁴ is refused, as serde_json refuses them for a u64. ADR 002 row 8 makes
soorat's TerritoryRegion's owner a u64 like this one at M6.

| Rows (`tests/golden/territory.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `TerritoryMark::decay`: 16 strengths (NaN, ±inf, −1, ±0, the smallest subnormal, 0.05 and its neighbours, 0.1 to 2) × 13 rates (NaN, ±inf, −1, ±0, the smallest subnormal, 0.05 to 2), owners over u64's range; 150 drawn | B | 358 |
| 16 sessions of repeated decay in frames of 20 steps: 40 at 0.05, 20 at 0.3 and 0.96, 20 at 0.5 from 0.1, 1,200 at 0.001, 10 drawn, one through NaN, ±inf and a negative rate | T | 96 |
| `TerritoryMark::is_active` at 0.05 and its neighbours | A | 26 |
| `territorial_response`: 12 owner strengths × 12 intruder strengths (NaN, ±inf, −1, −0.01, ±0, the smallest subnormal, 0.3 to 2) × half of 10 aggressions; 300 drawn; the tests' | B | 1,025 |
| TerritoryMark's codec and Debug (owners 0, 1, 42, 2⁶³ − 1, 2⁶³, 2⁶⁴ − 1 and drawn; refused owners and positions) | A | 20 + 37 + 20 |

Every row passes at 0 ulp on the four targets. No D11 change.

**bhava's `mood_from_territorial`.** bhava documents its input as `territorial_response`'s answer: the response
clamped to [0, 1] times six coefficients into a MoodVector (joy −0.1, arousal 0.5, dominance 0.6, trust −0.2,
interest 0.2, frustration 0.4; the negative ones bhava's negative literals). Its rows run alone (35) and fed the
port's `territorial_response` (`bhava::flow::territorial_mood`, 40, responses past 1 among them). The 75 rows are
appended to `bhava.tsv`, the earlier 1,569 unchanged, and bhava's two tests and doc example run in `tests/bhava.tcyr`.

**Tests.** `tests/territory.tcyr` has 34 assertions: territory.rs's five tests and two doc tests as written, decay
with a NaN rate, a NaN strength and a negative rate, the position and owner kept, 0.05 itself inactive, the response
with a negative intruder (as 0), a NaN owner (as 0), a negative and a NaN aggression, and the codec (the document,
both Debug forms, a short buffer, u64's maximum written unsigned and read back to the word −1, and a float, negative
or overflowing owner and a two-number position refused, the mark untouched). `tests/integration.tcyr` gains
`territory_lifecycle`: twenty decays of 0.05 leave a fresh mark inactive. The fuzz harness reads every input as a
TerritoryMark (a mark with finite numbers round-trips bit for bit), and runs decay (never negative nor NaN) and the
response on its bits.

## 20. signals (M3 part 7, 2026-12-03)

`src/signals.cyr`, the f32 tier, with `src/signals_shared.cyr` (SignalModality and SignalFunction, their codecs and
Debug, and Signal's field names) and the generated `src/signals_data.cyr` (`Signal::new`'s honesty, 1.0, in both
tiers). Its f64 twin and suite are generated, and the suite passes.

**Transcribed in signals.rs's order.** `Signal::new` clamps the intensity with Rust's clamp (a NaN passes through)
and sets the honesty from its literal. `signal_range` is the modality's factor times the clamped intensity; gen.py
reads the six factors from the spec's match arms and checks them against SignalModality's variants, and the port
answers NaN for a modality that is no variant (1.2.0's match is exhaustive, so it has no such case). `signal_cost` is
`i · i · (0.3 + h · 0.7)`, both clamped. `detection_probability` is 0 when `distance >= max_range || max_range <= 0`
(a NaN on either side passes that test), else the sigmoid `1 / (1 + exp(−6 · (snr − 0.5)))` of the signal-to-noise
ratio `intensity · (1 − d/max)² / (noise + 0.01)`, on the correctly rounded `expf` (the −6 a negated literal),
clamped. `receiver_response` is `h · (0.4 + f · 0.6) · m`, every input and the result clamped.

**The D11 change: the reader clamps** (ADR 002 row 11, as built). 1.2.0's derived reader took any intensity and
honesty; the port's reads all four fields, then clamps both numbers to [0, 1], so `"intensity":1.5,"honesty":-0.5`
reads as 1 and 0, and `1e39` as 1. A refused document (an unknown variant, a missing field) leaves the signal
untouched.

| Rows (`tests/golden/signals.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `Signal::new`: every modality × function at half of 14 intensities (NaN, ±inf, −1, ±0, the smallest subnormal, 0.2 to 2) | A | 336 |
| `signal_range`: every modality × 17 intensities | B | 102 |
| `signal_cost`: 14 × 14 intensities and honesties; 100 drawn | B | 296 |
| `detection_probability`: 11 distances × 9 ranges (NaN, ±inf, ±0, −1, the smallest subnormal, 1 to 10³⁰) × 20 intensity and noise pairs; a distance at and beside the range and its half; 200 rows at the sigmoid's middle (snr near 0.5 at distance 0); 300 drawn; the tests' | C | 2,499 |
| `receiver_response`: 14 × 14 × a quarter of 14 values; 200 drawn; the tests' | B | 892 |
| the codecs and Debug of SignalModality, SignalFunction and Signal | A | 6 + 20 + 6; 8 + 24 + 8; 20 + 33 + 20 |

Every row passes at 0 ulp on the four targets, the exponential's against MPFR.

**bhava's `mood_from_signal`.** bhava's last shape over M3's types: the effective intensity
`(intensity · (0.5 + honesty · 0.5)).clamp(0, 1)` times one of eight coefficient sets, one per SignalFunction. Where
bhava writes a bare `0.0` (MatingCall's, Contact's and FoodCall's dominance, Submission's interest) the field is +0,
not scaled, so it stays +0 for a NaN intensity; `tests/bhava_compat.cyr` writes those fields after scaling. Its 368 rows
cover signals as `new` makes them and with their honesty changed, as bhava's dishonest-signal test does; they are
appended to `bhava.tsv` (2,012), the earlier 1,644 unchanged. bhava's six tests and doc example run in
`tests/bhava.tcyr`.

**Tests.** `tests/signals.tcyr` has 78 assertions: signals.rs's thirteen tests and seven doc tests as written, `new`
clamping 1.5 and keeping a NaN against the reader clamping both numbers, the six factors, the intensity's clamp and a
modality that is no variant, the cost's clamps, detection at the range, with a range of 0, exactly 1/2 at the
sigmoid's middle (intensity 0.5 over noise 0.99 + 0.01, which is 1 at both precisions) and exactly 1 for a strong
close signal, the response's clamps, and the codecs (the document, both Debug forms, a short buffer, a function that
is no variant). The fuzz harness reads every input as the three types (a signal read is in [0, 1] and round-trips
bit for bit) and runs detection, cost and response on its first 16 bytes (each in [0, 1] or NaN).

**M3's modules are complete:** social, contagion, kin, pack, swarm, territory and signals, all 89 of their Rust tests,
14 of 14 benches, and four of the six integration tests (with M2's, five; the last needs lifecycle, at M4); bhava's
shapes over M3's types (hierarchy, contagion, cohesion, territory, signals) add 692 rows. The M3 exit's reference
scenarios follow.

## 21. The M3 exit: reference scenarios (2026-12-03)

Port plan §6.2's scenarios for M3's modules. Each is a script over the port's functions in a fixed order, its own
arithmetic (a distance, a deposit) rounded at the tier's precision like the rest; gen.py runs the script on its
models, the harness replays it through the port, and the rows are appended to the module's file, so the earlier rows
stay byte for byte as they were (checked). Each module's suite asserts the literature's properties in both tiers, and
every property was checked on the binary32 and binary64 models before the tests were written: every value below is the
same in both.

**Hamilton's rule** (Hamilton 1964). `kin::scenario::haldane` is the smallest integer benefit 0 … 1,000 for which
`hamiltons_rule` pays at a cost (36 rows: the six coefficients × six costs); `kin::scenario::alarm_threshold` the
smallest group 0 … 10,000 for which `should_alarm_call` pays (96 rows: the coefficients × four reductions × four
lethalities). The suite's `hamilton_scenario` asserts:
- **Haldane's "two brothers or eight cousins":** at a cost of 1 a full sibling breaks even at a benefit of 2 and a
  cousin at 8; the rule's strict comparison refuses the tie, so the act pays from 3 and 9 (5 for a half sibling, 2 for
  a clone; never for the unrelated). At a cost of 2.5: 6, 21, and 4 for a haplodiploid sister.
- **Haplodiploidy:** sisters with r = 3/4 pay from 2, sooner than full siblings' 3, the asymmetry Hamilton offered for
  the Hymenoptera's eusociality.
- **Sherman's alarm calls** (1977): at lethality 0.8 a call must warn 2, 2, 3, 5 or 9 relatives as relatedness falls
  from 1 to 1/8, never the unrelated; cousins need 3, 6, 9 and 11 at lethalities 0.2, 0.5, 0.8 and 1.

The survival reduction cancels from the alarm call in exact arithmetic (it scales both cost and benefit), but at an
exact break-even rounding decides: a cousin group at lethality 0.5 is warned from 5 members at a reduction of 0.1 and
from 6 at 0.3. The rows pin that, and both tiers agree; the suite asserts only the monotone properties.

**Emotional contagion** (Hatfield, Cacioppo & Rapson 1993). `contagion::scenario::hatfield`: a group on a line, each
tick every creature in index order taking the aggregate pressure of all the others (`emotional_influence` by distance,
`aggregate_pressure`), the transfer at its effective susceptibility (its arousal its own intensity), and then
amplifying a matching emotion, adopting a stronger one or eroding its own; the update is synchronous. 260 frames of
one tick: five scripted groups and four drawn ones of 5 to 10 creatures. The suite's `hatfield_scenario`, eight
creatures 5 apart with influence reaching 16:
- **Spread and convergence:** fear at 1 in a resting group (calm at 0.02) reaches the creatures at ticks 0, 1, 1, 3,
  5, 8, 11 and 15, never sooner than a nearer one, and by tick 40 the whole group fears at full intensity.
- **Rank:** from a source of rank 0.9 the farthest catches it at 13; from rank 0.1, at 17.
- **Suppression:** a weak alarm (0.4, rank 0.2) in a strongly calm group (0.9, rank 0.8) reaches no one, and the
  source itself is calmed to full intensity by tick 4.

**Pheromone choice and quorum** (Goss et al. 1989; Deneubourg et al. 1990; Seeley & Visscher 2004; Franks et al.
2003). `swarm::scenario::double_bridge`: each tick the ants choose the short branch by `path_selection_probability`
over the two trails, deposit 10 times their share over each branch's length, and both trails evaporate (`evaporate`);
120 frames of ten ticks over nine scripts. `swarm::scenario::quorum`: scouts at a site recruit one more and
`v·(total − v)·a / (total·b)` a tick (integer arithmetic) until `quorum_reached`; 270 decision ticks. The suite:
- **Double bridge:** with a branch twice as long the short branch's share is 0.5, then above 0.9 by tick 21 and 0.99
  by tick 61; on equal branches it is exactly 0.5 for 100 ticks; from a 20-to-1 head start on the long branch the share
  at tick 51 is 0.36, 0.81 and 0.998 at evaporation rates 0.01, 0.1 and 0.3: evaporation is what frees the colony from
  an early bias.
- **Quorum:** in a colony of 100 from two scouts, quorums of 0.1 to 1 are reached at ticks 6, 9, 11, 14, 19 and 27 (the
  speed side of the speed–accuracy trade-off: a higher quorum decides later; the script has no accuracy to trade); 0.02 at once; 1.5 never; a colony of 500 takes 13 ticks to
  the same 10%.

| Rows (appended) | Class | Count |
|---|---|---|
| `kin::scenario::haldane`, `kin::scenario::alarm_threshold` | B | 36, 96 |
| `contagion::scenario::hatfield` | T | 260 |
| `swarm::scenario::double_bridge`, `swarm::scenario::quorum` | T, B | 120, 270 |

Every row passed on the first run on the four targets.

**M3 is complete:** seven modules (social, contagion, kin, pack, swarm, territory, signals), all 89 of their Rust
tests and four integration tests ported, 14 of 14 benches twinned, bhava's shapes over M3's types (hierarchy,
contagion, cohesion, territory, signals; 692 rows), and the three reference scenarios. The corpus is 141,133 rows.

## 22. foraging (M4 part 1, 2026-12-03)

`src/foraging.cyr`, the f32 tier, with `src/foraging_shared.cyr` (PreyItem's field names). foraging.rs has no
`Default` or `new` literal and no enum. Its f64 twin and suite are generated, and the suite passes.

**Transcribed in foraging.rs's order.** PreyItem's `profitability` is `energy / handling_time`, 0 for a handling time
≤ 0 (a NaN passes that test and gives NaN). `should_pursue` (MacArthur & Pianka 1966) is `profitability > rate`, so a
tie or a NaN declines; `should_leave_patch` (Charnov 1976) is `current <= average`, so a tie leaves and a NaN stays.
`giving_up_density` (Brown 1988) clamps the risk and the metabolic cost to [0, 1], sums them and takes
`(quality · cost) / (1 + cost)`. `vigilance_fraction` takes `(risk · 0.8) · (1 − hunger · 0.6) · (1 / √n)`, clamped:
the group size, a u32 in 1.2.0, is an i64 saturated into u32's range (ADR 002 row 7) and floored at 1 (`max(1)`), and
the square root is correctly rounded (`_jnt_sqrt`, `math::sqrt` in 1.2.0, P9). PreyItem's codec and Debug are the
all-float struct helpers'; its values are read as written (no D11 change).

| Rows (`tests/golden/foraging.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `PreyItem::profitability`: 15 × 15 energies and handling times (NaN, ±inf, −1, ±0, the smallest subnormal, 0.5 to 10³⁰); 100 drawn | B | 325 |
| `should_pursue`: the same items at a third of 12 rates; 150 near ties (the rate at the profitability and a step either side); the tests' and bench's | B | 1,354 |
| `should_leave_patch`: 13 × 13 rates (1 and its neighbours among them) | A | 169 |
| `giving_up_density`: 13 × 13 risks and costs × a third of 9 qualities; 200 drawn | B | 707 |
| `vigilance_fraction`: 13 × 13 risks and hungers × a quarter of 16 group sizes (0 to 2²⁴ + 1, u32's maximum, −1, 2³², 2⁴⁰); 200 drawn; every group of 1 to 100 | B | 976 |
| PreyItem's codec and Debug | A | 19 + 29 + 19 |

Every row passes at 0 ulp on the four targets.

**Tests.** `tests/foraging.tcyr` has 45 assertions: foraging.rs's ten tests and five doc tests as written,
profitability with a negative and a NaN handling time, the diet choice at a tie (120/4 against 30), against the
bench's 25 and against NaN, the patch choice at a tie and with NaN, the density with risk and cost clamped at both ends
(9 · 2/3 = 6) and a NaN quality, vigilance alone (0.8 · 0.8), in a group of 4 (exactly half, 1/√4), with a group of 0
or below counting as 1, 2⁴⁰ as u32's maximum, and its inputs clamped, and PreyItem's codec (the document, both Debug
forms, a short buffer, refused documents, serde's sequence form). The fuzz harness reads every input as a PreyItem (an
item with finite numbers round-trips bit for bit) and runs the density and vigilance on its first 16 bytes (both in
[0, 1] or NaN for any bits and any group).

## 23. landscape (M4 part 2, 2026-12-03)

`src/landscape.cyr`, the f32 tier, with `src/landscape_shared.cyr` (HabitatType, its codec and Debug). landscape.rs
has no `Default` or `new` literal. Its f64 twin and suite are generated, and the suite passes.

**Transcribed in landscape.rs's order.** `perceived_risk` floors the predator density and the refuge distance at 0
with Rust's max, which drops a NaN (so a NaN counts as 0), clamps the cover, and takes
`density · (1 − cover·0.8) + ln_1p(distance) · 0.3`, compressed as `base / (1 + base)` and clamped; `ln_1p` is the
correctly rounded binary32 one (`_jnt_cr_log1pf`, pramana's binary64 log1p narrowed with the midpoint tie-break, ADR
003). `fear_foraging_efficiency` is `(1 − risk·0.8) · (1 + hunger·risk·0.4)`, every input and the result clamped.
`group_dilution` is `activity / sqrt(n)`, its group size, a u32 in 1.2.0, an i64 saturated into u32's range (ADR 002
row 7) and floored at 1, the square root correctly rounded. `net_habitat_value` is `quality − risk·0.8`, both clamped,
negative for a death trap. No D11 change.

| Rows (`tests/golden/landscape.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `perceived_risk`: 12 densities × 11 covers × a third of 14 refuge distances (NaN, ±inf, negative, ±0, the smallest subnormal, 10⁻⁷ to 10³⁰); 300 drawn; the tests' and bench's | C | 920 |
| `fear_foraging_efficiency`, `net_habitat_value`: 16 × 16 values; 100 drawn | B | 356 each |
| `group_dilution`: 15 group sizes (0 to 2²⁴ + 1, u32's maximum, −1, 2³², 2⁴⁰) × 16 activities; every group of 1 to 100 | B | 340 |
| HabitatType's codec and Debug | A | 5 + 19 + 5 |

Every row passes at 0 ulp on the four targets, the logarithm's against MPFR.

**bhava's `stress_from_landscape`.** `(r · r).clamp(0, 1)` of the perceived risk clamped to [0, 1], so background
danger stays mild. bhava documents its input as the landscape's perceived risk, so its rows run alone (35) and fed the
port's `perceived_risk` (`bhava::flow::landscape_stress`, 36). The 71 rows are appended to `bhava.tsv`, the earlier
2,012 unchanged, and bhava's three tests and doc example run in `tests/bhava.tcyr`.

**Tests.** `tests/landscape.tcyr` has 43 assertions: landscape.rs's nine tests and five doc tests as written, perceived
risk exactly 0 with no predators at a refuge and exactly 1/2 for density 1 fully exposed there, a NaN density and a
NaN or negative distance counting as 0, the cover's clamp, the efficiency's clamps, dilution's group of 0 or below
counting as 1, exactly half for four together, 2⁴⁰ as u32's maximum, the value's clamps and −0.8 for a death trap, and
HabitatType's codec. The fuzz harness reads every input as a HabitatType and runs the three numeric functions on its
bits (each in [0, 1] or NaN for any bits and any group).

## 24. gametheory (M4 part 3, 2026-12-03)

`src/gametheory.cyr`, the f32 tier, with `src/gametheory_shared.cyr` (ContestStrategy, its codec and Debug).
gametheory.rs has no `Default` or `new` literal. Its f64 twin and suite are generated, and the suite passes.

**Transcribed in gametheory.rs's order.** `hawk_dove_ess` (Maynard Smith & Price 1973) is 1 when `contest_cost <= 0 ||
resource_value >= contest_cost` (a NaN on either side passes both tests and gives NaN), else `V / C` clamped.
`hawk_dove_payoff` is `(V − C)·0.5` for two hawks, V for a hawk against a dove, 0 for a dove against a hawk and `V·0.5`
for two doves; Rust's two bools are i64s, any nonzero value true. `war_of_attrition_duration` is
`V · min(own, opponent)`, both strengths clamped and Rust's min dropping a NaN (so a NaN strength counts as the
other). `producer_payoff` is `1 − (1 − share)·(n / (n + 1))`, clamped, with n the group size times the scrounger
fraction, floored at 0 by Rust's max (a NaN fraction, which the clamp passes, counts as no scroungers); the group
size, a u32 in 1.2.0, is an i64 saturated into u32's range (ADR 002 row 7) and floored at 1.

**The D11 change** (ADR 002 row 9, as built). 1.2.0's `bourgeois_payoff(is_owner, resource_value, _contest_cost)`
declared a cost it never read; the port's is `jnt_bourgeois_payoff(is_owner, resource_value)`, the owner's value as it
is (a NaN or −0 included) or 0 for an intruder. 1.2.0's two tests and doc example port with the cost left out.

| Rows (`tests/golden/gametheory.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `hawk_dove_ess`: 14 × 14 values and costs (NaN, ±inf, −10, −1, ±0, the smallest subnormal, 0.5 to 10³⁰); 100 drawn costs with the value at, below and above each and one drawn | B | 596 |
| `hawk_dove_payoff`: the four strategy pairs × 14 values × half of 14 costs | B | 392 |
| `bourgeois_payoff`: owner and intruder × 14 values | A | 28 |
| `war_of_attrition_duration`: 14 values × 14 × a third of 14 strengths; 150 drawn | B | 1,065 |
| `producer_payoff`: 14 shares × 13 group sizes (0 to 2²⁴ + 1, u32's maximum, −1, 2³², 2⁴⁰) × a third of 14 fractions; 200 drawn; the tests' and bench's | B | 1,055 |
| ContestStrategy's codec and Debug | A | 3 + 15 + 3 |

Every row passes at 0 ulp on the four targets.

**Tests.** `tests/gametheory.tcyr` has 50 assertions: gametheory.rs's thirteen tests and six doc tests as written (the
bourgeois ones without the cost), the ESS at V = C (all hawks), just below it (9/10), with a negative cost, a NaN value
or cost and a negative value, the payoff's bools as any nonzero value, two hawks at V = C gaining nothing, a NaN value
kept by the owner, the attrition with a NaN strength (Rust's min drops it) and clamped strengths, the producer's group
of 0 counting as 1, one scrounger taking half the remainder, a NaN fraction counting as none, 2⁴⁰ as u32's maximum and
a thousand scroungers, and ContestStrategy's codec. The fuzz harness reads every input as a ContestStrategy and runs
the ESS and the producer's payoff on its bits (each in [0, 1] or NaN for any bits and any group).

## 25. coevolution (M4 part 4, 2026-12-03)

`src/coevolution.cyr`, the f32 tier, with `src/coevolution_shared.cyr` (EcologicalRole and ArmsRaceTrait, their codecs
and Debug, and TraitMatchup's field names). coevolution.rs has no `Default` or `new` literal. Its f64 twin and suite
are generated, and the suite passes.

**Transcribed in coevolution.rs's order.** `TraitMatchup::new` clamps both traits with Rust's clamp (a NaN passes
through); `predator_advantage` and `prey_advantage` are the difference floored at 0 by Rust's max, which drops a NaN,
and take a field written directly as it is. `trait_pressure` clamps its three inputs, then is
`max(opponent − own, 0) · intensity · (1 − own·0.5)`: a NaN own trait or intensity gives NaN (0 times NaN, or NaN
times the rest), a NaN opponent none (max drops the NaN lead). `red_queen_balance` is the difference. `encounter_rate`
(Lotka–Volterra) is 0 when either density is ≤ 0 (a NaN passes that test), else `predator · prey · efficiency`, the
efficiency clamped. `functional_response_type2` (Holling 1959, type II) is 0 when the density or the attack rate is
≤ 0 (a NaN passes), else `a·n / (1 + a·h·n)` with h floored at 0 by Rust's max (a NaN handling time counts as 0); at
an infinite density it is inf / inf, NaN, as in 1.2.0.

**The D11 change** (ADR 002 row 11, as built). 1.2.0's derived reader took any trait; the port's reads all three
fields, then clamps both traits to [0, 1] through `new`, so `1.5` reads as 1 and `-0.0` stays −0 (Rust's clamp keeps
it). TraitMatchup derives no PartialEq in 1.2.0, and its serde_roundtrip test compares the fields.

| Rows (`tests/golden/coevolution.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `TraitMatchup::new`: 15 × 15 traits (NaN, ±inf, −1, ±0, the smallest subnormal, 0.3 to 1, 2), the trait cycling | A | 225 |
| `predator_advantage`, `prey_advantage`: the same pairs as raw states | B | 225 + 225 |
| `trait_pressure`: 15 × 15 × a third of 15 intensities; 150 drawn | B | 1,275 |
| `red_queen_balance`: 13 × 13 rates (NaN, ±inf, −1, ±0, the smallest subnormal, 0.03 to 1, 3·10³⁸) | B | 169 |
| `encounter_rate`: 14 × 14 densities (to 10³⁰ and inf) × a third of 15 efficiencies; 150 drawn | B | 1,130 |
| `functional_response_type2`: 13 densities × 9 attack rates × a third of 10 handling times; Holling's curve at 60 densities from 2⁻⁴ to 2¹⁵·⁷ (a = 0.5, h = 0.2); 150 drawn | B | 600 |
| EcologicalRole's and ArmsRaceTrait's codecs and Debug | A | 4 + 16 + 4, 6 + 20 + 6 |
| TraitMatchup's writer and Debug (19 matchups, NaN and inf among them) and reader (30 documents: field order, the array form, out-of-range and infinite traits clamped, −0, a lowercase or unknown trait, a null or missing field, an unknown field) | A | 19 + 19 + 30 |

Every row passes at 0 ulp on the four targets.

**Tests.** `tests/coevolution.tcyr` has 89 assertions: coevolution.rs's thirteen tests and seven doc tests as written,
the constructor's clamps and its NaN, the advantages with a NaN trait (none either way) and on a raw state, the
reader's clamps, −0, field order, array form and refusal (the matchup untouched), the pressure's clamps, diminishing
return and NaN paths, a negative balance and inf − inf, the encounter rate's clamp, floor and NaN paths, the functional
response's floored handling time, its guards and its NaN at an infinite density, and the codecs and Debug. The fuzz
harness reads every input as an EcologicalRole, an ArmsRaceTrait and a TraitMatchup (a matchup read is in [0, 1],
round-trips, and a refusal leaves it untouched), and runs the pressure (in [0, 1] or NaN), the encounter rate and the
functional response (never negative) on its bits.

## 26. mating (M4 part 5, 2026-12-03)

`src/mating.cyr`, the f32 tier, with `src/mating_shared.cyr` (MatingSystem and CourtshipPhase, their codecs and Debug,
and FitnessTraits' field names). mating.rs has no `Default` or `new` literal. Its f64 twin and suite are generated, and
the suite passes.

**Transcribed in mating.rs's order.** `FitnessTraits::attractiveness` is `display·0.30 + condition·0.25 +
territory·0.20 + genetic·0.15 + vigor·0.10`, each product rounded and the sum taken left to right, then clamped by
Rust's clamp (a NaN passes; the top candidate sums to exactly 1 in both tiers). `mate_acceptance` clamps the threshold,
multiplies it by `1 + ln_1p(competition)·0.15` and clamps that: below it the answer is 0, with no room above it 1, else
`(attractiveness − threshold) / (1 − threshold)`, clamped. The competition, a u32 in 1.2.0, is an i64 saturated into
u32's range (ADR 002 row 7) and converted once (`as f32`, one rounding). `display_cost` is `intensity² ·
(1 + (1 − condition)·0.5)`, both inputs and the result clamped. `selection_pressure` is 1 for a ratio ≤ 0 (a NaN passes
and gives NaN), else `1 + ln_1p(ratio)·0.5`. Both `ln_1p` terms are `_jnt_cr_log1pf` (correctly rounded, the fast path
of §4.9) and `_jnt64_cr_log1p`.

No D11 change. FitnessTraits has public fields and no constructor in 1.2.0, and it is not among ADR 002 row 11's types,
so its reader takes values as written (`1.5` reads as 1.5), as 1.2.0's derived reader did.

| Rows (`tests/golden/mating.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `FitnessTraits::attractiveness`: each field at 15 edges (NaN, ±inf, −1, ±0, the smallest subnormal, 0.1 to 1, 2, 10³⁰) with the others at 0.5; the tests', bench's and doc example's traits; 300 drawn | B | 386 |
| `mate_acceptance`: 14 candidates × 15 thresholds × a third of 12 competitions (0 to 2²⁴ + 1, u32's maximum, −1, 2³², 2⁴⁰); 300 drawn; the threshold one step below, at and above the attractiveness with no competition (15 candidates); the top candidate at a threshold of 1 and 0.99; the tests' and bench's calls | C | 1,196 |
| `display_cost`: 16 × 16 intensities and conditions at their edges; 100 drawn | B | 356 |
| `selection_pressure`: 19 ratios at their edges (to 3·10³⁸ and inf); 160 from 2⁻²⁰ to 2²⁰ in quarter octaves (both of the log1p's paths); 200 drawn | C | 379 |
| MatingSystem's and CourtshipPhase's codecs and Debug | A | 5 + 18 + 5, 6 + 20 + 6 |
| FitnessTraits' writer and Debug (19 trait sets, NaN, ±inf, −0 and a subnormal among them) and reader (29 documents: field order, the array form and a short one, out-of-range and infinite values read as written, a null, a string or a missing field, an unknown field) | A | 19 + 19 + 29 |

Every row passes at 0 ulp on the four targets.

**Tests.** `tests/mating.tcyr` has 74 assertions: mating.rs's twelve tests and six doc tests as written (its
`good_mate()` and `poor_mate()` as helpers), the top candidate's attractiveness of exactly 1, a NaN trait, negative
traits, acceptance at, below and above the threshold, with no room above it, with a zero, negative or NaN threshold, a
NaN candidate, 2⁴⁰ competitors as u32's maximum and a negative count as 0, the display cost's clamps and NaN paths, the
selection pressure's guard at −0 and −1, its NaN, infinity and value at 1 (1 + ln 2 / 2), and the codecs and Debug
(the reader taking values as written). The fuzz harness reads every input as a MatingSystem, a CourtshipPhase and
FitnessTraits (traits read round-trip, a refusal leaves them untouched), and runs the four functions on its bits and
its next word as the competition (the attractiveness, the acceptance and the cost in [0, 1] or NaN, the pressure at
least 1 or NaN).

## 27. genetics (M4 part 6, 2026-12-03)

`src/genetics.cyr`, the f32 tier, with `src/genetics_shared.cyr` (HeritableTrait's and BehavioralGenome's field names)
and the generated `src/genetics_data.cyr` (default_genome's literals). Its f64 twin and suite are generated, and the
suite passes.

**Generated literals.** `BehavioralGenome::default_genome` sets each trait with `HeritableTrait::new(g, h)`, two
literals. `gen.py`'s `ctor_literals` now reads a named constructor (not only `new` and `Default`) and expands a nested
constructor's literals to `<field>_<parameter>`, after checking in the source that the nested `new` stores each
parameter as `<parameter>.clamp(0.0, 1.0)` and that each literal lies in [0, 1], so the stored value is the literal:
`JNT_BEHAVIORAL_GENOME_DEFAULT_GENOME_AGGRESSION_GENOTYPE` and so on, ten of them, with `JNT64_` twins.

**Transcribed in genetics.rs's order.** `HeritableTrait::new` clamps both fields (Rust's clamp, a NaN passing).
`phenotype` clamps the environment, then is `genotype·h + environment·(1 − h)`, clamped; a NaN environment gives NaN
even at h = 1 (NaN · 0). `inherit_trait` is `(a + b)·0.5 + mutation`, clamped. BehavioralGenome holds its five traits
as nested struct fields, consecutive, so a `*JntHeritableTrait` set to the genome and stepped by k reaches trait k
(probed: 8-byte steps over a 40-byte genome). `crossover` gives trait k `new(inherit_trait(a.g, b.g, mutations[k]),
(a.h + b.h)·0.5)`, reading both parents' trait k before writing it, so the offspring may be written over a parent; it
fills `*out` (Rust returns the genome). `genome_fitness` sums the weights left to right from Rust's −0.0 seed (P1),
gives 0 for a total ≤ 0 (a NaN passes, an infinite weight gives inf / inf), then sums `phenotype(e_k)·w_k` from the
same seed and returns the clamped quotient: −0 genotypes in a −0 environment give −0, which a +0 seed would not
(three rows pin it). Each `&[f32; 5]` argument is a pointer to five consecutive values read through `_jnt_at`.

**The D11 change** (ADR 002 row 11, as built). 1.2.0's derived readers took any value; the port's HeritableTrait reader
reads both fields, then clamps them through `new` (`-0.0` stays −0), and BehavioralGenome's reads each of its five
traits through it (an object of traits in any order, or an array of five, each trait an object or an array of two).

| Rows (`tests/golden/genetics.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `HeritableTrait::new`: 15 × 15 values (NaN, ±inf, −1, ±0, the smallest subnormal, 0.1 to 1, 2) | A | 225 |
| `HeritableTrait::phenotype`: 15 × 15 raw states × a third of 15 environments; 200 drawn; the tests' | B | 1,328 |
| `inherit_trait`: 15 × 15 parents × a third of 13 mutations (NaN, ±inf, −1 to 1); 200 drawn; the tests' | B | 1,179 |
| `BehavioralGenome::default_genome`, `BehavioralGenome::default` | A | 1 + 1 |
| `crossover`: the default genome with itself under six mutation sets (NaN and ±inf among them); 100 drawn pairs; 60 pairs of edge values; 40 raw genomes past [0, 1] with the default | B | 206 |
| `genome_fitness`: 5 genomes (the default, −0 genotypes, all 0, all 1, a NaN) × 12 weight sets (all 0, all −0, a negative total, NaN, inf, subnormals, 10³⁰, 3·10³⁸) × half of 8 environments; 200 drawn; 50 of edge values | B | 490 |
| HeritableTrait's writer and Debug (19 traits) and reader (30 documents: field order, the array form and a short one, out-of-range and infinite values clamped, −0, a null, a string or a missing field, an unknown field) | A | 19 + 19 + 30 |
| BehavioralGenome's writer and Debug (8 genomes, NaN, ±inf and −0 among them) and reader (18 documents: mixed object and array traits in any order, arrays of arrays, four traits, out-of-range traits clamped, a missing or mistyped field, a misnamed trait, an unknown field) | A | 8 + 8 + 18 |

Every row passes at 0 ulp on the four targets.

**bhava's genome shape.** `trait_seeds_from_genome` (bhava 2.0.0's `src/compat.rs`, 2.1.0's since 2.0.2, transcribed in
`tests/bhava_compat.cyr` with TraitSeeds and its serde codec): each of four genotypes clamped and mapped to [−1, 1],
then seven seeds, each clamped. 109 rows (bhava's test genomes, the default, each genotype at 12 edges, 40 drawn) and 30
`bhava::flow::offspring_seeds` rows (crossover's child, then its seeds) are appended to `bhava.tsv` (2,222; the earlier
rows unchanged). `tests/bhava.tcyr` runs bhava's four tests, its round trip of TraitSeeds and its doc example.

**Tests.** `tests/genetics.tcyr` has 50 assertions: genetics.rs's eleven tests and five doc tests as written, the
constructor's clamps and NaN, the phenotype on a raw state and with a NaN environment, inheritance's NaN and infinite
mutations and NaN parent, the reader's clamps, −0 and refusal (the trait untouched), the default genome's literals and
Default, crossover of the default with itself, the midparent and mean heritability, crossover written over a parent,
fitness for weights summing to 0, −0 or less, NaN and infinite weights, one weight alone, the −0.0 seed, and both
types' codecs and Debug (the genome's 246-byte document, 344- and 470-byte Debug texts, a short buffer, arrays of
arrays clamped, four traits refused with the genome untouched). The fuzz harness reads every input as a HeritableTrait
and a BehavioralGenome (each read in [0, 1], round-tripping, a refusal leaving it untouched), and runs the phenotype,
inheritance, crossover and fitness on its first 40 bytes (each value in [0, 1] or NaN).

## 28. lifecycle (M4 part 7, 2026-12-03)

`src/lifecycle.cyr`, the f32 tier, with `src/lifecycle_shared.cyr` (LifeStage, its codec and Debug). lifecycle.rs has
no struct and no `Default` or `new` literal. Its f64 twin and suite are generated, and the suite passes.

**Transcribed in lifecycle.rs's order.** `allometric_scale` is 0 for a NaN or non-positive mass (`is_nan() || mass <=
0.0`, so −0 gives +0) and else `constant · powf(mass, exponent)`, the power `_jnt_cr_powf` (correctly rounded,
`_jnt64_cr_pow` in the f64 tier) with IEEE 754's special cases: x^±0 = 1 and 1^y = 1 for every x and y, NaN
included, and (+inf)^y = inf for y > 0 and +0 for y < 0. `basal_metabolic_rate`,
`estimated_lifespan_years` and `heart_rate_bpm` call it at lifecycle.rs's exponents, 0.75, 0.25 and −0.25 (`gen.py`
checks each wrapper's text before the model uses its exponent). No D11 change.

| Rows (`tests/golden/lifecycle.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `allometric_scale`: 19 masses (NaN, ±inf, −1, ±0, the smallest subnormal, 10⁻³⁰ to 3·10³⁸) × 13 exponents (NaN, ±inf, −1, −0.25, ±0, 0.25 to 2) × a third of 11 constants; 300 drawn; the doc example's | C | 1,208 |
| `basal_metabolic_rate`, `estimated_lifespan_years`, `heart_rate_bpm`: 19 masses × half of 11 constants; 101 masses from 2⁻²⁰ to 2³⁰ in half octaves × 3 constants; 150 drawn; the tests' | C | 572 each |
| LifeStage's codec and Debug | A | 6 + 21 + 6 |

Every row passes at 0 ulp on the four targets.

**Tests.** `tests/lifecycle.tcyr` has 38 assertions: lifecycle.rs's six tests and five doc tests as written, the
guard (a NaN, −inf, negative, −0 or +0 mass gives +0), the power's special cases (a mass of 1 for a NaN exponent, an
exponent of 0, an infinite mass up and down, a NaN constant, 0 · inf), exact powers of 16 (8, 2 and ½ times the
constant), and LifeStage's codec. `tests/integration.tcyr` gains `allometric_scaling_consistency`, the sixth and last
of 1.2.0's integration tests (23 assertions in all). The fuzz harness reads every input as a LifeStage and runs
`allometric_scale` on its first 12 bytes (exactly +0 for a NaN or non-positive mass) and each Kleiber law (the same
bits as `allometric_scale` at its exponent).

## 29. The M4 exit, part 1: the contest, Kleiber and handicap scenarios (2026-12-03)

Port plan §6.2's scenarios for gametheory, lifecycle and mating, built as the M3 exit's (§21): each is a script over
the port's functions in a fixed order, its own arithmetic rounded at the tier's precision. gen.py runs it on its models
(the M4-exit helpers), the harness replays it through the port, and the rows are appended to the module's file. The
earlier rows of all three files are unchanged (checked). Each suite asserts the literature's properties in both tiers,
and each property was checked on both tiers' models first. Part 2 brings the foraging group (optimal diet, the
marginal value theorem, giving-up densities and the landscape of fear, Holling's type II).

**The hawk–dove ESS** (Maynard Smith & Price 1973). `gametheory::scenario::hawk_dove`: replicator dynamics on
`hawk_dove_payoff`, p += dt·p·(1 − p)·(w_H − w_D), w the expected payoffs against the population. Rows are frames of
10 steps of 0.1 from nine scripted (V, C, p) and three drawn, 200 steps each. The suite's `hawk_dove_scenario`:
- **Convergence:** from 0.05 and from 0.95 the hawk share reaches `hawk_dove_ess`'s V/C (0.2, 0.4, 0.8 at C = 10)
  within 10⁻⁶ by step 200, from below and above. The worst is 3.6·10⁻⁷ in binary32 and 2.8·10⁻⁸ in binary64.
- **Stability:** w_H − w_D is 0.25 at p = 0.15, exactly 0 at V/C and −0.25 at 0.25, in both tiers: hawks invade
  below the ESS, doves above it.
- **V ≥ C:** the hawks take over (above 0.9999 by step 200).

**The bourgeois ESS** (Maynard Smith & Parker 1976). `gametheory::scenario::bourgeois`: owner and intruder equally
likely, a resident convention (`bourgeois_payoff`) earns V/2 a contest. A hawk mutant meets the convention's moves
(`hawk_dove_payoff`) and earns (V + (V − C)/2)/2; a dove mutant earns V/4. The mixed ESS population's mean is
(V/2)(1 − V/C). There are 60 rows (V × C and drawn). The suite: at C = 10 the convention earns 1, 4, 5 and 6 at V = 2,
8, 10 and 12, against a hawk's −1, 3.5, 5 and 6.5 and a dove's half of the convention's. Neither mutant invades while
V < C; a hawk ties at V = C and invades past it. The mixed ESS population earns 0.8 where the convention earns 1.

**The war of attrition with assessment** (Enquist & Leimar 1983). `gametheory::scenario::attrition`:
`war_of_attrition_duration` between strengths (1 ± d)/2 for d = k/10 (44 rows). The duration is exactly V/2 at d = 0,
falls strictly to 0 at d = 1, and doubles exactly with V: matched contests last longest.

**The producer–scrounger game** (Barnard & Sibly 1981; Vickery, Giraldeau, Templeton & Kramer 1991).
`gametheory::scenario::producer_scrounger`. A producer keeps `producer_payoff`, which is share + (1 − share)/(n + 1)
for n = f·G scroungers. Each scrounger takes an equal part of every find's remainder, (1 − f)·G·(1 − share)/(f·G + 1).
The equilibrium is the first f = k/1000 at which producing pays as well (72 rows: nine shares × eight group sizes).
Equating the two gives Vickery's rule, f* = 1 − share − 1/G. The script reaches it within one step of the grid, where
an exact tie's rounding decides: 800 at share 0.1 and G = 10, 890 at G = 100. Nobody scrounges when 1 − share − 1/G <
0. The fraction falls as the finder's share grows and rises with the group.

**Kleiber's law** (Kleiber 1932) **and a lifetime's heartbeats** (Levine 1997). `lifecycle::scenario::kleiber` covers
masses 2^(k/2) from 2⁻⁶ to 2¹³ kg and six animals (45 rows, class C, all on the correctly rounded `powf`). Each row
gives the basal metabolic rate, the mass-specific rate and `heart_rate_bpm` × `estimated_lifespan_years`. Doubling the
mass multiplies the rate by 2^0.75: within 9.4·10⁻⁸ (1 binary32 ulp) in binary32, exactly in binary64. The
mass-specific rate falls monotonically, from a mouse's 186 per kilogram to an elephant's 8.3. Heartbeats per lifetime,
M^−¼ × M^¼, stay 2,000 within 1.2·10⁻⁴ (2 binary32 ulps) at every size.

**Zahavi's handicap** (Zahavi 1975; Grafen 1990). `mating::scenario::handicap`: a male of condition c, his other
traits 0.5, shows the display k/100 that maximises w × `attractiveness` − `display_cost`, the first of equals (43
rows: eleven conditions at weights 1, 2 and 4, and ten drawn). A display costs a male in poor condition more, so the
best display rises with condition. At w = 4 it runs 0.40, 0.41, 0.43, 0.44, 0.46, 0.48, 0.50, 0.52, 0.55, 0.57 and
0.60 from c = 0 to 1, the same in both tiers, against the exact optimum 0.3·w/(3 − c). The net benefit at the best
display rises with condition too: the display is an honest signal of quality.

| Rows (appended) | Class | Count |
|---|---|---|
| `gametheory::scenario::hawk_dove`, `::bourgeois`, `::attrition`, `::producer_scrounger` | T, B, B, B | 240, 60, 44, 72 |
| `lifecycle::scenario::kleiber` | C | 45 |
| `mating::scenario::handicap` | B | 43 |

Every row passed on the first run on the four targets. The suites gain `hawk_dove_scenario` and `contest_scenarios`
(gametheory, 82 assertions), `kleiber_scenario` (lifecycle, 46) and `handicap_scenario` (mating, 77), each passing in
both tiers.

## 30. The M4 exit, part 2: the foraging scenarios (2026-12-03)

Port plan §6.2's scenarios for foraging, landscape and coevolution, built as part 1's (§29). Every earlier row of the
three files is unchanged (checked). Each property was checked on both tiers' models before the suites assert it.

**Optimal diet** (MacArthur & Pianka 1966; Charnov 1976's prey model). `foraging::scenario::diet`: prey types ranked
by `PreyItem::profitability`, highest first, equal ones in their order. Each is added while `should_pursue` finds it
more profitable than the diet's long-term rate so far, Σλe / (1 + Σλh). The rows hold the diet's size and rate (36
rows): a ladder of the best prey's abundance, an excluded prey's abundance varied, and 25 drawn sets of 2 to 5 types.
The suite's `diet_scenario` uses three prey of profitability 10, 6 and 2:
- **Specialisation:** the diet narrows from all three to the best alone as the best grows common (3, 3, 3, 2, 2, 1, 1
  at encounter rates 0.01 … 5).
- **The zero-one rule:** an excluded prey stays out whether it is met 0.01 or 100 times a unit of search.
- **Optimality:** the diet chosen has the best long-term rate of any ranked prefix.

At an encounter rate of 0.2 the third prey's profitability equals the rate exactly (2 = 2.6/1.3): Charnov's
indifference point. There rounding decides, binary32 taking it in and binary64 not. The row pins binary32's choice,
and the suite asserts only off the tie.

**The marginal value theorem** (Charnov 1976). `foraging::scenario::mvt`: a patch's intake starts at r0 and falls by d
a tick. The forager leaves at the first tick at which `should_leave_patch` finds the marginal rate no better than the
average including travel, G/(τ + t). There are 100 rows (r0 × d × τ, and 20 drawn), every one leaving by tick 75. The
suite's `mvt_scenario`:
- **Travel:** a longer journey keeps the forager longer: at d = 0.1, 4, 6, 8, 11, 15, 20 and 25 ticks for travel
  times 1, 2, 5, 10, 20, 50 and 100.
- **Depletion:** faster depletion sends it sooner, 17, 11 and 7 ticks at d = 0.05, 0.1 and 0.2.
- **Richness:** the patch's richness alone changes nothing; both rates scale with r0.
- **Optimality:** it leaves at the tick that maximises the long-term rate, 11 over the first 200.

**Giving-up densities on the landscape of fear** (Brown 1988; Laundré, Hernández & Altendorf 2001).
`landscape::scenario::fear`: at each place, `perceived_risk` (class C, its `ln_1p`), then `giving_up_density` at that
risk (a metabolic cost of 0.1, a patch quality of 10) and `fear_foraging_efficiency` at a hunger. There are 240 rows:
three predator densities × five covers × eight distances × two hungers. The suite's `fear_scenario`:
- **Distance:** at every cover the forager leaves more food behind the farther it is from refuge; at cover 0, 3.75 at
  the refuge and 4.46 at 100.
- **Cover:** at every distance it leaves less the more cover there is. The giving-up densities map the landscape of
  fear.
- **Hunger:** at the same risk a hungry forager keeps foraging (0.64) where a sated one holds back (0.52).

**Holling's type II** (Holling 1959). `coevolution::scenario::holling`: `functional_response_type2` at the
half-saturation density n½ = 1/(a·h), at a thousand times it and at a thousandth of it (30 rows: five attack rates ×
four handling times, and ten drawn). The suite's `holling_scenario`, for four (a, h):
- **Half-saturation:** the predator takes exactly half its ceiling 1/h at n½, in both tiers.
- **Saturation:** at 1000·n½ it takes 1000/1001 of the ceiling.
- **Low density:** at n½/1000 it takes 1000/1001 of the linear a·n. Both within 10⁻⁶.

| Rows (appended) | Class | Count |
|---|---|---|
| `foraging::scenario::diet`, `foraging::scenario::mvt` | B | 36, 100 |
| `landscape::scenario::fear` | C | 240 |
| `coevolution::scenario::holling` | B | 30 |

Every row passed on the first run on the four targets. The suites gain `diet_scenario` and `mvt_scenario` (foraging,
64 assertions), `fear_scenario` (landscape, 46; the suite now includes the foraging module) and `holling_scenario`
(coevolution, 101), each passing in both tiers.

**M4 is complete.** Its parts:
- **Modules:** seven (foraging, landscape, gametheory, coevolution, mating, genetics, lifecycle), with all 113 of
  their Rust tests and the sixth and last integration test ported, and 20 of 20 benches twinned.
- **bhava:** its landscape and genome shapes (210 rows).
- **Fast paths:** the binary32 log1p's and pow's, proven by probes P13 and P14.
- **Scenarios:** 910 rows over the two parts of the exit.

The corpus is 163,915 rows.

## 31. circadian (M5 part 1, 2026-12-03)

`src/circadian.cyr`, the f32 tier, with `src/circadian_shared.cyr` (ActivityPattern, its codec and Debug, and
CircadianClock's field names) and the generated `src/circadian_data.cyr` (`new`'s 24.0, 0.0 and 0.7). Its f64 twin and
suite are generated, and the suite passes.

**Transcribed in circadian.rs's operation order.**
- **`activity_level`** returns 1 for a cathemeral clock, for a period that is not finite and positive, and for a
  pattern that is no variant (1.2.0's `_` arm). Otherwise it takes phase = TAU·(hour − offset)/period and raw =
  cos(phase − PI) (diurnal), its negation (nocturnal) or −cos(2·phase) (crepuscular), with the cosine correctly
  rounded. It returns (1 − amplitude) + amplitude·(raw + 1)·0.5.
  - TAU and PI are Rust's `core::f32::consts` (in the f64 tier, `core::f64::consts`): the tier's nearest 2π and π,
    written as `f32_from` of their binary64 decimals. Narrowing gives 0x40C90FDB and 0x40490FDB, Rust's binary32
    constants, and the f64 transform turns the same text into Rust's binary64 ones.
- **`drive_modifier`** is the activity, or 1 + (1 − activity)·amplitude for the rest drive (Rust's bool, any nonzero
  value).
- **`zeitgeber_correction`** is 0 for a period that is not finite and positive. Otherwise it takes the light's lead
  over the clock and wraps it once into [−half, half) when it is within a period of that range (the fast path). Past
  that, it applies 1.2.0's full reduction rem_euclid(lead + half, period) − half: Rust's f32 `%` is C's fmod, here the
  exact `_jnt_fmod` (UPSTREAM(L2)), and r + period follows when r is negative. The result is times the clamped rate.
  - Both wraps are transcribed. The reduction rounds twice where the wrap rounds once, so they disagree often:
    probe P2 found 5.9% of the fast path's cases in its mixed sample, and 23.6% of uniform in-range phase pairs
    differ in binary32 (17.7% in binary64).

No D11 change: CircadianClock is not among ADR 002 row 11's types, and its reader takes values as written. An
infinite value (`1e39` reads as +inf, as in serde_json) therefore writes `null`, which no reader takes back: such a
clock does not round-trip, in Rust either.

| Rows (`tests/golden/circadian.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `CircadianClock::new`, each pattern | A | 4 |
| `activity_level`: each pattern's new clock over the day in quarter hours and at 12 edges (NaN, ±inf, −1, ±0, the smallest subnormal, 24, 30, 48, 1000, 10³⁰); raw clocks (12 periods × 5 offsets × 7 amplitudes at their edges); 300 drawn | C | 2,416 |
| `drive_modifier`: each pattern over the day in half hours and the edges, rest and active; 200 drawn | C | 688 |
| `zeitgeber_correction`: 11 periods × 13 phases × a third of 13 (NaN, ±inf, cumulative hours to 10³⁰) at six rates; leads of exactly ±half a period and an ulp either side, ±1, ±1.5, 2.5 and 100 periods at four periods; 400 in-range pairs and 300 cumulative ones; the tests' | B | 1,671 |
| ActivityPattern's and CircadianClock's codecs and Debug (the reader's 29 documents: field order, the array form and a short one, values as written, a negative period, `1e39`, an unknown pattern, a null or missing field, an unknown field) | A | 4 + 16 + 4, 19 + 19 + 29 |

Every row passes at 0 ulp on the four targets.

**bhava's circadian shape.** bhava's `alertness_from_activity` (in `tests/bhava_compat.cyr`) is the smoothstep a·a·(3 −
2·a) of the clamped activity. It gets 36 rows alone and 196 `bhava::flow::circadian_alertness` rows (class C), each a
new clock's activity at every half hour, fed to it. They are appended to `bhava.tsv` (2,454; the earlier rows
unchanged). `tests/bhava.tcyr` runs bhava's two tests and its doc example.

**Tests.** `tests/circadian.tcyr` has 90 assertions:
- circadian.rs's fifteen tests and four doc tests as written;
- the clock and its curve: the defaults; the curve's exact peak (1 at noon) and trough (1 − 0.7 at midnight); the
  diurnal and nocturnal curves summing to 2 − amplitude within 10⁻⁶ all day; the rest drive at midnight (1.49); a NaN
  hour; an amplitude of 0; a pattern that is no variant;
- the zeitgeber: a lead of exactly ±half or ±1.5 periods wraps to −half; cumulative hours wrap exactly (+2, −2, +9);
  NaN and infinite inputs give NaN; the rate clamps; a negative period gives 0;
- the codecs.

The fuzz harness reads every input as an ActivityPattern and a CircadianClock. A clock read with finite numbers
round-trips bit for bit, and a refusal leaves it untouched. On the input's bits, the activity with an amplitude in
[0, 1] stays within [1 − amplitude, 1] up to rounding. The zeitgeber's correction with a finite lead, a positive
period and a rate in [0, 1] stays within half a period, or within the period where halving it rounds (a subnormal
period).

## 32. migration (M5 part 2, 2026-12-03)

`src/migration.cyr`, the f32 tier, with `src/migration_shared.cyr`: MigrationStrategy, Season, MigrationPhase and
NavigationMethod, their codecs and Debug, and `season_from_day`, which takes an integer and returns a Season. Its f64
twin and suite are generated, and the suite passes. migration.rs has no `Default` or `new`, so there is no data file.

**Transcribed in migration.rs's operation order.**
- **The day of the year** is a `u16` in 1.2.0. Here it is an i64 that `_jnt_sat_u16` (src/mathx.cyr, beside
  `_jnt_sat_u32`) saturates into 0–65,535 before anything reads it (ADR 002 row 7, as built). So day −5 answers as
  day 0 and day 2⁴⁰ as day 65,535.
- **The seasonal pulse** is |sin(TAU·day/365)|, with the sine correctly rounded. TAU is Rust's `core::f32::consts::TAU`
  (in the f64 tier, `core::f64::consts::TAU`), written as `f32_from` of its binary64 decimal, as circadian's is. The
  pulse peaks twice a year, at days 91 and 274, and is 0 at the solstices.
- **`migratory_urge`** clamps the food and the temperature to [0, 1] with Rust's clamp (a NaN passes). Then, by
  strategy:
  - sedentary: 0;
  - obligate: pulse·0.8 + 0.2, so exactly 0.2 on day 0 and within 10⁻⁵ of 1 at the passages;
  - facultative: (1 − food)·0.6 + (1 − temperature)·0.4, clamped;
  - partial: pulse·0.4 + ((1 − food)·0.3 + (1 − temperature)·0.3), clamped;
  - nomadic: 1 − food, clamped;
  - NaN for a strategy that is no variant (1.2.0's match is exhaustive; this is the port's rule for an invalid enum
    value).

  One reordering, of pure steps only: the two clamps run after the sedentary and obligate arms, which never read them.
  Every answer keeps its bits (the rows prove it), and the obligate bench goes from 83–84 to 72 ns.
- **`migration_energy_cost`** is 0 for a NaN or non-positive mass (−0 included). Otherwise it is mass^−0.3 (the
  correctly rounded `powf`, whose fast path P14 scanned at −0.3) times 0.4 for a flyer or 1 for a walker (Rust's bool:
  any nonzero value flies), times 1 + headwind·0.5, with the headwind clamped. An infinite mass costs 0 (inf^−0.3) and
  a NaN headwind gives NaN.
- **`season_from_day`** is day % 365 against 1.2.0's bounds: 0–79 Winter, 80–171 Spring, 172–263 Summer, 264–354
  Autumn, 355–364 Winter.

| Rows (`tests/golden/migration.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `migratory_urge`: the obligate and partial strategies every day of the year; the other three each week; 13 edge days (−1, the passages and solstices, 365, 366, 730, 1000, 65,535, 65,536, 2⁴⁰) for each strategy at two conditions; 14 × 14 condition pairs at their edges (NaN, ±inf, −1, ±0, the smallest subnormal, 0.1 to 1, 2) for the three condition strategies; 300 drawn; the tests' | C | 1,914 |
| `migration_energy_cost`: 16 masses (NaN, ±inf, −1, ±0, the smallest subnormal, 10⁻³⁰ to 3·10³⁸) × 9 headwinds at their edges, and a flag of 7; masses 2⁻²⁰ to 2³⁰ by half powers, flying and walking; 200 drawn; the tests' | C | 568 |
| `season_from_day`: every day of the year, then −1, 366, 444, 729, 730, 65,535, 65,536 and 2⁴⁰ | A | 374 |
| The four enums' codecs and Debug (each reader's documents: every name, serde's map form, a lowercase name, a number, a map with a value, null, an array, padding, an unknown name, an empty string) | A | 5 + 5 + 18, 4 + 4 + 16, 5 + 5 + 18, 5 + 5 + 18 |

Every row passes at 0 ulp on the four targets.

**Tests.** `tests/migration.tcyr` has 83 assertions:
- migration.rs's fifteen tests and six doc tests as written;
- the urge: the obligate floor of exactly 0.2; the saturated day; a strategy that is no variant; a NaN food (NaN where
  the food counts, nothing where it does not); conditions below 0 clamping to the full urge; a partial migrant in
  plenty at the solstice (0);
- the cost: 0.4 and 1 for 1 kg; about an eighth for 1,024 kg walking (not asserted exactly: the binary32 power is
  0.1249999925); a headwind of 1 or 2 costing half again; a NaN headwind; an infinite or −0 mass; any nonzero flag;
- every season boundary, a new year, a negative day and 2⁴⁰;
- the codecs and Debug.

The fuzz harness reads every input as each of the four enums. On the input's first 16 bytes, it checks three things:
- the urge on any i64 day, any food and temperature bits and a strategy in 0–7 (three values in eight are no variant)
  stays within [0, 1], and is NaN only for no variant or a NaN condition;
- the cost on any mass and headwind bits is finite and ≥ 0, and is NaN only for a NaN headwind;
- the season of any day is a variant.

## 33. bridge (M5 part 3, 2026-12-03)

`src/bridge.cyr`, the f32 tier. Its f64 twin and suite are generated, and the suite passes. bridge.rs has no enum,
struct, `Default` or `new`, so it has no shared file and no data file.

**Transcribed in bridge.rs's operation order.**
- **`target_to_direction`** is target − position, component by component. Its `[f32; 3]` arguments and answer are
  pointers to three consecutive values (a `var v: f32[3]`), read through `_jnt_at` and written through `_jnt_put`
  (ADR 002 row 4, as built). The answer may be written into either argument, since each component is read before it
  is written.
- **`group_spread_to_arrival_radius`** is 0 for an empty group, else spread·√n, with the square root correctly
  rounded. The size, a `u32` in 1.2.0, saturates into u32's range (ADR 002 row 7) and converts once (`as f32`). An
  empty group's radius is 0 even for a NaN spread.
- **`canopy_to_concealment`**, **`food_to_foraging_weight`** and **`threat_to_alarm_intensity`** clamp with Rust's
  clamp (a NaN passes, −0 stays −0), then take ·0.8, the square and the square.
- **`temperature_to_activity_scale`** is 0 outside −10 to 50 °C, with both cut-offs inclusive (1.2.0's
  `!(-10.0..=50.0).contains(&t)`, so a NaN is outside). Inside, it is exp(−(t − 22)² / ((2·15)·15)), with the
  exponential correctly rounded. It is exactly 1 at 22 °C and symmetric about it wherever t − 22 is exact.
- **`precipitation_to_shelter_urgency`** is +0 for a rate ≤ 0 (−0 included), else rate/25 clamped to [0, 1] (a NaN
  passes).
- **`locomotion_to_footstep_params`** is (0, 0) for a body ≤ 0. Otherwise the stride is body·2, the step rate is
  speed/stride (0 when the stride is not positive, which only a NaN body gives), and the impact is body/2 clamped to
  [0, 1]. Its `(f32, f32)` answer is a `JntFootstepParams { step_rate_hz; impact_force_normalized }` filled through an
  out-pointer (ADR 002 row 5, as built), named after 1.2.0's doc comment.

| Rows (`tests/golden/bridge.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `target_to_direction`: 12 edge values (NaN, ±inf, ±the largest finite, −1, ±0, the smallest subnormal, 0.5, 1, 3) paired across the components; 200 drawn; the test's | B | 345 |
| `group_spread_to_arrival_radius`: 13 spreads at their edges × 13 sizes (−1, 0 to 4, 9, 100, 2²⁴ ± 1, u32's largest and one past, 2⁴⁰); sizes 0 to 64 at 1.5; 200 drawn; the tests' | B | 436 |
| `canopy_to_concealment`, `food_to_foraging_weight`, `threat_to_alarm_intensity`: 17 edges (1 and the binary32 values beside it among them), [0, 1] by 256ths, 100 drawn | B | 374 each |
| `precipitation_to_shelter_urgency`: 15 edges (25 and the values beside it among them), 0 to 30 by eighths, 100 drawn | B | 356 |
| `temperature_to_activity_scale`: 21 edges (−10, 50 and 22 with the binary32 values beside each, −10.1, 50.1, NaN, ±inf, ±0, the smallest subnormals); −12 to 52 °C by eighths; 300 drawn | C | 834 |
| `locomotion_to_footstep_params`: 12 speeds × 16 bodies at their edges (2 and the value above it among them); 200 drawn; the tests' (both outputs) | B | 395 |

Every row passes at 0 ulp on the four targets.

**Tests.** `tests/bridge.tcyr` has 45 assertions:
- bridge.rs's eleven tests as written (it has no doc tests);
- the direction (3, 4, 5), written into its own target too, and inf − inf;
- the radius: 1.5·√9 = 4.5, the saturated size, a NaN spread for no group and for one, one creature's;
- the clamps: canopy's −0, the values at 0.5 and 2, below 0, a NaN;
- the temperature curve's exact peak, its symmetry at ±15 °C (exp(−½)), both cut-offs, NaN and the infinities;
- the rain's −0 (answered +0), 7.5 and 12.5 mm/h, a downpour, a NaN;
- the footsteps' rate and impact at 3 m/s and 1.2 m, a backward speed, a saturating body, −0, a NaN body.

The fuzz harness runs the conversions on the input's first 24 bytes as six words' bits. It checks:
- the direction written into its own target is bit for bit the direction written apart;
- the radius of a finite spread ≥ 0 is at least the spread, and NaN only for a NaN spread;
- the clamped conversions and the rain's urgency stay within [0, 1], or are NaN for a NaN input;
- the temperature curve stays within [0, 1] and is never NaN;
- a footstep of a body ≤ 0 or NaN has rate 0, and its impact stays within [0, 1], or is NaN for a NaN body.

## 34. The M5 exit: the rhythm and migration scenarios (2026-12-03)

Port plan §6.2's scenarios for M5's modules, built as M3's and M4's exits were (§21, §29): scripts over the port's
functions in a fixed order, their own arithmetic rounded at the tier's precision, pinned as rows appended to each
module's file. Every earlier row of the two files is unchanged: the committed generator's rows are a prefix of the new
ones. Each property was checked on both tiers' models before the suites assert it.

**The daily activity waveform** (Aschoff 1966; Daan & Aschoff 1975). `circadian::scenario::waveform` (class C):
- **The script:** a clock's `activity_level` at every minute of its period (hour k/60). It reports the series' peaks
  and troughs on the cycle and the first of each, then its mean (a sum from +0 over the count), its highest and its
  lowest value.
  - A peak rises from its predecessor and is not below its successor. A trough falls from its predecessor and is not
    above its successor. So a flat run counts once and a constant series has neither.
- **The rows (36):** each pattern at amplitudes 0.7, 0.3 and 1, on Earth's day, with its peak two hours later, and
  on a 30-hour planet.
- **The suite's `waveform_scenario`, at an amplitude of 0.7:**
  - a diurnal clock peaks once, at noon (minute 720), and bottoms at midnight; a nocturnal one the reverse;
  - a crepuscular one peaks twice, at dawn and dusk (360 and 1080), with troughs at midnight and noon;
  - a cathemeral one is flat at 1;
  - an offset of 2 h moves the peak to 840;
  - on a 30-hour day the diurnal peak is at hour 15, and the crepuscular ones at 7.5 and 22.5;
  - each curve spans [0.3, 1] with mean 0.65, 1 − amplitude/2, within 10⁻⁵.

**Entrainment to a light cycle** (Aschoff 1965; Pittendrigh & Daan 1976). `circadian::scenario::entrainment`
(class T), `entrainment_day` and `entrainment_range` (class B):
- **The script:** a clock with free-running period τ meets the light each day at its own phase φ.
  `zeitgeber_correction` pulls φ toward the light's phase (hour 6), then a day of free run moves φ at the next dawn
  by 24 − τ. φ is never reduced, so the correction's full wrap carries a clock that slips.
- **The theory:** the clock entrains when the drift is within the correction's reach, |24 − τ| ≤ rate·τ/2. It settles
  where the two cancel, at φ* = light + (24 − τ)/rate, the phase angle of entrainment. Past that range it keeps
  slipping.
- **The rows:**
  - 672 class T rows, ten days each: τ of 23 to 28 h at rates 0.05 to 0.3, from the light's phase and from nine hours
    past it, for 120 days;
  - four single days at rate 0.5;
  - for each of four rates, the first tenth-hour periods, longer and shorter, that fail to entrain within 365 days
    (the last day's move above 0.001 h).
- **The suite's `entrainment_scenario`:**
  - **Behind the light:** a 25-hour clock at rate 0.2 settles five hours behind the light (φ* = 1, within 10⁻⁴) from
    either start.
  - **Ahead of it:** a 23.5-hour clock at 0.1 settles five hours ahead (11).
  - **Halving:** a 24-hour clock halves its lead each day at rate 0.5: 4, 5, 5.5 and 5.75, exactly.
  - **Slipping:** a 28-hour clock at 0.1 slips more than a cycle every 60 days.
  - **The range:** the first failing periods bracket 24/(1 − rate/2) and 24/(1 + rate/2) at each rate. These are 24.7
    and 23.4 h at 0.05, 25.3 and 22.8 at 0.1, 26.7 and 21.8 at 0.2, and 28.3 and 20.8 at 0.3.

**The two-peak migration** (Gwinner 1977, 1996; Berthold 1996). `migration::scenario::two_peak` (class C):
- **The script:** `migratory_urge` on each day of a year (0 to 364). It reports the series' peaks and troughs as
  above, the first two peak days and the first trough's, the year's mean, and the mean in each season of
  `season_from_day`.
- **The rows (15):** each strategy in middling, plentiful and poor conditions.
- **The suite's `two_peak_scenario`:**
  - **Obligate:** the urge (its Zugunruhe) peaks twice, on days 91 and 274 (the spring and autumn passages), and
    bottoms at the solstices (two troughs, the first on day 0). Its spring and autumn means exceed its summer and
    winter means. Its year's mean is 0.2 + 0.8·(2/π), |sin|'s mean, within 10⁻⁴, and the conditions don't change it.
  - **Partial:** in plenty it keeps the two peaks at 0.4 of the pulse (mean 0.4·(2/π)); in poor conditions its peaks
    stay on the same days.
  - **Facultative, nomadic and sedentary:** the urges follow no calendar: no peak, no trough, and the same mean in
    every season.

| Rows (appended) | Class | Count |
|---|---|---|
| `circadian::scenario::waveform` | C | 36 |
| `circadian::scenario::entrainment` | T | 672 |
| `circadian::scenario::entrainment_day`, `circadian::scenario::entrainment_range` | B | 4, 4 |
| `migration::scenario::two_peak` | C | 15 |

Every row passed on the first run on the four targets. The suites gain the scenarios in both tiers: circadian 118
assertions, migration 106. Their series buffers are allocated (`alloc`) at run time: a 14,400-byte static buffer drew
the compiler's large-static-data warning, and `cyrius test` must be warning-free.

**M5 is complete.**
- **Modules:** three (circadian, migration, bridge), with all 51 of their Rust tests (41 unit, 10 doc) ported and 8
  of 8 benches twinned.
- **bhava:** its alertness shape (232 rows).
- **Fast paths:** the binary32 sin's and cos's, proven by probe P15. Every binary32 transcendental now has one.
- **Scenarios:** 731 rows.

The corpus is 176,200 rows.

## 35. soorat, part 1: SwarmField (M6 part 1, 2026-12-03)

`src/soorat.cyr`, the f32 tier: `SwarmField` and `from_agents`, the first of the module's three parts. Its f64 twin and
suite are generated, and the suite passes. Part 2 brings the four other structures and their elements, part 3 the
JSON and Debug of all nine.

**The one allocating module** (D8, ADR 002 row 6, as built):
- **The record:** `JntSwarmField { density; velocity; dimensions_x; dimensions_z; cell_size; max_density }` lives in
  the caller's storage. `density` and `velocity` are freelist buffers (`fl_calloc`) of nx·nz values and as many
  (vx, vz) pairs. They are sized by `sizeof(f32)`, which the f64 transform turns into `sizeof(f64)`.
- **Allocation:** a failed allocation answers Err(`JNT_ERR_OUT_OF_MEMORY`) with `*out` untouched and nothing kept,
  never an abort.
- **Drop and reads:** `jnt_swarm_field_drop` frees both buffers and leaves the empty field. `jnt_swarm_field_cells`,
  `jnt_swarm_field_density_at` and `jnt_swarm_field_velocity_at` read the field, answering NaN past it where Rust's
  indexing would panic. `jnt_swarm_field_eq` is the derived `PartialEq`, with float equality.
- **Arguments:** each list is (pointer, count) over pairs, and each bound a pointer to two values (row 4).

**Transcribed in soorat.rs's operation order.**
- **`axis_cells`:** the extent hi − lo must be finite and not negative (−0 passes). The cell count is
  ⌈extent/cell⌉, refused past `MAX_CELLS` (compared as an f32), and Rust's saturating `as usize` with a floor of one
  cell.
- **The empty field:** answered for a cell size that is not finite and positive, a refused axis, or a product over
  `MAX_CELLS`.
- **Binning:** each agent paired by index (the longer list's extra entries ignored) has its offsets divided by the
  cell size. It is kept only when both are ≥ 0, which rejects NaN, then binned by `as usize`, where +inf saturates
  and fails the bound. A negative subnormal offset rounds to −0, which passes ≥ 0 and lands in cell 0, as in Rust.
- **Each cell:** its density counts `+= 1.0`, and its velocity sums are divided by the density.
- **`max_density`:** folds `f32::max` from 0.
  - One reordering, of pure steps only: the fold visits occupied cells alone. An empty cell's +0 leaves a maximum
    seeded with +0 as it is, and a density is never NaN or negative, so every answer keeps its bits. The bench gains
    14 µs.

| Rows (`tests/golden/soorat.tsv`, the f32 tier) | Class | Count |
|---|---|---|
| `SwarmField::from_agents`: the Rust tests' and doc example's inputs (18); 11 cell sizes (NaN, ±inf, −1, ±0, the smallest subnormal, 0.5, 2, 3, the largest finite) × 10 bounds (inverted, NaN, −inf, zero-extent, −0 extent, an infinite or overflowing extent, the largest finite); 20 agents at every edge of a 5 × 5 grid (the minimum, −0, a negative subnormal, each boundary, just inside, on and past the maximum, NaN, ±inf, ±the largest finite), together and one at a time with and without a companion; extra positions and extra velocities; 400 agents in one cell and over four; the cap (2048 × 2048 exactly, a 2049th row or column, one axis of exactly `MAX_CELLS` cells, one past it on either axis, 4096 × 4096, a cell just under 1 m); 150 drawn | B | 331 |

Each row's outputs are the dimensions, the cell size, `max_density`, the occupied cells' count, a flag that every
other cell is +0 in density and velocity (the dispatcher checks every cell, `MAX_CELLS` grids included), then each
occupied cell's index, density and mean velocity. Every row passes at 0 ulp on the four targets.

**Tests.** `tests/soorat.tcyr` has 51 assertions:
- soorat.rs's nine SwarmField tests and `from_agents`'s doc example as written (the other six tests port with parts 2
  and 3, and the ledger lists them);
- the accessors' NaN past the field; the drop (twice, and of an empty field); an agent at a negative subnormal
  landing in cell 0 (the tier's own smallest subnormal, found by halving); the cap reached from either axis alone;
- the derived equality: a NaN velocity makes a field unequal to itself;
- 10,000 build-and-drop cycles of a 4 × 4 field: each build takes the blocks the last drop returned, and the
  freelist's arena and the bump heap stay put.

**Fuzz.** `from_agents` runs on the input's first 20 bytes as bounds and cell size, and the rest as up to 32 agents. A
grid of more than 65,536 cells by its extents is skipped; the cap is the rows' and the suite's. The build is always Ok.
A built field has whole-number densities summing to at most the agents, `max_density` the highest of them, and every
empty cell's velocity +0; the drop leaves the empty field. About 1,400 of the 50,000 inputs build a non-empty field.

**P5** gains the module's checks (§4.3): the full field, one past the cap, and 10,000 cycles with no arena, heap or
address-space growth.

**Surface.** soorat has 4 of its 47 public items (`struct SwarmField`, its `PartialEq`, `MAX_CELLS`, `from_agents`).
The other 43 are listed for parts 2 and 3. The test ledger has 357 of 363 tests ported, and 6 at a later part.

## 36. soorat, part 2: the four other structures (M6 part 2, 2026-12-03)

`src/soorat.cyr` gains AgentField of AgentViz, TerritoryMap of TerritoryRegion, MigrationPath, and SocialGraph of
SocialNode and SocialEdge, with `src/soorat_shared.cyr` (precision-free: the owned texts and buffer growth, shared by
both tiers). Their f64 twins and the suite are generated, and the suite passes. ADR 002 row 6 records the forms as
built.

**The Cyrius forms.** 1.2.0 builds these as struct literals over `vec![…]` and `String::from(…)`, and gives them no
methods; the derives are their whole API.
- **Elements:** `jnt_agent_viz_new`, `jnt_territory_region_new`, `jnt_social_node_new` and `jnt_social_edge_new` stand
  in for the literals. Each copies its texts into freelist blocks of its own. The bytes are kept as given (any bytes,
  as Rust's `String` holds only UTF-8): a writer will read them as `String::from_utf8_lossy` does, as for `JantuError`.
  - The node and edge ids, u32s in 1.2.0, saturate into u32's range (row 7). The region's owner is a u64's word
    (row 8).
- **Containers:** each starts empty with `_new`.
  - It grows by `_reserve` and `_push`. Pushing a text-owning element is a move, as `Vec::push` is: the moved-from
    record keeps no text, so its drop frees nothing.
  - The path's two lists grow on their own (`_push_waypoint`, `_push_timestamp`), and may differ in length as in
    1.2.0.
  - `_len` / `_at` (the path's and graph's counts and readers) read them, answering 0 or NaN past the end.
  - Each Vec is a block of records behind a typed pointer field (`agents: *JntAgentViz`), so indexing steps by the
    record. A raw address assigned to a typed pointer local draws Cyrius's "assigning non-pointer to typed pointer"
    warning; a typed field does not.
  - Growth doubles the capacity, at least 4, and copies a word at a time (the stdlib's `memcpy` goes a byte at a time).
    A capacity past 2⁶² bytes is out of memory, never a wrap.
- **Drops:** each `_drop` frees what its type owns and leaves the empty structure, or the element with no text. A
  repeated drop frees nothing.
- **Equality:** each `_eq` is the derived `PartialEq`: floats as floats (a NaN unequal, −0 equal to +0), texts byte
  for byte, lists by length and then in order.

| Rows (appended to `tests/golden/soorat.tsv`) | Class | Count |
|---|---|---|
| `AgentViz::eq` over 10 agents (equal ones, −0 against +0 in the heading, a NaN position, another state, an empty one, UTF-8 and bytes that are not UTF-8, a speed an ulp up, a NaN alertness), every ordered pair | A | 100 |
| `AgentField::eq` over 6 lists (empty, one, two in either order, a NaN agent, a repeat) | A | 36 |
| `TerritoryRegion::eq` over 8 (owners 0, 7 and u64::MAX's word, a NaN radius, ±0 centers, a strength an ulp up) | A | 64 |
| `TerritoryMap::eq` over 5 lists | A | 25 |
| `MigrationPath::eq` over 7 (another label, fewer timestamps than waypoints, a NaN waypoint, an empty path, −0) | A | 49 |
| `SocialNode::eq` over 7 (ids 2⁴⁰ and u32::MAX equal after saturation, −1 and 0 equal, a NaN rank, an empty role) | A | 49 |
| `SocialEdge::eq` over 6 (2³³ saturating to u32::MAX, a NaN strength, another relation) | A | 36 |
| `SocialGraph::eq` over 5 (no edges, nodes in another order, a NaN node) | A | 25 |

Each value is built in the dispatcher through the module's own constructors and pushes, compared, and dropped. All
384 rows passed on the first run on the four targets.

**Tests.** `tests/soorat.tcyr` reaches 91 assertions in both tiers:
- **The Rust tests:** soorat.rs's four structure tests as written (`agent_field_manual`, `territory_map_manual`,
  `migration_path_manual`, `social_graph_manual`).
- **Texts:** a state is the agent's own copy, unchanged when the caller's bytes change.
- **Moves:** a push leaves the moved-from agent with no text, and the field's copy reads back.
- **Growth:** 1,000 pushes grow past every reserve and read back in order, and ten pushes into a reserve of ten don't
  regrow.
- **Reads past the end:** 0 or NaN.
- **Ids and owners:** ids saturate both ways, and the owner keeps u64::MAX's word.
- **Paths:** the two lists keep their own lengths.
- **Drops:** each leaves the empty structure, and repeats free nothing.
- **Soak:** 10,000 build-and-drop cycles of a graph and a path, with no arena growth.
- **Equality in both tiers:** −0 and +0, a NaN, another text, length or order, and a saturated id. The golden rows
  run the f32 tier only, so this group is what enters the f64 twins' `_eq` (coverage, 540 of 543 functions); the
  graph's node and edge reads.

**Fuzz.** An agent, a node and an edge are built from the input's bytes as texts and its first words' bits as
numbers, and a path from its words. Each element equals itself unless a number is NaN, a pushed agent moves and equals
its rebuilt twin, ids land in u32's range, lengths and reads agree, and each drop leaves the empty structure.

**Bench** (Cyrius only; 1.2.0 has none for these): an AgentField of 1,000 agents built, each pushed in, and dropped,
153 µs. That is about 153 ns an agent: its text's block, the record's move and the free.

**Surface.** soorat has 20 of its 47 public items. The 27 left are the nine types' Serialize, Deserialize and Debug,
for part 3. The test ledger has 361 of 363 tests ported; the two left are the JSON's.

## 37. soorat, part 3: JSON and Debug (M6 part 3, 2026-12-03)

All nine soorat types gain serde_json's text, serde's read and Rust's derived Debug, byte-identical (ADR 004; ADR 002
row 6, as built): `jnt_<type>_to_json(sb, p)`, `jnt_<type>_from_json(text, n, out): Result` and
`jnt_<type>_debug(sb, p, alt, depth)`. The field lists are in `src/soorat_shared.cyr`, and gen.py checks them
against the spec's struct declarations. Their f64 twins and the suite are generated, and the suite passes.

**Writers.** src/json.cyr's and src/debug.cyr's helpers, nested by depth through Rust's PadAdapter layout.
- A text writes as `String::from_utf8_lossy` reads its bytes (U+FFFD for each ill-formed part). A non-finite float
  writes `null`, which no reader takes back, as in 1.2.0.
- The owner and the dimensions write unsigned, and the dimensions as a `[usize; 2]`.
- A Vec of records writes each record's own text, and a Vec of fixed arrays each array's.

**Readers.** serde's derive rules (src/json.cyr's header): an object by field name, unknown members skipped, or an
array of exactly the fields. A Vec must be a JSON array, a fixed array an array of exactly its length, a text a JSON
string in UTF-8, an id a u32's integer, and the owner and the dimensions a u64's.
- A reader builds its value with blocks of its own, as `_new` and `_push` do. It answers 1 read, 0 refused or −1 out
  of memory; `from_json` turns those into Ok or Err(`JNT_ERR_DESERIALIZE`) / Err(`JNT_ERR_OUT_OF_MEMORY`).
- On a refusal it frees what it built: `*out` stays untouched and nothing is kept.
- **SwarmField's lengths.** 1.2.0's derive checks no agreement between `dimensions`, `density` and `velocity` (all
  public), so `JntSwarmField` gains `density_len` and `velocity_len`. A field read from JSON holds what its document
  holds. `jnt_swarm_field_cells` is Rust's `density.len()`, and `jnt_swarm_field_velocity_len` its `velocity.len()`;
  `from_agents` sets both to nx·nz.

| Rows (appended to `tests/golden/soorat.tsv`) | Class | Count |
|---|---|---|
| `to_json` of every type: the equality rows' values, and 6 more agents (texts over every JSON and Debug escaping branch, bytes that are not UTF-8, ±inf, the smallest subnormal), 3 nodes, 3 edges, a region (an infinite radius, owner 2⁶³), 7 SwarmFields (from_agents's, an empty one with a NaN cell size, one built raw with dimensions disagreeing with its lists, u64::MAX's dimensions) | A | 74 |
| `debug`, the same values, `{:?}` and `{:#?}` each | A | 74 |
| `from_json`: every finite value's own text, and 61 hand-written documents (sequence forms, members reordered, unknown members, a repeated key, missing fields, wrong types, `null` floats, arrays of the wrong length, ids past u32 or negative or `1e3`, owner u64::MAX and one past it, `1e39`, escapes and a surrogate pair, inconsistent SwarmFields) | A | 106 |

The previous rows are unchanged: the committed generator's rows are a prefix of the new ones. All 254 rows passed on
the first run on the four targets.

**Tests.** `tests/soorat.tcyr` reaches 123 assertions in both tiers:
- soorat.rs's last two tests as written, `agent_field_serializes` and `serde_roundtrip_all_soorat_types`, so all
  fifteen of its tests and its doc example now run;
- a refusal leaves `*out` as it was;
- a cut text answers its whole length;
- `null` for an infinity, and its refusal on read;
- U+FFFD for bytes that are not UTF-8;
- both Debug forms of every type (the f64 twins' writers run only here);
- ids and the owner at their ranges' ends;
- an inconsistent SwarmField read and round-tripped;
- 10,000 reads and drops with no arena growth.

**Fuzz.** Each soorat reader runs on the input as a document. A value read writes back to a text that reads to an
equal value, unless a NaN makes it unequal to itself. Debug texts are whole, a refusal leaves `*out` untouched, and
SwarmField's only refusal is Deserialize. Five seeds give the readers documents of each kind.

**Dead-code elimination** (D5). `scripts/dce_check.py`, in the gates and CI, builds two consumers of
`dist/jantu.cyr` with the compiler's listing of what it drops:
- one that calls `jnt_hamiltons_rule` alone drops all 99 functions of `src/soorat.cyr` and `src/soorat_shared.cyr`;
- one that builds and drops a SwarmField keeps the four it calls, so the check sees live code.

**Bench** (Cyrius only): an AgentField of 100 agents written as JSON (about 9 KiB) and read back, 1.0 ms. That is
about 10 µs an agent; most of it is the tree's parse and the floats' reads.

**M6 is complete.** soorat has all 47 of its public items, and the surface diff is at zero across the crate. All 15
of its tests and its doc example are ported, so the test ledger stands at 363 of 363, every Rust test. 1 of 1 bench
is twinned. Its rows number 969: 331 from_agents, 384 equality, 254 codec. The corpus is 177,169 rows.

## 38. The examples (M7 part 1, 2026-12-03)

1.2.0's four examples port as `docs/examples/<name>.cyr`: `basic`, `breeding`, `ecosystem` and `social_group`, each
built on the `[lib]` bundle (`dist/jantu.cyr`) as a consumer builds. Each makes the same calls in the same order and
prints the same text.

**The reference.** `gen.py` writes each example's output, `docs/examples/<name>.expected` (125 lines in all), from the
same calls on its models at the f32 tier: every operation rounded to binary32, the transcendentals correctly rounded
by MPFR. It formats them as core::fmt does:
- `{:.p}`: the binary32's exact value, rounded half to even at p decimals (Python's `f` format of the same value);
- `{}`: the shortest round-trip digits (`rustsrc.display_float`);
- `{:?}` of a unit enum: the variant's name;
- `{:w}`: right-aligned for a number, left-aligned for a str.

Two guards protect it. `EXAMPLE_SHA256` pins the text of each `rust-old/examples/<name>.rs` the models were written
from, and every literal passes D9: none double-rounds through binary64. `gen.py --check` keeps the files current.

**The comparison.** `scripts/examples.sh`, in the gates and CI, builds each example with no warning line of its own,
runs it, and compares its output with the `.expected` byte for byte. All four were identical on the first run.

**The formatter.** `docs/examples/show.cyr` writes the text. Its `fixed` is `{:w.p}` of an f32: x = m · 2^e exactly,
so x · 10^p is the quotient of m · 10^p by 2^−e, rounded half to even on the remainder. No bignum is needed for
|x| · 10^p below 2^62. A one-off check against Python's exact `f` format agreed on 3,240 values, with 0 differences:
exact ties k/2^n (n ≤ 11), f32s drawn at exponents −40 to 30, and edges, at 0 to 6 decimals.

**The stdlib's `fmt_float_buf`** is not Rust's `{:.N}` (L13; sharira's open issue). The examples print 85 values with
a precision: 6 at `{:.0}`, 19 at `{:.1}`, 45 at `{:.2}` and 15 at `{:.3}`. At 0 decimals the stdlib writes a point
and rounds every exact k + 0.5 down to k: 1.5 prints `1.0`, where Rust prints `2`. That is 500 of the 1,000 values
k + 0.5 for k in [0, 1000). At 1 or more decimals its ties come out right (0.125 → `0.12`, 0.25 → `0.2`).
`docs/development/issues/` drafts jantu's addendum with these numbers. jantu's library code never formats with a
precision; only the examples do.

**Bookkeeping.** `rust_test_ledger.py` lists each example with its port and expected output, and fails if either is
missing: 4 of 4.

## 39. Class F (1): 1.2.0's glibc bits, modelled (M7 part 3, 2026-12-03)

`scripts/oracle/libm_model.py` regenerates the golden corpus and the examples' output with gen.py's f32 models calling
the host glibc's `expf`, `log1pf`, `sinf`, `cosf` and `powf` through ctypes. Those are the five functions 1.2.0's
`std` build calls (`rust-old/src/math.rs`). Each row is then compared with the reference row. ADR 005's class F (1)
report holds the tables and every differing row. On glibc 2.44 against MPFR 4.2.2:
- **glibc's misroundings**, over the distinct arguments the generation calls: `expf` 3 of 12,161, `log1pf` 0 of 1,270,
  `sinf` 14 of 803, `cosf` 120 of 7,377 and `powf` 9 of 2,436. Each is 1 ulp, and 11 of P3's 32 midpoint arguments
  are among them.
- **Rows that differ:** 33 of 177,169. That is 22 of the primitives' own rows (math 11, midpoints 11) and 11 behaviour
  rows: `migratory_urge` 7, `migration_energy_cost`, `allometric_scale`, `detection_probability` and
  `activity_level`. The worst is 2 ulp, the `activity_level` row, where the cosine near −0.64 is added to 1 and its
  ulp doubles.
- **No flips and no downstream rows:** no integer, enum, boolean, error or text output differs, no float changes
  zero-ness or sign, and no row's inputs carry a difference forward. The four examples print the same text.
- **Misroundings that reach no row:** 100 of the 120 `cosf` misroundings are the circadian waveform scenario's
  per-minute samples, which reach rows only through counts, sums and extremes; the two `expf` ones met in `stress`
  change no row.

**How the model was checked:**
- The first pass counted 1,126 rows that differed only in a NaN's payload or sign: glibc returns a NaN argument
  quieted, with its payload and sign (`expf` of 0x7f800001 is 0x7fc00001), and the model returns one fixed NaN. The
  harness treats every NaN as equal, so the script does too.
- gen.py's midpoint list checks its outputs against MPFR, and under glibc that check fails by design; the script
  builds that module without the check.
- The trace of the 2-ulp row, the attribution of the `cosf` misroundings to the waveform samples, and every
  misrounding's size (1 ulp) were each checked once with a throwaway script.

The gates run the script as a measured step: a difference never fails the run, a broken script does. It is not in CI,
whose glibc differs.

## 40. 2.0.1 part 2: jantu's soorat module repaired (2026-12-03)

The P(-1) audit (`docs/development/audit-2.0.1.md`) found two memory-safety bugs in `src/soorat.cyr`, neither reachable
in Rust, and four hardening gaps. All six are fixed, with no golden row changed.

- **Aliased push (S1).** In 2.0.0 a push reserved before reading its argument. If the argument was the container's
  own element and the push grew the block, it read freed memory: the probe saw two elements owning one text, and a
  large block faulted. A push now finds an argument inside the container by address, copies that record before the
  container grows, and clears the text at the argument's index. Rust's borrow checker rules the call out, so the port
  defines it as `mem::replace` and then `push` would.
- **Clone (S2).** 1.2.0 derives `Clone` on all nine soorat types. 2.0.0 had no `_clone`, and assignment shares a
  record's blocks. `jnt_<type>_clone` deep-copies the eight types that own blocks. 65 class A rows check each clone
  bit for bit after its source's drop: NaN payloads, −0, texts that are not UTF-8, ids saturated, and SwarmFields
  whose dimensions disagree with their lists.
- **Limits (S3, S4).** A reserve past 2⁶² items, where `len + n` would wrap, and a text past 2⁶² bytes, where the
  stdlib allocator's size wraps in poison mode, are refused as out of memory.
- **Readers (S5).** They check every push.

**Cost.** The push's range test is inline, and the copy runs only for an aliased argument. A pinned, interleaved
timing of 2.0.0's push against the new one put it at about 2% of a 1,000-agent build, on a host at load average
28–48. Part 3 re-timed it on a quiet host at 3% (4.7 ns a push), most of it bookkeeping on every call. The aliased
case moved into a helper of its own (`_jnt_agent_field_push_own` and the graph's two). An ordinary push is now
2.0.0's code behind one range test, at 152.7 µs a build against 152.0–152.6, within the noise (§41).

## 41. 2.0.1 part 3: the text layer repaired (2026-12-04)

- **The midpoint read is linear (J1).** An f64 that is exactly a binary32 midpoint sends the f32 reader to the
  number's decimal text. 2.0.0 found the text with a tree walk and a text scan from byte 0 on every read, so a hostile
  document of midpoints read in quadratic time: 16,000 of them in 15.2 s. A text past 512 bytes now builds, on its
  first midpoint, a sorted index from number node to token, searched in O(log n). The same document reads in 25 ms.
  The index is freed at close. Short texts keep the scan, which is cheaper there. No row changed.
- **Texts compare as Strings (J4).** `jnt_error_eq` and soorat's `_eq` compare the Strings `from_utf8_lossy` makes,
  which is what the writers write and what Rust's derived `PartialEq` compares. The model's `so_teq` does the same.
  The 196 appended rows are the only ones the change touches.
- **Logging installs once across threads (J3)**, by a compare-and-swap. A scratch race (eight threads, 300 rounds)
  separated 2.0.0's flag, which failed in 300 of 300 rounds, from the new one, which failed in none.
- **Guards and docs (J2, J5–J7):** a negative count is refused by the float-array readers. The environment read and
  its cache are documented. Two comments are corrected.

## 42. 2.0.1 part 4: math and modules (2026-12-04)

- **`n as f32` past 2⁵³ (X1).** 2.0.0's `_jnt_of_int` converted through binary64, which rounds once below 2⁵³ and
  twice above it: 2⁵⁴ + 2³⁰ + 1 gave 0x5A800000 where one rounding gives 0x5A800001. The helper now keeps a 32-bit
  magnitude with a sticky bit, exact in binary64, and narrows once. 8,014 integers matched an exact rounding, and 170
  appended rows pin the conversion past 2⁵³ in both tiers. The math rows' model `R(float(n))`, which double-rounds
  there too, was right only because every earlier row stayed in u32's range. The new rows use MPFR's one rounding of
  the decimal text.
- **The fixed NaN (M6).** `0/0` gives 0xFFC00000 on x86_64 and 0x7FC00000 on aarch64. The rows compare any NaN as
  equal, so neither the corpus nor the cross-target check could see it. `_jnt_nan()` is Rust's `f32::NAN` everywhere,
  and the suites now check the bits in both tiers.
- **Speed (X2, M1, S7)**, each bit-identical: `expf` where it saturates, `update_priority`, and `from_agents`' stores.
  The record's 2.0.1 section has the interleaved timings.
- **Corpus:** 177,600 rows.

## 43. 2.0.2: kimiya and pramana 2.0.2, bhava 2.1.0's call shapes (2026-12-08–09)

A patch for bhava's Cyrius port, which pins jantu under its `instinct` feature. No library result changes but a
signaling NaN in the internal binary64 primitives; bhava's call shapes move from bhava 2.0.0 to 2.1.0. The re-vendor
waited for pramana 2.0.2's tag (`1b34d37`), so that pramana's text is fixed at its source rather than patched here.

**kimiya 2.0.2** (tag `2.0.2`, `a4e70e2`; its CHANGELOG's Migration and `docs/architecture/001-vendored-mathx.md`)
**and pramana 2.0.2** (tag `2.0.2`, `1b34d37`), whose `log1p` is written on kimiya's ln core, so the two tags move
together.
`scripts/vendor_crmath.py` gathers the `const` items of kimiya's `src/mathx_data.cyr` with its `var`s and copies each
line byte for byte, renaming only the name, and refuses a table line that is not kimiya's. The six tables jantu reads
(`EXP_T`, `EXP_ACC`, `LN_T`, `LN_ACC`, `SC_T`, `TWOPI`: 46,792 B) become `const` string literals, read without `&`;
the 33 scalars stay `var`s. jantu's own four reads drop the `&` (`_jnt_expf_fast`, `_jnt_log1pf_fast`,
`_jnt_powf_fast`, `_jnt_sincosf_fast`). pramana's `_pmn_log1p_td`, vendored as `_jnt_pmn_log1p_td`, is fixed at its
source in pramana 2.0.2; the script copies pramana's text as it is, and it differs from 2.0.1's copy only in those six
reads and `_pmn_log1p_special`'s NaN branch. kimiya's and pramana's other change is in their NaN branches: each
returns `x + x` (or `x + y`), so a signaling NaN comes back quiet.

Static data, on cyrius 6.7.18: a program that includes `dist/jantu.cyr` and nothing else, with jantu's stdlib
leaves, against the same program without the bundle.

| Target | Without jantu | With 2.0.1 | With 2.0.2 | jantu's share |
|---|---|---|---|---|
| x86_64 ELF, `.bss` | 18,064 B | 68,192 B | 21,376 B | 50,128 → 3,312 B |
| aarch64 ELF, `.bss` | 17,912 B | 68,008 B | 21,216 B | 50,096 → 3,304 B |
| x86_64 PE, `.rdata` (holds both) | 381,936 B | 435,213 B | 435,195 B | the file is 1,628,672 B in both |

The bytes move to `.rodata` (+46,798 B on ELF: the six literals and their terminators), which the compiler does not
count against its 131,072 B advisory, and identical literals are stored once. A probe built on the bundle and kimiya
2.0.2's own `src/mathx_data.cyr` found every one of jantu's six table names at the address of kimiya's (6 of 6); the
program's `.rodata` grew by only kimiya's four other tables (6,556 B: 6,552 and their terminators). So bhava's renamed copy, from the same kimiya
tag, shares the bytes with jantu's.

Bit-identity, by a probe that hashes 400,000 results of each binary32 function (`_jnt_cr_expf`, `_log1pf`, `_sinf`,
`_cosf`, `_powf`; random bit patterns, NaNs and infinities included) and of each binary64 one (`_jnt64_cr_exp`,
`_log1p`, `_sin`, `_cos`, `_pow`), plus eight specials (two signaling and two quiet NaNs, ±0, ±∞), built on 2.0.1's
bundle and on 2.0.2's:
- the binary32 functions give the same bits, NaN payloads included: widening an f32 argument (`f32_to`) quiets a
  signaling NaN before the binary64 primitive sees it, as it did in 2.0.1;
- the binary64 `exp`, `log1p`, `sin`, `cos` and `pow` give the same NaN-blind hash. Only a signaling NaN argument
  differs: 0x7FF0000000000001 now gives 0x7FF8000000000001, its payload and sign kept;
- the output is the same on x86_64 ELF, aarch64 (qemu) and x86_64 PE (wine), for both bundles.

No golden row and no workaround depended on the old NaN: the rows compare any NaN as equal, the f32 tier's NaN bits
were already quiet, and probe P1 only classifies bit patterns. `scripts/oracle/cr_verify.py` checks the vendored
primitives against MPFR on the three targets in the gates.

**bhava 2.1.0's call shapes** (tag `2.1.0`, `de03300`; its Rust is bhava's `rust-old/src/compat.rs`, read as text).
2.1.0 replaces 18 of 2.0.0's `.clamp(lo, hi)` calls with `clamp_or(x, lo, hi, nan_default)` (its `src/types.rs`), which
gives the default for a NaN where `f32::clamp` passed it on; it re-clamps `dominance_from_rank`'s rank (default 0.5)
and drops `stress_from_landscape`'s outer clamp, which an `r` in [0, 1] never needed. `tests/bhava_compat.cyr` and
`gen.py`'s models now transcribe 2.1.0, with `_bh_clamp_or` / `bh_clamp_or` (15 call sites; one axis helper serves
the genome's four). The defaults: 0 everywhere but `trust_from_cohesion`, `dominance_from_rank` and the genome axes
(0.5) and `reactivity_from_habituation` (1).

| `bhava.tsv` against 2.0.1's | Rows |
|---|---|
| a NaN output now the neutral value: `load_from_stress` 132, `mood_from_signal` 44, `reactivity_from_habituation` 21, `actr_seed_from_memory` 21, `energy_drain_from_drives` 12, `instinct_layer_score` 10, `mood_shift_from_instinct` 9, `mood_from_contagion` 4, `trait_seeds_from_genome` 4, and `trust_from_cohesion`, `flow::group_trust`, `mood_from_territorial`, `stress_from_landscape`, `alertness_from_activity` 1 each | 262 changed |
| any other output | 0 changed |
| `dominance_from_rank` over ranks written to the field unclamped (NaN, a negative NaN, ±∞, −3, −1, −2⁻¹⁴⁹, 1.5, the next binary32 above 1, 2, 5), after its other rows | 11 appended |

`bhava.tsv` is 2,465 rows and the corpus 177,611, every other file unchanged (`gen.py --check`: one digest, then 0
differences). `tests/bhava.tcyr` ports 2.1.0's two new tests, `dominance_from_rank_clamped_and_nan_safe` and
`bridges_map_nan_to_neutral` (104 assertions, from 92). jantu's JSON reader and constructor clamp a rank already (as
1.2.0's `Deserialize` goes through `new`), so the test's re-clamp is a no-op on jantu's side; the appended rows give
it ranks the constructor never made.

One difference of jantu's own stays, for bhava's ADR to record: with a NaN priority, Rust 1.2.0's `dominant_instinct`
picks by input order, and jantu demotes the NaN (ADR 002 row 10). So 2.1.0's `instinct_layer_score` over
[0.5, NaN] is 0 in Rust and 0.5 here; the rows hold jantu's value.

**Gates:** `scripts/gates.sh` exits 0 in 914 s: 177,611 rows ok on x86_64 ELF, `--bounds`, PE and aarch64 with one
summary line, `cr_verify.py` correctly rounded and identical on the three targets, and probes P0–P15 unchanged.

## 44. 2.2.0: cyrius 6.7.24, and the stand-ins given back (2026-12-24)

The pin goes from cyrius 6.7.18 to 6.7.24. The releases between them shipped most of what jantu had asked for (port plan
§10), so the vendored code and the workarounds go, and jantu calls the stdlib. Each step was compared with 2.1.0, built
by cyrius 6.7.18, before the old code was removed.

| What went | What does the work now | Compared with 2.1.0 |
|---|---|---|
| kimiya's and pramana's binary64 primitives (`src/crmath.cyr`, `src/crmath_data.cyr`) | ganita's `ganita_f64_exp_cr`, `_log1p_cr`, `_sin_cr`, `_cos_cr` and `_pow_cr` | about 10⁶ arguments per function, special values included: 0 differ |
| the narrowing with its midpoint tie-break, the fast paths' fallback | ganita's `ganita_f32_*_cr` | see the table below: 0 differ but a signaling NaN in `pow` |
| the transcribed `fmod` (`_jnt_fmod_core`) | `lib/math.cyr`'s `f64_fmod` and `f32_fmod` | 3,000,000 random triples on x86_64 ELF and on aarch64: 0 differ |
| selah's float printer (`src/fmtf.cyr`) | `lib/float_text.cyr` | P7's 12,425 binary32 values in three forms and 15,597 binary64 values in two: 0 differ from Rust's text |
| the JSON pre-pass, the number index, the decimal comparison at a midpoint, the exponent rewrite, the size guard | bayan's own refusals, its options to keep repeated keys and numbers out of range, and `f32_parse_n` on the number's text | 10⁶ random documents (below) |

**The corpus is unchanged.** The 270,379 golden rows have 2.1.0's digests, and every row is at 0 ulp. The models changed
in one place only: a document that repeats a key in a member the reader skips is now read, as serde_json reads it, so
`json_xcheck.py` maps four of its rows to bayan's gaps, from five (a lone surrogate escape, and three that nest past 128
containers).

**The binary32 functions.** The fast paths stay, with their tables: ganita's binary32 functions take 1.8 to 2.6 times
as long (benchmarks, "2.2.0"). `src/crf32_data.cyr` now holds the three tables (powers of two, reciprocals with their
logarithms, sines with cosines), each entry rounded once from its exact value by `gen.py`, where 2.1.0 read kimiya's.
P12 ran again over all 2³² arguments of `expf`: 4,294,967,296 compared with `ganita_f32_exp_cr`, 0 differ, 2,237,528,074
answered by the fast path, 2,038 passed on, the largest error 165 ulps, as in §4.8. The other functions were compared
with 2.1.0's own, built into one program under other names:

| Function | Binary32 arguments compared | Differ |
|---|---|---:|
| `log1pf` | all 4,294,967,296 | 0 |
| `sinf`, `cosf` | all 2,466,250,752 with \|x\| < 2²⁰, the fast path's range, and every 17th of the 2³² | 0 |
| `powf` at y = 0.75, 0.25, −0.25, −0.3, 0.5 and 2 | every 17th of the 2³² bases, 252,645,136 for each y | 0 |

2.1.0's functions were proved against their exact path over every argument, `powf` at these six exponents (§4.9 to
§4.11), so what was compared here carries that proof over. P13 to P15's own full scans, which compare the fast paths
with ganita, were not run again; their samples are in the gates.

The 32 midpoints (P3) come out right, and `cr_verify.py --quick` finds every result of the ten ganita functions
correctly rounded and identical on x86_64 ELF, aarch64 and PE. It can no longer force their accurate paths, which are
not jantu's to call.

**Three answers changed with the stdlib's own rules:**
- The f32 tier's `pow(1, x)` and `pow(x, 0)` with a signaling NaN x are that NaN, quiet, as the f64 tier's already were
  and as glibc's are; they were 1. A quiet NaN still gives 1. One public call can show it: `jnt_allometric_scale` at a
  mass of 1 with a signaling NaN exponent.
- A `{:?}` of a text follows Unicode 18.0.0, the stdlib's tables since cyrius 6.7.23, where 2.1.0 followed 17.0.0.
  jantu's own extract (Grapheme_Extend outside Mn and Me) moves with it, from 49 ranges to 52.
- The stdlib's `f64_min` and `f64_max` ignore a NaN in either slot since 6.7.21. The library never called them; the
  harness's shadow lines go from 45 differing rows each to none.

**JSON.** 10⁶ random documents (numbers at every bound the readers know, escapes, bytes that are not UTF-8, repeated
keys, nesting, and texts that are not JSON) were read by 2.1.0 and by 2.2.0, each answer written out. 765,389 are read by both
with the same tree, 218,623 are refused by both, and 15,988 are read only by 2.2.0. All of those repeat a key in an
object no struct reader asks for; a struct still refuses a repeated field, as serde does. bayan checks that strings are
UTF-8 everywhere, and serde_json only where it reads one, so a text that is not UTF-8 is parsed from a marked copy
(`_jnt_json_mark`), in which the readers can still tell. P7's four bold cells of §4.4 are bayan's own answers now:

| Document | bayan 1.11.1 | bayan 1.11.7 (cyrius 6.7.24) |
|---|---|---|
| `[9223372036854775808]`, `[18446744073709551615]` | refused the document | an unsigned node with the value |
| a raw control byte in a string | read it | refuses |
| `[1e400]` | read +inf | refuses; with `JSON_OPT_KEEP_OUT_OF_RANGE`, which jantu asks for, +inf, which its readers refuse and a skipped member passes |
| `[-0]` | read integer 0 | −0.0 |

The document-size guard refused any text past 512 MiB. A document may now be up to 2 GiB − 1 bytes (bayan keeps a
number's place in 32 bits), and an array past the stdlib's bound on a vec (2²⁸ elements) is `JNT_ERR_OUT_OF_MEMORY`.

**Mutants.** The JSON layer was changed in 47 ways, one at a time, and `tests/json.tcyr` run on each: 45 are caught.
The other two cannot be told from the original: bayan refuses a negative length as jantu's own test for it does, and a
failed arena of 0 bytes gives the same error.

**Static data** (§43's method: a program that includes `dist/jantu.cyr` and nothing else, against the same program
without it):

| Target, `.bss` | Without | With 2.1.0 (6.7.18) | Without | With 2.2.0 (6.7.24) | jantu's share |
|---|---:|---:|---:|---:|---|
| x86_64 ELF | 18,064 B | 21,376 B | 3,224 B | 5,104 B | 3,312 → 1,880 B |
| aarch64 ELF | 17,912 B | 21,216 B | 3,128 B | 5,008 B | 3,304 → 1,880 B |

That program's file goes from 469,856 B to 20,912 B on x86_64 and from 1,682,032 B to 1,049,000 B on aarch64. Most of
that is the compiler, which leaves more unreached code out.

**Probes.** P0's facts were rewritten for what 6.7.24 answers (an f32 beside an f64 literal computes in binary32, an f32
stored into an f64 is widened, a decimal literal rounds once, and `: f32` returns, `const` f32 and `f32` type arguments
compile). P1's output is 6.7.18's but for five values: `f64_max(1, NaN)`, `f64_min(1, NaN)` and `f64_max(−inf, NaN)`
give the number; `1.0000000596046448` as an f32 is `0x3f800001`; `var y: f64 = 0.1f` is `0x3fb99999a0000000`. A
bare-metal build (P10) now names `lib/ganita.cyr`, which brings `lib/math.cyr`; the vendored copies needed no leaf.

**Gates.** Every step of `scripts/gates.sh` passes at 6.7.24: 270,379 rows ok on x86_64 ELF, `--bounds`, PE and aarch64,
the probes on all three targets, coverage 615 of 615 functions, `cyrius audit`.

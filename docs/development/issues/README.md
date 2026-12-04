# Issues — jantu

jantu's issues folder, as every project in the ecosystem keeps one. It holds what jantu raises in other repositories,
drafted here in the target repository's own format for the maintainer to file. jantu's own issues are added here in
the same format.

## Drafted from the M0 probes (2026-12-02), not yet filed

Each draft names its target file in its first line. Every stand-in a draft mentions is an `UPSTREAM(Ln)` row in the
port plan's conversion ledger (§10).

Addenda to issues or proposals that are already open:

| Draft | Target | What it adds | Ledger |
|---|---|---|---|
| [correctly rounded tier](2026-11-09-correctly-rounded-exp-sin-cos-hypot.addendum.md) | ganita `docs/development/issues/2026-11-09-correctly-rounded-exp-sin-cos-hypot.md` | the binary32 tier at exp, log1p, sin, cos and pow: 32 midpoint arguments in an exhaustive scan, 18 of which plain narrowing misrounds (P3); the costs (P9) | L1 |
| [exact fmod](2026-12-02-exact-f64-fmod-and-rem-euclid.addendum.md) | cyrius `docs/development/proposals/2026-12-02-exact-f64-fmod-and-rem-euclid.md` | a second consumer, at binary32 too; 10⁶ pairs per precision exact on three targets; a one-wrap fast path is not replaceable by `rem_euclid` (5.9% of cases differ) (P2) | L2 |
| [Rust float surface](2026-11-11-f64-min-max-drop-nan-only-as-first-operand.addendum.md) | cyrius `docs/development/issues/2026-11-11-f64-min-max-drop-nan-only-as-first-operand.md` | the same surface at f32; 118 min / max / clamp calls; the shadow-row counts | L3 |
| [f32 returns and consts](2026-11-15-f32-returns-consts-and-f16.addendum.md) | cyrius `docs/development/issues/2026-11-15-f32-returns-consts-and-f16.md` | 56 of 118 public functions return f32 (bits in an `i64` until then); 10 f32 constants (P0) | L6 |
| [inline](2026-11-11-inline-refuses-small-numeric-helpers.addendum.md) | cyrius `docs/development/issues/2026-11-11-inline-refuses-small-numeric-helpers.md` | the NaN-semantic clamps stay calls: 3 and 8 ns each (P9); at M4, all four helpers refused, a branch-free max and min taken but no net gain, and the clamps written in place halving `trait_pressure` (25 → 14–15 ns) and `crossover` (146 → 64 ns) | — |
| [bayan u64](2026-11-09-json-integer-above-i64-max-refuses-the-document.addendum.md) | bayan `docs/development/issues/2026-11-09-json-integer-above-i64-max-refuses-the-document.md` | `owner_id` at 2⁶³ and u64::MAX refuses the document (P7) | L7 |
| [bayan −0](2026-11-11-json-integer-negative-zero-loses-its-sign.addendum.md) | bayan `docs/development/issues/2026-11-11-json-integer-negative-zero-loses-its-sign.md` | `-0` reads as integer 0 (P7) | L7 |
| [bayan control bytes](2026-11-11-json-strings-accept-raw-control-bytes-and-invalid-utf8.addendum.md) | bayan `docs/development/issues/2026-11-11-json-strings-accept-raw-control-bytes-and-invalid-utf8.md` | a raw line feed reads; escapes and surrogates read correctly (P7) | L7 |
| [bayan 1e400](2026-11-12-json-number-past-f64-range-reads-as-infinity-with-no-error.addendum.md) | bayan `docs/development/issues/2026-11-12-json-number-past-f64-range-reads-as-infinity-with-no-error.md` | `1e400` reads as +inf (P7) | L7 |

New issues:

| Draft | Target | What it asks | Ledger |
|---|---|---|---|
| [no WASM target](2026-12-02-no-wasm-target.md) | cyrius `docs/development/issues/` | a `wasm32` target; 1.2.0's CI built `wasm32-unknown-unknown` | L4 |
| [f32 generics](2026-12-02-generics-refuse-f32-type-argument.md) | **filed 2026-12-02** as cyrius `docs/development/issues/2026-12-02-generics-refuse-f32-type-argument.md`, with sharira's section; do not file again | `f32` as a type argument, which would retire `gen_f64.py` (P0, P11) | L5 |

## Drafted at M1 part 1 (2026-12-02), not yet filed

| Draft | Target | What it adds | Ledger |
|---|---|---|---|
| [unicode Grapheme_Extend](2026-12-02-unicode-has-no-grapheme-extend.addendum.md) | cyrius `docs/development/issues/2026-12-02-unicode-has-no-grapheme-extend.md` (mastishk's draft, to be filed first) | a second user of the property, through `JantuError`'s Debug and soorat's String fields; the category lookup at ~0.9 µs a char | L8 |

## Drafted at M1 part 3 (2026-12-02), not yet filed

| Draft | Target | What it adds | Ledger |
|---|---|---|---|
| [no f32 decimal parse](2026-11-12-no-f32-decimal-parse.addendum.md) | cyrius `docs/development/issues/2026-11-12-no-f32-decimal-parse.md` (and bayan's companion, `2026-11-12-json-tree-number-keeps-no-source-text.md`) | a second user, after pravash: every f32 field of 1.x's 53 serde types; 9,071 read rows against MPFR, 1,570 of them on and beside 157 binary32 midpoints; the midpoint step's cost | L10 |

## Drafted at M1 part 4 (2026-12-02), not yet filed

| Draft | Target | What it adds | Ledger |
|---|---|---|---|
| [derived Debug and shortest digits](2026-11-13-derive-debug-and-shortest-float-digits.addendum.md) | cyrius `docs/development/issues/2026-11-13-derive-debug-and-shortest-float-digits.md` | 53 derives in two tiers; the f64 Debug form the vendored printer lacked; 25,342 rows, and the models against rustc's recorded text | L12 |

## Drafted at M7 part 1 (2026-12-03), not yet filed

| Draft | Target | What it adds | Ledger |
|---|---|---|---|
| [fixed-precision printer](2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision.addendum.md) | cyrius `docs/development/issues/2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision.md` (sharira's, open) | a wrong value at 0 decimals (every exact k + 0.5 rounds down: 1.5 → `1.0`, 500 of 1,000 k + 0.5 values), against the issue's "no value is wrong"; the examples' 85 precision placeholders; the f32 stand-in checked on 3,240 values | L13 |

## Checked and not drafted

- **An array of structs cannot be subscripted** (`a[i].f`, P4). This is by design: the compiler's error names the
  workaround (`use &a + i * sizeof(T)`), and CLAUDE.md records it.
- **A bare-metal build does not resolve `[deps] stdlib`, and `lib/alloc.cyr` has no kernel arm** (P10). A kernel
  supplies its own heap and I/O. jantu's math and behaviour functions need neither, and ADR 002 row 15 records which
  modules do.
- **bayan's unicode tables warn, in an x86_64 kernel build, that their initializers run after the program** (P10).
  This is cyrius's archived kernel-global-init issue. jantu's readers are not kernel-bound.
- **`vec` keeps its outgrown buffer and aborts** (rasayan's addendum). soorat's grids use the freelist (D8), and P5
  shows 10⁴ build-and-drop cycles with no growth. The JSON readers carry pramana's document-size guard against the
  abort (ledger L11, M1 part 3), which adds nothing new to the issue.
- **The f64 parse cuts an exponent past six digits** (cyrius `2026-11-17-f64-parse-drops-exponent-digits-past-six`,
  pramana's). The JSON pre-pass carries pramana's rewrite (ledger L9, M1 part 3); jantu has no new case to add.

# Issues — jantu

jantu's issues folder, as every project in the ecosystem keeps one. It holds what jantu raises in other repositories,
drafted here in the target repository's own format for the maintainer to file. jantu's own issues are added here in
the same format. A closed one moves to [`archived/`](archived/), with what closed it and in which version under its
first line.

Each draft names its target file in its first line. Ledger numbers are the rows of the port plan's conversion ledger
(§10).

## Open

| Draft | Target | What it asks | Ledger |
|---|---|---|---|
| [no WASM target](2026-12-02-no-wasm-target.md) | cyrius `docs/development/issues/` | a `wasm32` target; 1.2.0's CI built `wasm32-unknown-unknown` | L4 |
| [unicode Grapheme_Extend](2026-12-02-unicode-has-no-grapheme-extend.addendum.md) | cyrius `docs/development/issues/2026-12-02-unicode-has-no-grapheme-extend.md` (mastishk's draft, to be filed first) | the property in `lib/unicode`, for `JantuError`'s Debug and soorat's String fields; `src/ucd.cyr` stands in | L8 |

## Closed in 2.2.0 (2026-12-24)

Each was drafted between 2026-12-02 and 2026-12-03, from the port's probes and milestones. cyrius 6.7.19 to 6.7.23
answered them, and jantu's stand-ins are gone except where the file says why one stays.

| Draft | Ledger | Cleared by |
|---|---|---|
| [correctly rounded tier](archived/2026-11-09-correctly-rounded-exp-sin-cos-hypot.addendum.md) | L1 | cyrius 6.7.19 (ganita 1.5.0) |
| [exact fmod](archived/2026-12-02-exact-f64-fmod-and-rem-euclid.addendum.md) | L2 | cyrius 6.7.21 |
| [Rust float surface](archived/2026-11-11-f64-min-max-drop-nan-only-as-first-operand.addendum.md) | L3 | cyrius 6.7.21 |
| [f32 generics](archived/2026-12-02-generics-refuse-f32-type-argument.md) | L5 | cyrius 6.7.21 |
| [f32 returns and consts](archived/2026-11-15-f32-returns-consts-and-f16.addendum.md) | L6 | cyrius 6.7.23 |
| [bayan u64](archived/2026-11-09-json-integer-above-i64-max-refuses-the-document.addendum.md) | L7 | cyrius 6.7.19 (bayan 1.11.2) |
| [bayan −0](archived/2026-11-11-json-integer-negative-zero-loses-its-sign.addendum.md) | L7 | cyrius 6.7.19 (bayan 1.11.2) |
| [bayan control bytes](archived/2026-11-11-json-strings-accept-raw-control-bytes-and-invalid-utf8.addendum.md) | L7 | cyrius 6.7.19 (bayan 1.11.2) |
| [bayan 1e400](archived/2026-11-12-json-number-past-f64-range-reads-as-infinity-with-no-error.addendum.md) | L7 | cyrius 6.7.19 (bayan 1.11.3) |
| [no f32 decimal parse](archived/2026-11-12-no-f32-decimal-parse.addendum.md) | L10 | cyrius 6.7.23 |
| [derived Debug and shortest digits](archived/2026-11-13-derive-debug-and-shortest-float-digits.addendum.md) | L12 | cyrius 6.7.23 |
| [fixed-precision printer](archived/2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision.addendum.md) | L13 | cyrius 6.7.23 |
| [inline](archived/2026-11-11-inline-refuses-small-numeric-helpers.addendum.md) | — | cyrius 6.7.23 |

## Checked and not drafted

- **An array of structs cannot be subscripted** (`a[i].f`, P4). This is by design: the compiler's error names the
  workaround (`use &a + i * sizeof(T)`), and CLAUDE.md records it.
- **A bare-metal build does not resolve `[deps] stdlib`, and `lib/alloc.cyr` has no kernel arm** (P10). A kernel
  supplies its own heap and I/O. jantu's math and behaviour functions need neither, and ADR 002 row 15 records which
  modules do. Since 2.2.0 the math needs `lib/ganita.cyr`, which such a build includes by name.
- **bayan's unicode tables warn, in an x86_64 kernel build, that their initializers run after the program** (P10).
  This is cyrius's archived kernel-global-init issue. jantu's readers are not kernel-bound.
- **`vec` kept its outgrown buffer and aborted** (rasayan's addendum, ledger L11). cyrius 6.7.21 cleared it: an array
  past the bound on a vec now fails the read with `JNT_ERR_OUT_OF_MEMORY`, and the document-size guard is gone.
- **The f64 parse cut an exponent past six digits** (pramana's issue, ledger L9). cyrius 6.7.20 cleared it, and the
  rewrite of such numbers is gone.

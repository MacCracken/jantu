# scripts/oracle — jantu's reference: golden rows, generated data, and their checks

The reference is **accuracy** (ADR 001), at each precision tier's own precision (D1, ADR 005): each golden value is its
function evaluated with every operation and every transcendental correctly rounded (MPFR), in binary32 for the f32
tier (`g:` tokens) and binary64 for the f64 tier (`f:` tokens), in the operation order of jantu 1.2.0's source.
`rust-old/` is the **functional spec**: these tools read it as text and run no Rust. The parity harness
(`tests/parity.tcyr`) replays every row against the Cyrius port, the second implementation. Python 3 (stdlib only) and
MPFR (`libmpfr.so.6`, through ctypes).

```sh
python3 -I -B scripts/oracle/gen.py --write .        # write tests/golden/ (never committed) and the generated files
python3 -I -B scripts/oracle/gen.py --check .        # regenerate in memory: golden digests and generated files agree
python3 -I -B scripts/oracle/gen.py --digests .      # rewrite digests.txt, after a reviewed change only
python3 -I -B scripts/oracle/mpfr_ref.py             # the MPFR binding's self-checks
python3 -I -B scripts/oracle/mpfr_ref.py --check .   # every class-C row against MPFR, at its precision
python3 -I -B scripts/vendor_crmath.py . --check     # src/crmath*.cyr against kimiya's and pramana's 2.0.1 tags
python3 -I -B scripts/gen_f64.py . --check           # src/f64/ is the transform of the f32 tier
python3 -I -B scripts/gen_f64.py . --self-test       # the transform on its sample module
python3 -I -B scripts/oracle/cr_verify.py --quick --targets elf,aarch64,pe   # the vendored primitives against MPFR
python3 -I -B scripts/probes/p3_midpoints.py --check # f32_midpoints.tsv against MPFR (--scan rewrites it: minutes)
```

| File | What it is |
|---|---|
| `golden.py` | Format 1: the token codec and the file writer. mastishk's (rasayan 2.0.1's), with the binary32 `g:` token and Rust's f32 Debug text for its notes |
| `mpfr_ref.py` | The MPFR binding: correctly rounded `exp`, `log`, `log1p`, `sin`, `cos` and `pow` in binary64 and binary32; the self-checks; `--check` |
| `ucd/` | Committed Unicode extracts (its README): Grapheme_Extend 17.0.0, for the text model and `src/ucd.cyr` |
| `rustsrc.py` | The spec's readers, from mastishk's: `const` items evaluated per tier (D9: rustc's literal rounding, through `mpfr_set_str`), the module paths (including `integration/`), and every float literal for D9's double-rounding check |
| `gen.py` | The generator: each module's input vectors, accurate outputs in both tiers, and generated files |
| `digests.txt` | One sha256 per golden file (D2): `--check` requires the corpus to match it, on any host |
| `cr_verify.py` | mastishk's verifier: the vendored binary64 primitives (and their accurate paths) against MPFR, on up to three targets, with a tamper self-test |
| `f32_midpoints.tsv` | Every binary32 argument at which `crf32`'s narrowing needs its tie-break (P3's exhaustive scan; committed, written by `scripts/probes/p3_midpoints.py --scan`): the `midpoints` module's input |

## Format 1

One row per call: `fn <TAB> class <TAB> inputs <TAB> outputs <TAB> note`.
- **Inputs and outputs** are space-separated typed tokens, or `-` when empty:
  - `g:<8 hex>` is an f32's bits (the f32 tier);
  - `f:<16 hex>` is an f64's bits (the f64 tier);
  - `i:<decimal>` is an integer;
  - `s:<pct>` is percent-encoded text;
  - `e:<Enum>.<Variant>` is an enum value;
  - `n:` is None;
  - `E:<Variant>` is an error;
  - `v:<len>` is a sequence.
- **The note** is for people; the harness ignores it.
- **Classes** follow port plan §6.1, in the ulps of the output's own precision:
  - A: exact;
  - B: arithmetic, ≤ 2 ulp, expected 0;
  - C: transcendental, 0 ulp;
  - D: iterative;
  - T: trajectory;
  - F: functional, measured, never gated.

## What's generated (M0 parts 2c and 3, M1)

| Output | Rows / lines | What it is |
|---|---|---|
| `tests/golden/constants.tsv` | 17 | Every scalar const of the spec's library code, class A: the 8 relatedness values once per tier (`const`: binary32, `const64`: binary64) and `SwarmField::MAX_CELLS` once (an integer). `gen.py` proves the coverage of all 9 `const` / `static` items |
| `tests/golden/math.tsv` | 13,430 | Each Rust float method the library calls (port plan §8.1), in both tiers (`f32::…`, `f64::…`): `abs`, `neg`, `is_finite`, `is_nan`, `min`, `max`, `clamp` (every literal bound pair of the spec's `.clamp` calls), `clamp01`, `ceil`, `as_usize`, `from_int`, `rem` (A); `sqrt` (B); `exp`, `ln_1p`, `sin`, `cos`, `powf` (C, MPFR). Special values, jantu's ranges and seeded draws (xorshift64*) |
| `tests/golden/midpoints.tsv` | 32 | P3's list (`f32_midpoints.tsv`), class C: `exp`, `ln_1p`, `sin`, `cos` and `powf` at every binary32 argument whose correctly rounded binary64 result is a binary32 midpoint, each re-checked against MPFR as it is written |
| `tests/golden/error.tsv` | 711 | `error.rs` (M1 part 1), class A: each JantuError variant's message, read from its `#[error]` text; thiserror's Display and the derived Debug (`{:?}`, `{:#?}`) of every variant over texts that take every branch of a String's text (escapes, grapheme-extended and unprintable chars, ill-formed UTF-8 read as `from_utf8_lossy`); and a str's Debug on its own |
| `tests/golden/modules.txt` | 4 | The module list the harness reads |
| `src/ucd.cyr` | 49 ranges | Unicode 17.0.0's Grapheme_Extend ranges outside Mn and Me, from `ucd/GraphemeExtend-17.0.0.txt` (`UPSTREAM(L8)`), which Rust's str Debug needs |
| `src/constants.cyr` | 9 items | Every scalar const: a float one as a typed f32 global `JNT_<MODULE>_<SCOPE>_<NAME>` and an f64 global `JNT64_…`, an integer one as a shared `const JNT_…`, under its Rust doc comment |
| `tests/parity_const.cyr` | — | The harness's `const` / `const64` dispatcher, one comparison per constant |

**D9's literal check:** before writing, `gen.py` checks every float literal of the spec's library code (509, of 37
distinct values): none rounds differently through binary64 (Cyrius's `f32_from(<literal>)`) than rustc's direct
binary32 rounding, so none needs a bit pattern.

Rust 1.100's semantics for `min`, `max`, `clamp`, `ceil` and the casts are rasayan's recorded ones (its probe 0 and
port-parity §0), which jantu's probe 0 reproduces on this toolchain byte for byte (`docs/development/port-parity.md`
§0), at both precisions.

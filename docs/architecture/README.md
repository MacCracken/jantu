# Architecture

How jantu's pieces fit: the library's layers, how a call moves data, the two precision tiers, and the reference that
checks them. Decisions live in [`../adr/`](../adr/) and how-tos in [`../guides/`](../guides/); this page describes
how things are.

## The library's layers

`dist/jantu.cyr` is the `[lib]` list of `cyrius.cyml`, concatenated in this order. No `src/` file includes another,
so the order is the dependency order:

```text
constants.cyr                       generated: the spec's scalar consts (gen.py)
crmath_data.cyr, crmath.cyr         vendored correctly rounded binary64 exp, log1p, sin, cos, pow (kimiya, pramana)
crf32.cyr                           the binary32 functions, _jnt_cr_expf … : the binary64 result narrowed, a midpoint
                                    settled by the accurate path (ADR 003)
mathx.cyr                           Rust's float semantics: NaN-correct min / max / clamp, exact fmod, saturating
                                    casts, partial_cmp, slice access
ucd.cyr, error.cyr                  JNT_ERR_* codes, JntError and its text; the Grapheme_Extend table its Debug needs
fmtf.cyr, json.cyr, debug.cyr       the shortest-digit printer (selah), serde_json's text and reads, Debug's layout
logging.cyr                         JANTU_LOG, set once
<module>_data, _shared, <module>    the 22 behaviour modules, in the port plan's milestone order
soorat_shared.cyr, soorat.cyr       the visualization structures, the only code that allocates
```

Each module is three files at most. `<module>.cyr` is the f32 tier, written by hand from the Rust text.
`<module>_shared.cyr` holds what has no precision: its enums with their codecs and Debug, and its field-name lists.
`<module>_data.cyr` holds its constructor literals, generated from the spec's `Default` and `new` bodies. The stdlib
modules the bundle needs (bayan for JSON trees, freelist for soorat, sakshi and log for logging, …) are listed in
`dist/jantu.deps`, which a consumer's `cyrius deps` reads.

## How a call moves data

- **Behaviour functions** are pure: scalars and pointers in, a value out. An f32 result travels as its bits in an
  `i64` (ADR 002 row 1); a record result fills the caller's out-pointer; a slice is a pointer and a count over the
  caller's array. Nothing is allocated and nothing is kept between calls.
- **Stateful updates** (stress, habituation, memory, the circadian clock) change the caller's record in place,
  operation for operation in 1.2.0's order, so a long session takes the same steps.
- **Text** goes into a builder over the caller's buffer (`jnt_sb_on`). A writer never grows it, and returns the length
  the whole text takes.
- **A JSON read** rewrites the text as serde_json would read it (`_jnt_json_lift`), parses it with bayan into an arena
  on the stack, or a freelist block for a larger tree, and reads the value by serde's rules. It releases everything
  before it returns, and on a refusal leaves `*out` as it was.
- **soorat** builds its structures in the caller's storage, with freelist blocks behind them, and frees them in
  `_drop`. A failed allocation is `Err(JNT_ERR_OUT_OF_MEMORY)`, never an abort.

## Two precision tiers

The f32 tier (`jnt_*`, 2.0.0) keeps 1.2.0's types. The f64 tier (`jnt64_*`, 2.1.0) is the same source in binary64:
`scripts/gen_f64.py` writes `src/f64/<module>.cyr` and the transformed suites from the f32 files, and its `--check`
proves them current. Its rules (port plan §0.3) keep the transform mechanical: literals as `f32_from(…)`, results
marked `# f32`, transcendentals through `_jnt_cr_<fn>f`, widening only inside the math shims. The shared files
(`*_shared.cyr`, `mathx.cyr`, `json.cyr`, `error.cyr`, …) are never transformed and keep their names, so a program can
link both tiers. `src/f64/` is never edited by hand. The script also writes `cyrius.cyml`'s `[lib.f64]` (the f64 tier
with the shared files, `dist/jantu-f64.cyr`, standalone) and `[lib.dual]` (both tiers, the shared files once,
`dist/jantu-dual.cyr`) from `[lib]`, the f64 tier's benches, and its parity dispatchers from `tests/parity_tier.cyr`;
`tests/golden/f64/` holds the f64 tier's own rows.

## The reference

`rust-old/`, the frozen Rust 1.2.0 crate, is the functional spec. It is read as text and never compiled or run
(ADR 001):

```text
rust-old/src (text) ──rustsrc.py──▶ gen.py's models, every operation rounded to the tier, MPFR for the functions
                                      │
        ┌─────────────────────────────┼──────────────────────────────┐
        ▼                             ▼                              ▼
tests/golden/*.tsv            src/constants.cyr,             docs/examples/*.expected
(177,169 rows, digests        src/<module>_data.cyr,         (scripts/examples.sh compares
 committed)                   src/ucd.cyr                     each example's output)
        │
        ▼
tests/parity.tcyr replays every row against the port, at 0 ulp, on x86_64 ELF, PE and aarch64
```

Two implementations must agree on every row: the Python model, written from the Rust text before the Cyrius module,
and the port. Every Rust test and doc example is ported besides (`tests/<module>.tcyr`), and
`scripts/rust_test_ledger.py` and `scripts/surface_parity.py` prove nothing was left out. `scripts/gates.sh` runs it
all, with the benchmarks, the fuzz harness, coverage, the probes and the dead-code check.

## Notes

Non-obvious constraints and invariants that a reader cannot derive from the code go here as numbered files
(`001-kebab-case-title.md`), never renumbered. None is needed yet: the toolchain's traps are in
[`CLAUDE.md`](../../CLAUDE.md) and the port plan's §1.2, and each module's file header records its own.

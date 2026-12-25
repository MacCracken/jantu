<!-- Draft for cyrius: appended to docs/development/issues/2026-11-13-derive-debug-and-shortest-float-digits.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). cyrius 6.7.23 has the printer: `lib/float_text.cyr`'s
`fmt_f32_debug_buf`, `fmt_float_debug_buf`, `fmt_f32_serde_buf` and `fmt_float_serde_buf` write jantu's Debug and JSON
text, and the vendored printer (`src/fmtf.cyr`, `scripts/vendor_fmtf.py`) is gone. 6.7.23 also has `#derive(Debug)`.
jantu keeps its Debug writers: their names, parameters and results are public (`jnt_<type>_debug(…)`), and the derive
writes a function of another name and shape.

## Also needed: jantu (2026-12-02, cyrius 6.7.18)

jantu (Rust 1.2.0 → Cyrius 2.0.0, ethology) derives `Debug` on all 53 public types. It ports them twice: an f32 tier
that keeps 1.x's types, and an f64 tier generated from it. Its stand-ins (jantu ledger L12):
- **The printer:** selah 1.0.1's `src/fmtf.cyr` (impetus's digits, pravash's forms), vendored mechanically.
- **The f64 form:** `src/debug.cyr` adds an f64 `{:?}` form beside it, which that printer lacks: selah writes Debug
  only for f32.
- **The builders:** the struct, tuple and list builders, with each value writing its own indentation from its depth.
  These are pravash's shapes, in mastishk's form.

**The rows.** 25,342 golden rows: `{:?}` of 10,212 f32s and 15,046 f64s, and jantu's shapes in both forms.
`debug_xcheck.py` checks its models against rustc's text, as pravash recorded it (9,436 floats, 49 structs in both
forms) and as selah recorded Display (12,030 floats): 0 differences.

**The cost** (`jantu/docs/benchmarks-rust-v-cyrius.md`, M1 part 4, pinned, three rounds, load average 4.7): `{:?}` of
`0.1` takes 308 ns as an f32 and 377 ns as an f64. An Instinct's `{:#?}` (84 bytes) takes 1.53 µs, about 0.6 µs of it
the printer's digits.

**Ask.** As pravash's and pramana's: a shortest printer with Rust's Display, Debug and serde_json forms at both
widths, and `#derive(Debug)`. jantu would then drop `src/fmtf.cyr`, the f64 form and 53 × 2 hand-written writers,
and keep its rows as the check.

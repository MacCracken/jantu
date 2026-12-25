<!-- Draft for cyrius: appended to docs/development/issues/2026-11-12-no-f32-decimal-parse.md (a copy of the last
     paragraph goes to bayan's companion, docs/development/issues/2026-11-12-json-tree-number-keeps-no-source-text.md) -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). cyrius 6.7.23 has `f32_parse_n`, which rounds a decimal
text once, and bayan's tree keeps each number's place in the text (`bayan_json_v_num_pos` and `_num_len`, 1.11.2).
jantu's f32 reader calls the first on the second. The bignum comparison (`_jnt_dec_cmp`), the index of the document's
numbers (`_jnt_jr_num_index`) and the text search (`_jnt_jr_num_text`) are gone, and the 9,071 read rows are at 0 ulp.

## A second user: jantu (2026-12-02, cyrius 6.7.18)

jantu (Rust 1.2.0 → Cyrius 2.0.0, ethology) is f32 throughout: its f32 tier keeps 1.x's types, and all 53 serde types
hold f32 fields, so every float jantu reads from JSON is an f32. It carries pravash's stand-in in `src/json.cyr`
(jantu ledger L10):
- **Off a midpoint:** narrow bayan's correctly rounded f64.
- **On a midpoint:** where that f64 is exactly a binary32 midpoint, compare the document's decimal with it exactly,
  and let the decimal's side decide. This is `_jnt_dec_cmp`, pravash's bignum. jantu's crf32 already has the midpoint
  test and the neighbour pick for its correctly rounded transcendentals (`_jnt_f32_is_mid`, `_jnt_f32_pick`).
- **Finding the text:** bayan's tree keeps no number's text, so the reader finds it by the number's place among the
  document's numbers (the companion request).
- **Integers** convert once, by integer rounding on the u64's bits, not `f32_from(f64_from(n))`.

**The rows.** 9,071 golden rows (`json::f32::from_json`, class A) agree with MPFR's correctly rounded decimal →
binary32:
- the texts 1.x writes for 10,212 binary32 values, in both layouts;
- 157 binary32 midpoints, each in five forms, both signs:
  - its shortest binary64 digits, which read back to the midpoint in binary64 but lie off it;
  - its exact expansion (a tie: to even);
  - just above;
  - just below;
  - past 800 kept digits, decided by a sticky digit;
- integers beside a midpoint (2⁶⁰ + 2³⁶ ± 1) and past 2⁶³ and 2⁶⁴;
- the overflow threshold f32::MAX + 2¹⁰³ from both sides.

`f32_from(f64_parse_n(..))` would get the midpoint rows wrong wherever the decimal lies off the midpoint. None of
them is a text a 1.x writer produces.

**The cost** (`jantu/docs/benchmarks-rust-v-cyrius.md`, M1 part 3, pinned, three rounds): reading a one-number
document takes 483–512 ns off a midpoint (`0.1`) and 1.57–1.67 µs on one (`1.0000000596046448`), at a load average
of 6.5: the extra 1.1 µs is the place search and the exact comparison. A stdlib `f32_parse_n` over the number's span
would make the two the same.

**Ask.** As pravash's: `f32_parse_n(s, n)` in the stdlib, and a number's span in bayan's tree (the companion).
jantu would then drop `_jnt_dec_cmp`, the bignum and the place search, and keep its 9,071 rows as the check.

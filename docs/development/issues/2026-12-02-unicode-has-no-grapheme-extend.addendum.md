<!-- Draft for cyrius: appended to docs/development/issues/2026-12-02-unicode-has-no-grapheme-extend.md (mastishk's
     draft: file that first) -->

**Status:** OPEN. **Checked again 2026-12-24:** cyrius 6.7.24's `lib/unicode` has Unicode 18.0.0's categories (since
6.7.23) and still no Grapheme_Extend. jantu 2.2.0 moved `src/ucd.cyr` to 18.0.0 with it (52 ranges outside Mn and Me,
166 code points, from `scripts/oracle/ucd/GraphemeExtend-18.0.0.txt`), so that both tables are of one Unicode version.
This waits for `unicode_is_grapheme_extend(cp)` in the stdlib; `src/ucd.cyr` can go then.

## A second user: jantu (2026-12-02, cyrius 6.7.18)

jantu (Rust 1.2.0 → Cyrius 2.0.0, ethology) writes Rust's `{:?}` of a str in two places: `JantuError`'s Debug
(`InvalidDrive("…")`, M1) and the Debug of soorat's four `String` fields (M6). It carries mastishk's stand-in:
- `src/ucd.cyr`, the 49 Grapheme_Extend ranges outside Mn and Me, generated from the same committed extract of
  DerivedCoreProperties-17.0.0.txt (jantu ledger L8);
- `_jnt_debug_str` in `src/error.cyr`.

167 golden rows check it, over every branch of the escaping, and agree with an independent Python model of Rust's
text.

**Also measured** (`jantu/docs/benchmarks-rust-v-cyrius.md`, M1 part 1, pinned, three rounds). A str's `{:?}` of 11
chars, 4 of them past ASCII, takes 3.86–3.91 µs: about 0.9 µs for each `unicode_category` lookup, as mastishk found.

**Ask.** As mastishk's: `unicode_is_grapheme_extend(cp)` in `lib/unicode`, and a faster category lookup. jantu would
then drop `src/ucd.cyr`.

# scripts/oracle/ucd — Unicode data the generators read

Extracts of the Unicode Character Database, committed so that `gen.py --check` needs no network and gives the same
result on every host. Each one keeps its source file's header (the copyright and the terms-of-use link,
https://www.unicode.org/terms_of_use.html) and names the source URL, the line range and the whole file's sha256.

| File | Source | Read by |
|---|---|---|
| `GraphemeExtend-18.0.0.txt` | the Grapheme_Extend section of [DerivedCoreProperties-18.0.0.txt](https://www.unicode.org/Public/18.0.0/ucd/DerivedCoreProperties.txt), unchanged (425 ranges, 2,269 code points) | `rustsrc.py` (`is_grapheme_extended`, the model of Rust's `{:?}` of a str) and `gen.py` (`src/ucd.cyr`: the 52 ranges outside Mn and Me) |

Why it is here: Rust's `{:?}` of a str escapes every Grapheme_Extend char, and jantu writes that text for
`JantuError`'s Debug (M1) and soorat's four `String` fields (M6). The stdlib's `lib/unicode` (Unicode 18.0.0 since
Cyrius 6.7.23) has the general category but no Grapheme_Extend, and Python's `unicodedata` has no such property. This is
the stand-in `UPSTREAM(L8)` (port plan §10), until `lib/unicode` carries the property (mastishk's draft,
`docs/development/issues/2026-12-02-unicode-has-no-grapheme-extend.md` there).

To refresh for a new Unicode version: download the new `DerivedCoreProperties.txt`, replace the extract (its header,
the Grapheme_Extend section, the URL and sha256 lines), update the counts `rustsrc.grapheme_extend_ranges` checks, and
run `gen.py --write` and `--digests` after review. The extract's version must be the stdlib's: with an
older extract, a spacing mark new to the property (U+1D250 in 18.0.0) would be written as itself.

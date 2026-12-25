# 004 — JSON byte-identical to serde_json, and Rust's Debug text

**Status**: Accepted
**Date**: 2026-12-02

## Context

All 53 public types in jantu 1.2.0 derive `Serialize` and `Deserialize`, and every one derives `Debug`. Consumers
save creature state and exchange it as JSON, so a 1.x document must load in 2.0, and the f32 tier's documents must
load in 1.x. Two types validate on read: `DriveLevel` and `HierarchyPosition` deserialize through their clamping
constructors (`"5.0"` reads as 1.0, also nested inside `Instinct`), while their wire format stays a bare number.

Cyrius's `#derive(Serialize)` has no validation hook, writes f32 widened to f64 (`0.10000000149011612`), and its
decoders have open High-severity bugs (port plan §1.2). bayan's printer round-trips but is not always shortest, and
the stdlib has no shortest printer.

## Decision

1. **Hand-written codecs** for every serde type (rasayan P7, pramana D5, mastishk D6):
   - readers on bayan's value tree with serde's derive semantics: field names, missing and unknown fields as serde
     treats them, unit enums as their variant names, `JantuError` externally tagged (`{"InvalidDrive":"…"}`);
   - writers on `str_builder` with the vendored `fmtf.cyr` (pravash's and selah's, with its f32 printer).
2. **The f32 tier writes serde_json's f32 text**, the shortest digits that round-trip a binary32 (`0.1`, `1.0`), and
   is **byte-identical to 1.2.0 in both directions**. The f64 tier writes serde_json's f64 text.
3. **Readers take any number text**, as the nearest binary32 (f32 tier) or binary64 (f64 tier). The f32 path parses
   to f64 and narrows; that double rounding differs from the nearest binary32 only when the f64 is an exact f32
   midpoint, so every value serde_json writes reads back exactly (I/2026-11-12-no-f32-decimal-parse). A 1.x document
   read by the f64 tier takes the nearest f64 of its decimal text (ADR 002 row 12).
4. **Validation on read**: `DriveLevel`, `HierarchyPosition` and the D11 types (`Susceptibility`, `TraitMatchup`,
   `HeritableTrait`, `Signal`, `MemoryTrace`) clamp on read, as their constructors do (ADR 002 row 11).
5. **`Debug`** is carried: `jnt_<type>_debug(sb, alternate)` writes Rust's derived Debug text, `{:?}` and `{:#?}`,
   with Rust's float Debug form (shortest digits, `1.0` keeps its `.0`), written beside each module's JSON codecs.
6. **Golden rows**: every writer's output is class A against the Python model of serde_json's and Rust's Debug text,
   and every reader is fuzzed (`fuzz --poison --bounds`).

## Consequences

- **Positive**
  - Saved creatures move between 1.x and the f32 tier unchanged, in either direction.
  - Validation holds for every type whose documented range 1.2.0 left unchecked on read.
- **Negative**
  - jantu owns 53 hand-written codec pairs and Debug writers.
- **Neutral**
  - If Cyrius's derive gains validation hooks, exact f32 text and fixes for its open bugs, the codecs can move to it,
    with these golden rows as the check.

## As built (M1 part 3, 2026-12-02)

`src/json.cyr` (shared by both tiers; port-parity.md §6):
- **Writers** append serde_json's text to the caller's buffer (`jnt_sb_on`), never grow it, and return the whole
  length, as the error writers do. Nothing allocates.
- **Readers** take the document through pramana's pre-pass (`UPSTREAM(L7)`, with its long-exponent rewrite,
  `UPSTREAM(L9)`) into bayan's tree. The tree lives in a 4 KiB arena inside the caller's document storage, or for a
  larger one in a freelist block released at close: a read holds memory only during its call (D8).
- **Point 3, made exact.** The f32 reader gives the binary32 nearest the text in every case, not only for the texts
  1.x writes. Where bayan's binary64 is exactly a binary32 midpoint, the text decides, compared exactly with it
  (pravash's stand-in, `UPSTREAM(L10)`). An integer converts once, by integer rounding, as `as f32` does. A text past
  binary64's range is refused; one past binary32's reads as ±∞, as 1.x's `as f32` gives it.
- **JantuError's codec.** `jnt_error_to_json(sb, p)` writes `{"<Variant>":"<text>"}` and returns its length, or −1,
  writing nothing, for a code JantuError has no variant for (`JNT_ERR_NONE`, the Cyrius-only codes). 1.x has no
  document for those, as pramana's codec refuses them. `jnt_error_from_json(text, n, out, buf, cap)` decodes the text
  into the caller's buffer and returns `Ok(its length)`. `Err(JNT_ERR_BUFFER_TOO_SMALL)` when it doesn't fit (cap = n
  always does), `Err(JNT_ERR_DESERIALIZE)` for any shape serde refuses, and `Err(JNT_ERR_OUT_OF_MEMORY)` when the
  tree can't be had.
- **Where bayan refuses what serde_json reads**, in a member serde skips unread (a repeated key, a lone surrogate
  escape, nesting past 128 containers), the document is refused. These are bayan issues, mapped in json_xcheck.py's
  report; none occurs in a document serde_json writes.

## As built (M1 part 4, 2026-12-02)

`src/debug.cyr` (shared by both tiers; port-parity.md §7): point 5's writers are built from its primitives, the
`{:?}` of an f32 (`_jnt_dbg_num`) and an f64 (`_jnt64_dbg_num`), and core::fmt's struct, tuple and list builders.
Each value writes its own indentation from its depth, which gives the PadAdapter's text. Like the JSON writers, they
append to the caller's buffer and return the whole length. The vendored printer has an f32 Debug form only, so jantu
adds the f64 one beside it (`UPSTREAM(L12)`, with the printer). A type's writer is `jnt_<type>_debug(sb, p, alt,
depth)`, depth 0 at the top. `JantuError` keeps its M1 part 1 writer (`jnt_error_debug(sb, p, alternate)`): it is
never a field.

## As built (2.2.0, 2026-12-24)

cyrius 6.7.19 to 6.7.23 answered what the stand-ins above were for, so they are gone, and the text, the values and the
refusals of every golden row stay as they were (port-parity.md §44):
- **The printer** is the stdlib's: `lib/float_text.cyr` has serde_json's, Display's and Debug's form of a float at both
  widths. `src/fmtf.cyr` and jantu's own f64 Debug form are gone (`UPSTREAM(L12)`).
- **The pre-pass is gone** (`UPSTREAM(L7)`, `UPSTREAM(L9)`). bayan itself refuses a raw control byte, reads an integer
  up to 2⁶⁴ − 1 and keeps the sign of `-0`, and `f64_parse` reads an exponent of any length. bayan's options keep a
  repeated key and a number past binary64's range in the tree, and jantu's readers judge them. So a repeated field and
  a number out of range still refuse where a reader takes them, and neither does in a member serde skips unread. (2.1.0
  refused the repeated key there too.)
- **An f32 is parsed once** from the number's text by the stdlib's `f32_parse_n`, at the place in the text that bayan
  keeps for it. The exact comparison at a midpoint and the index of the document's numbers are gone (`UPSTREAM(L10)`).
- **bayan checks that every string is UTF-8**, where serde_json checks only the strings it reads. A document with bytes
  that are not UTF-8 is parsed from a copy in which they are marked, and a reader refuses a string that holds a mark.
- **The guard on a document's size is gone** (`UPSTREAM(L11)`): an array past the stdlib's bound on a vec fails in the
  parse and answers `Err(JNT_ERR_OUT_OF_MEMORY)`. 2.1.0 gave that answer to every text over 512 MiB, whatever it held.
  A text of 2 GiB or more still gets it.
- **What bayan still refuses and serde_json reads**, in a member serde skips unread: a lone surrogate escape, and
  nesting past 128 containers (ADR 002 row 12).
- **`#derive(Debug)` exists now** and is not used: jantu's Debug writers are public under their own names and
  parameters.

## Alternatives considered

- **`#derive(Serialize)`.** Rejected: no validation hook, f32 written widened, and open High-severity decoder bugs.
- **Comparing JSON by parsed value instead of bytes.** Rejected: the f32 tier's promise is byte compatibility with
  1.x, and only bytes check it.
- **Dropping `Debug`.** Rejected: everything ports, and Debug text is how consumers log state.

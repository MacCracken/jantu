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

## Alternatives considered

- **`#derive(Serialize)`.** Rejected: no validation hook, f32 written widened, and open High-severity decoder bugs.
- **Comparing JSON by parsed value instead of bytes.** Rejected: the f32 tier's promise is byte compatibility with
  1.x, and only bytes check it.
- **Dropping `Debug`.** Rejected: everything ports, and Debug text is how consumers log state.

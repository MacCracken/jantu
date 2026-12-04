# 002 — API divergences from Rust 1.2.0

**Status**: Accepted
**Date**: 2026-12-02

## Context

The Cyrius API follows the Rust API, but some Rust shapes have no Cyrius equivalent:
- `: f32` return types and `f32` constants (refused at 6.7.18);
- `String` error payloads, owned `Vec`s and `String`s, `Option` returns and borrowed slices;
- `#[non_exhaustive]` enums as return types.

Some spec behaviour is also wrong and must not be copied: the 1.2.0 audit's deferred API items (port plan D11). The
Rust code is frozen (ADR 001), so every such difference is made in the port only. Each one is named here, so that the
parity harness can still compare the function rather than exempt it.

## Decision

Each row differs from the spec on purpose; its last column says how the golden corpus still compares it. Rows 1–17
are the port plan's §4.3 list. Further rows are appended one per function family as the port finds them, with
**As built** notes as modules land. Anything that moves results noticeably goes to the maintainer first, and the
decision is quoted here.

| # | Rust 1.2.0 | Cyrius 2.0.0 (f32 tier) / 2.1.0 (f64 tier) | Golden comparison |
|---|---|---|---|
| 1 | f32 state, parameters, `dt` and returns | **f32 tier**: the same types, except that a function returns its f32 as bits in an `i64` (Cyrius refuses `: f32` returns); a caller binds it with `var r: f32 = jnt_…(…)`. **f64 tier**: `jnt64_*` with f64 throughout (ADR 005) | each tier against its reference (classes A–T); Rust's glibc bits as class F |
| 2 | `JantuError`: `InvalidBehavior(String)`, `InvalidDrive(String)`, `InvalidSocialState(String)`, `ComputationError(String)`, with thiserror's Display text | `JNT_ERR_*` codes, append-only, in variant order (1–4), then Cyrius-only `JNT_ERR_OUT_OF_MEMORY`, `JNT_ERR_DESERIALIZE`, `JNT_ERR_BUFFER_TOO_SMALL` (D7) and `JNT_ERR_ALREADY_INITIALIZED` (8, M1 part 2: `jnt_log_try_init`'s refusal, Rust's `InitError`); a fallible function's Result carries the code. `jnt_error_name(code)` and `jnt_error_message(code)`. **As built (M1 part 1):** the value is `JntError { code; text; len; }`, the text borrowed from the caller's storage (no allocation), with `jnt_error_new`, `jnt_error_eq` (the derived `PartialEq`), `jnt_error_display` (thiserror's text) and `jnt_error_debug` (`{:?}` and `{:#?}`), each writing into a caller's buffer (`jnt_sb_on`) and returning the whole length. A text that is not UTF-8 is read as `String::from_utf8_lossy` reads it. **The JSON codec (M1 part 3):** `jnt_error_to_json(sb, p)` writes 1.x's externally tagged document and returns its length, or −1 for a code with no JantuError variant; `jnt_error_from_json(text, n, out, buf, cap)` decodes the text into the caller's buffer (`JNT_ERR_BUFFER_TOO_SMALL` when it doesn't fit; ADR 004, as built) | the code by variant name; message, Display and Debug text, class A |
| 3 | methods on types; `impl Default for T`; `new` constructors | free functions `jnt_<type>_<method>(p, …)` taking `p: *T`; `jnt_<type>_default(out)` and `jnt_<type>_new(out, …)`, filled from constants generated from the source literals | per function, by its class |
| 4 | `&[f32]`, `&[Instinct]`, `&[(f32, EmotionalState)]`, `&[f32; 5]` | (pointer, count) over strided arrays; `JntInfluence { weight; state; }` records for the tuple slice; a pointer to `f32[5]` (D8) | element-wise |
| 5 | `aggregate_pressure -> Option<(EmotionalState, f32)>`, `dominant_instinct -> Option<&Instinct>` | presence plus out-pointer; `dominant_instinct` returns the index, or −1 for none **As built (M2 part 2):** `jnt_dominant_instinct(p, n)` over a slice of `JntInstinct` returns the dominant one's index, or −1 for an empty slice. **As built (M3 part 2):** `jnt_aggregate_pressure(p, n, out)` over a slice of `JntInfluence { state; magnitude }` (the tuple, its 8-byte field first) answers 1 with `*out`, a `JntPressure { state; total }`, filled, or 0 for an empty slice (Rust's `None`); a state that is no variant answers −1 and writes nothing. The totals and `max_by`'s rule are 1.2.0's, unchanged. | class A on presence and index |
| 6 | `integration::soorat` structs owning `Vec` and `String` | freelist-owned with `jnt_<type>_drop`, built into caller storage; allocation fallible (`JNT_ERR_OUT_OF_MEMORY`). A full `SwarmField` grid is ~50 MB in the f32 tier, as in 1.2.0, and ~100 MB in the f64 tier (D8) | element-wise, class A / B |
| 7 | integer parameters (`u32` counts, `u64` ids, `usize`) | i64; the Rust type's range is the domain, and a value outside it saturates into it (a negative count is 0) (D9) **As built (M2 part 4, `StimulusResponse::exposure_count`):** a u32 field is an i64 too. `_jnt_sat_u32` (src/mathx.cyr, shared) saturates it wherever the port reads it: `expose`'s `saturating_add(1)` is `_jnt_sat_u32(_jnt_sat_u32(n) + 1)`, and the writers write the saturated value. The JSON reader refuses a count outside u32's range, a float or `-0`, as serde does. **As built (M5 part 2, `migration`):** a `u16` day of the year is an i64 saturated by `_jnt_sat_u16` (src/mathx.cyr, shared) into 0–65,535 before `% 365` or the conversion to a float: `migratory_urge` and `season_from_day` give day −5 day 0's answer and day 2⁴⁰ day 65,535's | rows at 0, the maximum and just outside |
| 8 | `TerritoryRegion::owner_id: u32` beside `TerritoryMark::owner_id: u64` | u64 in both (D11) | class A |
| 9 | `bourgeois_payoff(…, _contest_cost)`, the parameter unused | the parameter dropped (D11) **As built (M4 part 3):** `jnt_bourgeois_payoff(is_owner, resource_value)`, the owner's value or 0; 1.2.0's three-argument calls (its two tests and doc example) port with the cost left out | per function |
| 10 | `dominant_instinct`: with a NaN priority in a custom `PriorityWeights`, `max_by` + `partial_cmp(…).unwrap_or(Equal)` makes the result depend on input order | a NaN priority ranks below every number; ties among numbers still go to the last, as `max_by` (D11) **As built (M2 part 2):** `max_by`'s fold, keeping the earlier only when it compares greater, under an order with a NaN below every number and equal to another NaN; the rows put a NaN at each position, and all-NaN slices give the last. | rows with NaN at each position, class A |
| 11 | public fields of `Susceptibility`, `TraitMatchup`, `HeritableTrait`, `Signal`, `MemoryTrace` bypass the documented ranges; derived `Deserialize` accepts out-of-range values | constructors clamp, and the JSON readers clamp on read, as `DriveLevel` does (D11). Cyrius struct fields are public, so read-time validation stands in for private fields **As built (M2 part 5, `MemoryTrace`):** `new` keeps 1.2.0's clamps exactly (Rust's clamp, which passes NaN through: 1.2.0 already clamped there). The reader applies the same two clamps after reading every field, so a strength of `1.5` reads as 1, `-0.5` as 0, a valence of `-3` as −1, and an infinite value (`1e39`) as its bound; the count is read as written, within u32's range (row 7). **As built (M3 part 2, `Susceptibility`):** `new` keeps 1.2.0's three clamps (Rust's clamp, a NaN passing through); the reader reads all three fields, then clamps each to [0, 1] through `new`, so `1.5` reads as 1, `-0.5` as 0 and `1e39` as 1. **As built (M3 part 7, `Signal`):** `new` keeps 1.2.0's clamp of the intensity (a NaN passing through) and its honesty literal; the reader clamps intensity and honesty to [0, 1] after reading all four fields. **As built (M4 part 4, `TraitMatchup`):** `new` keeps 1.2.0's two clamps (a NaN passing through); the reader reads all three fields, then clamps both traits to [0, 1] through `new`, so `1.5` reads as 1 and `-0.0` stays −0 (Rust's clamp keeps it). The advantages take a field written directly as it is. **As built (M4 part 6, `HeritableTrait`):** `new` keeps 1.2.0's two clamps (a NaN passing through); the reader reads both fields, then clamps them through `new`, and BehavioralGenome's reader reads each of its five traits through it, so every genome read lies in [0, 1]. `phenotype` takes a field written directly as it is | reader rows, class A |
| 12 | 1.x JSON documents (serde_json's f32 text) | **f32 tier**: byte-compatible both ways. **f64 tier**: read as the nearest f64 of the decimal text, written as f64 text (D6, ADR 004) | reader and writer rows, class A |
| 13 | the `logging` feature: `init` / `try_init` install `EnvFilter::try_from_env("JANTU_LOG")`, falling back to `warn`, as the process's subscriber; a later call keeps the first (`try_init` returns `InitError`) | `jnt_log_init()` / `jnt_log_try_init(): Result` set sakshi's level, once: a later call changes nothing, and `try_init` returns `Err(JNT_ERR_ALREADY_INITIALIZED)` (D12). **As built (M1 part 2):** `JANTU_LOG` takes level words (any case, or 0–5) and `jantu` / `jantu=` / `jantu=<level>` items (rasayan's grammar). jantu emits no events, so its filter decides only the host's: the level is the last level word's, and a `jantu` item, which in Rust sets jantu's own targets alone, is checked but sets nothing (`jantu=debug` alone leaves the host OFF, as in Rust). Other syntax is refused with one warning, and `warn` applies: where Rust reads it as per-target directives (a misspelled level is a target there), the host's level differs, which this row accepts | 140 `JANTU_LOG` rows, class A; `logging_xcheck.py` against Rust's filter (port-parity.md §5) |
| 14 | `#[non_exhaustive]` unit enums (24) | integer enums with `JNT_` members and explicit, never-renumbered values, shared by both tiers; a function returns one as an i64 (Cyrius enums cannot be a return type) | class A |
| 15 | `no_std` builds for bare-metal ARM and WASM | x86_64 ELF, x86_64 PE and aarch64 (gated); no WASM target in Cyrius (D10). AGNOS userspace builds everything. Bare-metal ELF (x86_64, aarch64) builds the math core and every function that neither allocates, logs nor reads or writes JSON; `soorat`, the JSON codecs and `jnt_log_init` need a heap and I/O that Cyrius has no kernel arm for, so a bare-metal consumer includes their stdlib leaves by name and never calls them (P10, port-parity.md §4) | — |
| 16 | `derive(PartialEq)` on 11 structs; `PartialOrd` on `DriveLevel`, `HierarchyPosition` | `jnt_<type>_eq`; `jnt_<type>_cmp` (D13) **As built (M2 part 2, `DriveLevel`):** `_cmp` returns −1, 0 or 1, or `JNT_CMP_UNORDERED` (2) for Rust's `None` when a value is NaN, through `_jnt_partial_cmp` (src/mathx.cyr, both tiers). **As built (M3 part 1, `HierarchyPosition`):** `jnt_hierarchy_position_eq` and `_cmp`, the same form. | class A |
| 17 | f32 constants: `core::f32::consts::TAU` / `PI`, the 8 relatedness values | typed globals `var JNT_…: f32` (Cyrius refuses `const K: f32`); `JNT64_…: f64` in the f64 tier | class A |
| 18 | `StimulusResponse::expose` clamps by a parameter, `clamp(0.0, params.habituation_max)`, the only one of the 97 clamps without literal bounds: `f32::clamp` panics when `habituation_max` is below 0 or NaN, after the count and the sum have changed | the clamp's two comparisons without the assertion (`_jnt_clamp`): a negative ceiling is where habituation ends up, and a NaN one passes the sum through (NaN: the room is NaN). No value 1.2.0 returns changes; the port answers where 1.2.0 aborts, as library code must not (found at M2 part 4) | class B `expose` rows with `habituation_max` −0.5, NaN and +inf; class T sessions under −0.5 and NaN |

## Consequences

- **Positive**
  - Every difference is named, with how it is still compared, so no row is exempted silently.
  - Consumers get one migration list (`docs/guides/migration-2.0.md`, M7) drawn from this table.
  - The roadmap's v2.0 criteria (rows 8–11) are met by the port's major release.
- **Negative**
  - The 2.0 API differs from 1.x in shape (free functions, codes, out-pointers, bits-in-an-`i64` returns).
    Consumers migrate.
- **Neutral**
  - Row 1's `i64` return shape becomes an ordinary typed return if Cyrius accepts `: f32` returns (port plan L6);
    typed wrappers would then be added beside the `i64` forms.

## Alternatives considered

- **Mirror Rust's shapes literally**, e.g. a `Vec` of pointers to allocated structs and error strings. Rejected: each
  fights the language (port plan §1.2) or the bump heap, and none is how a Cyrius library is built.
- **Leave differences undocumented and exempt their rows.** Rejected: a row that is not compared is not checked.

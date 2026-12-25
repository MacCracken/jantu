# 001 — Port to Cyrius: Rust 1.2.0 is the functional spec, accuracy is the reference, f32 first

**Status**: Accepted
**Date**: 2026-12-02 (the maintainer decided D1 — "support both but lean into matching rust for time being" — and
accepted D2–D14 as written: "Accept D2–D14")

## Context

AGNOS libraries are moving from Rust to Cyrius. jantu 1.2.0 (tag `1.2.0`, `035b1d6`) has just been through a full
P(-1) audit, so the code to be ported is already the corrected one. It is 1,722 library lines in 25 public
modules, none of which uses another, with 118 public functions, 53 serde types and 363 tests (252 unit, 6 integration, 105 doc).

The sibling ports began by running the frozen Rust crate as an oracle, then removed it partway through:

- rasayan, [ADR 0005](../../../rasayan/docs/adr/0005-accuracy-is-the-reference.md);
- pramana, [ADR 010](../../../pramana/docs/decisions/010-python-proof-rust-tooling-removed.md).

Both had the same reasons. The port exists to leave Rust, and "what Rust printed" is not the right answer wherever
the host libm misrounds. mastishk started without a Rust oracle; jantu does too. The maintainer asked for this
explicitly: Rust is the functional parity, accuracy is the reference, and no oracle is written in Rust, so that Rust
never becomes a dependency of the tooling.

jantu is f32 throughout. The first draft of the plan chose f64 alone, partly on claims about Cyrius's `f32` that the
maintainer challenged and probes on the installed toolchain disproved. Cyrius 6.7.18's `f32` is a first-class scalar
whose arithmetic is bit-identical to binary32. Its gaps (no `: f32` return type, no `f32` constant, a warned operator
trap, a silent f32-to-f64 bit copy) all have workarounds. And soorat's `crf32.cyr` already gives correctly rounded
binary32 functions (port plan §0.3). Modelling 1.2.0's f32 arithmetic also showed stalls in its slow processes at frame
rates, for example a memory reinforced 27,958 times or more never decays at 60 fps (plan §3.2).

## Decision

jantu becomes a Cyrius library, and **everything ports**: every module, the `logging` and `soorat-compat` features,
JSON for every serde type, `Debug`, every test and doc example, every benchmark and the four examples. The plan of
record is [`docs/development/jantu-port-plan.md`](../development/jantu-port-plan.md).

- **Rust 1.2.0 is the functional spec.** It moves to `rust-old/` as tagged and is read as text only. It says which
  functions, types, constants, defaults, guards, check orders and tests exist. It is never compiled, run, linked or
  edited, and the maintainer deletes it after 2.0.
- **Accuracy is the reference.** A golden value is the spec's formula, in the source's operation order, evaluated with
  every operation and every transcendental correctly rounded at the tier's precision (MPFR).
- **No Rust in the tooling, from the start.** Generators, models, ledgers and probe references are Python (stdlib,
  plus MPFR and glibc through ctypes). No `Cargo.lock` is tracked and no Rust toolchain is pinned.
- **Two precisions, f32 first (D1).** 2.0.0 is the f32 tier (`jnt_*`): the same types as 1.2.0, correctly rounded to
  binary32, and bit-identical to 1.2.0 wherever 1.2.0's libm rounded correctly. 2.1.0 adds the f64 tier (`jnt64_*`),
  generated from the f32 source by `scripts/gen_f64.py`, because Cyrius generics do not take `f32` as a type argument.
  1.2.0's f32 stalls stay in the f32 tier, documented; the f64 tier removes them.
- **Functional parity is gated three ways**, without running Rust:
  - surface parity: every public item has a counterpart or an ADR 002 row;
  - the Rust test ledger: 363 of 363 tests;
  - the published reference scenarios (plan §6.2).
- **The decisions D1–D14 (plan §0.2) are accepted as written.** In short:
  - **D1:** both precisions, f32 first (above); ADR 005 records the two tiers.
  - **D2:** the golden corpus is generated, never committed; its digests are.
  - **D3:** two implementations plus the tests, the 105 doc examples included.
  - **D4:** the `jnt_` / `jnt64_` prefixes; enum members, error codes and integer constants shared as `JNT_*`.
  - **D5:** `[lib]` (f32), then `[lib.f64]` and `[lib.dual]`; `soorat` in every bundle, dropped by DCE when unused.
  - **D6:** hand-written JSON codecs; the f32 tier byte-compatible with 1.x both ways.
  - **D7:** `JNT_ERR_*` codes.
  - **D8:** no allocation outside `soorat`; its buffers freelist-owned and its allocation fallible.
  - **D9:** literals as the nearest value of their decimal text at each precision; integer parameters saturated into
    their Rust range.
  - **D10:** the three Cyrius targets; no WASM.
  - **D11:** the 1.2.0 backlog's API fixes in 2.0.0; its model changes in 2.2.
  - **D12:** `JANTU_LOG` on sakshi.
  - **D13:** `Debug`, `PartialEq` and `PartialOrd` carried.
  - **D14:** bhava stays on crates.io jantu 1.2.x until it ports.
- **Parity classes**: A exact, B arithmetic, C transcendental (0 ulp against MPFR at the tier's precision),
  D iterative (none planned), T trajectory, and F, measured and not gated: the f32 tier against 1.2.0's glibc bits,
  and the f64 tier against the f32 tier. A class is never widened to make a row pass.
- **The spec is frozen.** Where 1.2.0 is wrong, the port does it right, and an ADR 002 row records the divergence.
  There is no Rust 2.0.

## Consequences

- **Positive**
  - The project can verify itself with Cyrius, Python and MPFR only.
  - The reference is the right answer, not one implementation's bits, and both tiers give the same bits on every
    target.
  - Consumers keep 1.2.0's types, JSON and memory in 2.0.0, and get an f64 option in 2.1.0.
- **Negative**
  - The Python model and the port are two readings of the same Rust text, so a shared misreading would pass. The
    ported Rust tests, the doc examples and the reference scenarios are the guard against it.
  - An f32 result comes back as bits in an `i64`, because Cyrius refuses `: f32` return types; a consumer must bind it
    to a `var r: f32`. (Cyrius accepts them since 6.7.23; the signatures stay until the next major version.)
  - The f32 tier keeps 1.2.0's stalls until a consumer moves to the f64 tier.
  - jantu owns a generator for its f64 tier, and a vendored correctly rounded math layer larger than itself, until
    Cyrius ships `f32` generics and a shared correctly rounded tier. (It has shipped both. Since 2.2.0 the math layer is
    the stdlib's; the generator stays, ADR 005.)
  - Correctly rounded functions are slower than glibc's. This is measured, not gated.
- **Neutral**
  - bhava stays on crates.io jantu 1.2.x until it ports.
  - The roadmap's Future list moves behind the f64 tier (2.3 onward). (Since 2.2.0: the model changes in 2.3, the list
    from 2.4.)
  - ADRs 002–005 are written at M0 step 2.

## Alternatives considered

- **A Rust oracle, retired later** (rasayan and pramana as they began). Rejected: both projects removed it, it
  defines correct as what Rust printed, and the maintainer ruled out Rust in the tooling.
- **f64 only** (mastishk's D1). Rejected for now: it changes every type, doubles the soorat grid's memory and breaks
  1.x JSON compatibility; the f64 tier gives the same accuracy as an option.
- **f32 only.** Rejected: it leaves 1.2.0's stalls with no way out for long-running consumers.
- **Two hand-written tiers.** Rejected: it doubles every review; the generated tier is checked on every gate run.
- **Fix 1.2.x in Rust first, then freeze** (kimiya, bijli). Rejected: it delays the port for a Rust release, and the
  port fixes the same items.

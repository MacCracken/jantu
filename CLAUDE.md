# Jantu — Claude Code Instructions

> **Core rule**: this file is **preferences, process, and procedures** — durable rules that change rarely. Volatile
> state (current version, module counts, port progress, test counts, consumers) lives in
> [`docs/development/state.md`](docs/development/state.md). Do not inline state here.

## Project Identity

**Jantu** (Sanskrit: जन्तु — creature/living being) — Ethology and creature behavior engine for AGNOS

- **Type**: Flat library (Cyrius), ported from the Rust crate 1.2.0; the port ships as 2.0.0 (f32 tier) and 2.1.0
  (f64 tier)
- **License**: GPL-3.0-only
- **Language**: Cyrius. The toolchain is pinned in `cyrius.cyml` `[package].cyrius`
- **Version**: `VERSION` at the project root is the source of truth. Don't inline the number here
- **Functional spec**: jantu 1.2.0 (tag `1.2.0`), frozen at `rust-old/`. It says *what* to port. It is read as text:
  never compiled or run, never edited, never re-released. The maintainer deletes it after the port
- **Reference**: accuracy (ADR 001). Every golden value is the spec's formula, in the source's operation order,
  evaluated with every operation and transcendental correctly rounded at the tier's precision (MPFR). It is never any
  implementation's printed bits, and no Rust is run anywhere
- **Precision**: two tiers, f32 first (D1, ADR 005). The **f32 tier** (`jnt_*`) is hand-written and keeps 1.2.0's
  types. The **f64 tier** (`jnt64_*`) is generated from it by `scripts/gen_f64.py` and never edited by hand
- **Plan of record**: [`docs/development/jantu-port-plan.md`](docs/development/jantu-port-plan.md), with the ADRs in
  [`docs/adr/`](docs/adr/)
- **Standards**: [First-Party Standards](https://github.com/MacCracken/agnosticos/blob/main/docs/development/applications/first-party-standards.md) · [First-Party Documentation](https://github.com/MacCracken/agnosticos/blob/main/docs/development/applications/first-party-documentation.md)

## Consumers

AGNOS science stack, kiran (game engine), joshua (simulation), bhava (personality), any app needing creature
behavior, swarm AI, or ethology. bhava's Cyrius port (3.x) consumes the Cyrius port under its `instinct` feature;
kiran, and bhava's Rust 2.x, use the Rust crate 1.x from crates.io. A rename, a renumbered enum member or a model
change reaches bhava's instinct bridge, so it is versioned and announced to bhava. The current list and its pins are in
`state.md`.

## Quick Start

```sh
cyrius deps                                   # resolve dependencies (vendors lib/)
cyrius build src/main.cyr build/jantu         # compile
cyrius test                                   # run tests/*.tcyr
cyrius bench                                  # run benchmarks
cyrius distlib --all                          # dist/jantu.cyr ([lib]), dist/jantu-f64.cyr, dist/jantu-dual.cyr
```

The reference tooling (from M0 part 2; Python only, MPFR through ctypes; `scripts/oracle/README.md`):

```sh
python3 -I -B scripts/oracle/gen.py --write .     # write tests/golden/ (never committed) and the generated files
python3 -I -B scripts/oracle/gen.py --check .     # regenerate in memory: digests and generated files agree
python3 -I -B scripts/oracle/mpfr_ref.py --check .   # every class-C and -T row against MPFR
python3 -I -B scripts/oracle/libm_model.py .     # class F (1): 1.2.0 on the host glibc, measured (ADR 005)
python3 -I -B scripts/gen_f64.py . --check        # src/f64/ is the transform of the f32 tier
bash scripts/probes/run.sh --gate                 # the M0 probes P0–P11 (without --gate: the measurements too)
bash scripts/examples.sh                          # docs/examples/*.cyr: each one's output is its .expected
python3 -I -B scripts/doc_snippets.py .           # every Cyrius block in the README and guides builds and runs
python3 -I -B scripts/bench_record.py . --check    # every Rust bench has its twin (with bench output: the table)
```

Generated files are never edited by hand: `src/constants.cyr`, `src/ucd.cyr`, `src/crf32_data.cyr`,
`src/<module>_data.cyr`, the examples' `docs/examples/*.expected` and the golden corpus (`gen.py`); everything under
`src/f64/` and `tests/f64/`, and `cyrius.cyml`'s `[lib.f64]` and `[lib.dual]` lists (`gen_f64.py`).
`scripts/oracle/f32_midpoints.tsv` is written by `scripts/probes/p3_midpoints.py --scan` (minutes, by hand) and checked
by its `--check`.

## Development Process

### P(-1): Scaffold Hardening (before any new features)

0. Read the roadmap, the port plan, the CHANGELOG and the open issues — know what was intended before auditing what
   was built
1. Test + benchmark sweep of existing code
2. Cleanliness check (below)
3. Get baseline benchmarks
4. Internal deep review — gaps, optimizations, security, logging/errors, docs
5. External research — domain completeness, missing capabilities, best practices, world-class accuracy
6. Cleanliness check — must be clean after review
7. Additional tests/benchmarks from findings
8. Post-review benchmarks — prove the wins
9. Repeat if heavy

### Cleanliness check

```sh
cyrius fmt --check <files>
cyrius lint <files>
cyrius vet src/main.cyr
cyrius doc --check <files>      # every public fn documented
cyrius build src/main.cyr build/jantu
cyrius test                     # must be warning-free, not just passing
cyrius test --bounds
cyrius bench
cyrius coverage --exec          # target ≥ 80 % (it counts functions)
cyrius distlib --all && cyrius distlib --check
cyrius deps --locked
cyrius audit                    # never pipe it through tail: you would read tail's exit status
```

`bash scripts/gates.sh` (from M0 step 8) runs all of the above. It also runs the reference-side checks and the parity
corpus on three targets (x86_64 ELF, PE, aarch64), one at a time, with logs in `build/gates/`.

`cyrius test` must be **warning-free**. The float type diagnostics are warnings, not errors, and each one is a bug:
- *f32 arithmetic with a non-f32 right operand* (an integer or an untyped value read as f32 bits)
- *f64 arithmetic with a non-f64 right operand*
- *integer arithmetic with an f64 right operand*
- *an integer stored into an f64/f32 slot*
- *comparison mixes f64 and integer*
- *`%` on an f64 (f32) is the integer remainder of its bits*

### Work Loop / Working Loop (continuous)

1. Work phase — one module at a time, in the order the port plan gives
2. Cleanliness check
3. Test + benchmark additions: golden parity rows, single-step rows, trajectories (class T), reference scenarios,
   JSON and Debug rows, the Rust tests and doc examples ported, benches
4. Run benchmarks, recorded against the Rust record (`docs/benchmarks-rust-v-cyrius.md`)
5. Internal review — performance, memory (no allocation outside `soorat`), security, throughput, correctness, and a
   surface-parity diff against `rust-old/src/`
6. Cleanliness check — must be clean after audit
7. Deeper tests/benchmarks from audit observations
8. Run benchmarks again — prove the wins
9. If audit heavy → return to step 5
10. Documentation — CHANGELOG, `state.md`, roadmap, the port plan's tracking table
11. Version check — `VERSION` and `cyrius.cyml` (`${file:VERSION}`) in sync
12. Return to step 1

### Task Sizing

- **Low/Medium effort**: Batch freely — multiple items per work loop cycle
- **Large effort**: Small bites only — break into sub-tasks, verify each before moving to the next. Never batch large items together
- **If unsure**: Treat it as large. Smaller bites are always safer than overcommitting
- Each verified milestone part ends with a summary and a request to commit before the next part starts

### Refactoring

- Refactor when the code tells you to — duplication, unclear boundaries, performance bottlenecks
- Never refactor speculatively. Wait for the third instance before extracting an abstraction
- Refactoring is part of the work loop, not a separate phase. If a review (step 5) reveals structural issues, refactor before moving to step 6
- Every refactor must pass the same cleanliness + benchmark gates as new code

## Key Principles

### Porting and reference

- **Everything ports.** Every Rust module, feature, test, doc example, benchmark and example gets a Cyrius
  counterpart, and nothing is dropped or deferred. If something seems to have none, grep `lib/`, the Cyrius docs and
  the sibling ports' `src/` first, and **compile a probe on the installed toolchain** before calling it a language
  limitation; then show the evidence and ask.
- **Cyrius-native, not Rust-shaped.** Rust is the functional spec, not the design. Port each capability the way a
  Cyrius library builds it, using stdlib and sibling idioms rather than Rust's mechanics, and record the Cyrius form in
  an ADR.
- **The Rust code is frozen.** `rust-old/` is never edited and never re-released. Where its behaviour is wrong, the
  port does it right, and an ADR 002 row records the difference.
- **Accuracy is the reference** (ADR 001).
  - The correctness bar is the accurate value of the source's algorithm at the tier's precision (every operation and
    transcendental correctly rounded), within the tolerance class the port plan (§6) assigns.
  - Two implementations must agree on every row: the Python model (`scripts/oracle/gen.py`, written from the Rust
    text before the Cyrius module) and the Cyrius port.
  - **No Rust in the tooling**: no cargo step, no Rust crate, no Rust binary.
- **Transcribe stateful and order-sensitive code exactly**: same operation order, caps and tests as the source. This
  covers the four stateful updates (stress, habituation, memory, circadian), the zeitgeber's fast path and fallback,
  `max_by`'s "last of equals", and float sums' order and `−0.0` seed. An algebraically equal rewrite is not a
  transcription.
- **Rust NaN semantics are load-bearing.** Use the port's `_jnt_min` / `_jnt_max` / `_jnt_clamp` / `_jnt_clamp01`.
  The stdlib's `f64_min` / `f64_max` and `f32_min` / `f32_max` differ where both operands are NaN (they give the
  second, Rust the first), ganita's quiet the NaN, and none of them inlines.
- **Stdlib-first.** Use the Cyrius stdlib (math, sakshi, log, bayan, freelist, …) for everything it provides. Where it
  falls short, use a local stand-in marked `UPSTREAM(Ln)` with a ledger row, and file the gap upstream with the
  numbers that show it (port plan §10).
- **Accuracy over glibc parity.** Transcendentals are correctly rounded and give the same bits on every target. Never
  pick a primitive because it matches glibc's bits.

### The two tiers

- **Only the f32 tier is written by hand.** `src/f64/` and the transformed tests and benches come from
  `scripts/gen_f64.py`; fix the f32 source or the transform, never the output. The parity harness's module
  dispatchers (`tests/parity_tier.cyr`) follow the f32 conventions too, and the f64 tier's harness is generated from
  them; the shared dispatchers (`tests/parity_shared.cyr`) serve both harnesses untransformed.
- **f32 conventions** (they keep the transform mechanical; port plan §0.3):
  - every float literal is `f32_from(<decimal>)`, a typed `f32` local or global, or a generated bit pattern (D9);
  - every f32 result is returned as its bits in an `i64` (Cyrius refused `: f32` return types until 6.7.23; the
    public signatures stay until the next major), marked `# f32` after the signature's `{`
    (`fn jnt_x(a: f32): i64 {  # f32`) so gen_f64.py makes it a typed `: f64` return, and every caller binds it with
    `var r: f32 = …`;
  - every transcendental goes through `_jnt_cr_<fn>f` (`src/crf32.cyr`);
  - widen only with `f32_to`, and only inside the math shims, so that every widening is visible. (An f32 stored into
    an f64 is widened since 6.7.23; before, its bits were copied. An f32 result in an `i64` still is only its bits.)
  - names are `jnt_` / `Jnt` / float `JNT_`; enum members, error codes and integer constants are shared `JNT_*`;
  - the transform also rewrites `f32` and `jnt_` inside comments and strings, so a comment that must stay true in
    both tiers names no precision (P11);
  - a shared file's helper (`src/json.cyr`, `src/mathx.cyr`, `src/error.cyr`) keeps one name in both tiers unless it
    depends on the precision: then it is a `_jnt_` / `_jnt64_` pair with the same base (`_jnt_jw_num` /
    `_jnt64_jw_num`), and `gen_f64.py` renames a call to the twin;
  - a module's precision-free items (unit enums, their codecs and Debug, field-name lists) go in
    `src/<module>_shared.cyr`, ahead of the module in `[lib]`: both tiers use them, and `[lib.dual]` must define them
    once. `gen_f64.py` writes `src/f64/<module>.cyr` and `tests/f64/<module>.tcyr` from the module and its suite.
- **f32 hygiene.** Write a literal beside an f32 as `f32_from(0.5)` or a typed f32. A bare `x * 0.5` computes in
  binary32 since 6.7.23, but gen_f64.py reads the `f32_from`. A public f32 constant is a typed global `var`; making one
  a `const` would take its address away from callers.

### Benchmarks and tests

- **Never skip benchmarks.** Numbers don't lie, and the benchmark record is the proof. Speed is measured, not gated.
- **Tests + benchmarks are the way.** The coverage target is 80%+ (`cyrius coverage --exec`).
- **Own the stack.** If an AGNOS library wraps an external capability, depend on the AGNOS library.
- **No magic.** Every operation is measurable, auditable, traceable.

### Cyrius forms of the Rust rules

- **Enums are append-only**, with explicit values that are never renumbered; this is the Cyrius form of
  `#[non_exhaustive]`. Variant names are global, so they carry the `JNT_` prefix. Property functions `match` with an
  `_ =>` arm.
- **`#must_use` on all pure functions**, plus `#pure` where it applies.
- **`#inline` on hot paths** where a benchmark shows it helps.
- **Every public type has JSON codecs and a round-trip test** (the Cyrius form of "every type is Serialize +
  Deserialize"): hand-written, byte-identical to serde_json (D6).
- **`str_builder` into caller buffers over temporaries** (Rust's "`write!` over `format!`").
- **Borrow pointers over copies.** State is passed as `p: *T` and called with `&x`, because a by-value struct over
  8 B is a copy.
- **Column tables and sorted arrays over `hashmap`.** Never iterate a `hashmap`: its seed is random per process.
- **Bundles for optional stacks.** `[lib]` is the f32 tier; `[lib.f64]` (the f64 tier alone, standalone) and
  `[lib.dual]` (both tiers) are generated from it by `gen_f64.py`. A program takes one bundle, never two: each holds
  the shared files. `soorat` is in each, and DCE drops it from consumers that never call it.

### Logging, errors and memory

- **No aborts in library code.** `src/` never uses `+?`, `-?` or `*?` (they exit the process), `assert_fatal`,
  `panic`, `unwrap` or `result_unwrap`. Errors return a value-form `Result` with a `JNT_ERR_*` code.
- **Results through out-pointers.**
  - A wide result fills the caller's `out: *T`, and the function returns a value-form `Result`. Never return a freshly
    allocated record in the payload.
  - Growable data (only in `soorat`) lives in freelist-owned buffers with reserved capacity.
  - No `vec_push` in `src/`: it aborts the process when an allocation fails.
- **No allocation outside `soorat`.** The global heap never frees, so every other function works in the caller's or
  the stack's storage (D8).

### Float hygiene (both tiers)

- Bind every builtin or call result to a typed local (`: f32` / `: f64`) before using it in an operator or comparison.
- The left operand decides the operator's type. Write `0.0 - x` / `x * 2.0` (f64) or `x * f32_from(2.0)` (f32),
  never `0 - x` / `2 * x`.
- Wherever Rust writes a negation `-x`, write unary minus on a typed float, never `0.0 - x`. For x = +0, Rust's `-x`
  is −0 but `0.0 - x` is +0, and a zero's sign shows in class A rows and in JSON.
- Never put hex in a `const`: it is an integer. Write float bit patterns as a typed `var`.
- No exponent notation in literals; it is a compile error at the pin. Generated files write decimals positionally.
- **Never test a float for truth** (`if (x)`, `!x`): it tests the raw bits, so −0.0 is true. Compare explicitly.
- **Never use `%` on float values.** It takes the integer remainder of the bit patterns, and only warns. Use
  `_jnt_fmod`.

### Toolchain limits at the pin

- Never put an attribute (`#must_use`, `#inline`) before a `var` or `const`: it is dropped with a warning.
- Never `alloc_reset`.
- No struct as a `Result` payload (refused). No closures in `src/`.
- A field's address cannot be taken (`&p.f` is refused). A reader that fills a field takes a typed local's address
  (`var x: f32 = …; _jnt_jr_num(doc, v, &x); p.f = x;`), or adds `offsetof(T, f)` to the record's.
- An array of structs cannot be subscripted (`p[i].f` is refused). Step a typed pointer (`var e: *T = p + i;`, which
  advances `i · sizeof(T)`), or address a local `var a: T[N]` as `&a + i * sizeof(T)` (P4).
- Structs pack with no padding: `{ f32; i64 }` is 12 bytes with the i64 at offset 4. Put 8-byte fields first.
- `>>` is the zero-fill shift and `>>>` the arithmetic one, the reverse of Java and JavaScript (P2).
- `lib/unicode` has no Grapheme_Extend, so `src/ucd.cyr` stands in (L8); there is no WebAssembly target (L4).

Cleared since the port, so no longer rules: a struct-returning call stored into a field (`s.f = g(t.e)`, cyrius 6.7.19),
array fields in structs (6.7.22), a captured float's type in a closure (6.7.19), and `f32` as a type argument (6.7.21).
The f64 tier stays generated: its names are public, and the transform is checked in every gate.

### Generated data, names and build

- **Constants and tables are generated, never typed by hand.** They come from rust-old's source text: every `const`,
  every `Default` / `new` literal. `gen.py` writes them, and `--check` proves them current.
- **Names.** Public names carry a written prefix (D4): `jnt_*` fns, `Jnt*` structs, `JNT_*` constants, enum members
  and error codes; `_jnt_` for private helpers. The f64 tier uses `jnt64_` / `Jnt64` / `JNT64_` / `_jnt64_`.
- Build with `cyrius build`, not raw `cat file | cycc`; the manifest auto-resolves deps.
- Source files only need project includes; the stdlib auto-resolves from `cyrius.cyml`.
- `var buf[N]` in a function = N **bytes**, not N entries; at module scope it is N 8-byte words.
- `p + n` on a typed pointer steps `n · sizeof(T)`, not n bytes.

## DO NOT

- **Do not commit or push** — the user handles all git operations (commit, push, tag); this includes `git add`,
  `git mv` and anything else that stages
- **NEVER use `gh` CLI** — use `curl` to GitHub API only
- **Do not modify or delete `rust-old/`** — it is the functional spec, read as text, until the port is done; the
  maintainer deletes it then. No Rust fixes, no Rust releases, and never compile or run it
- **Do not add Rust to the tooling** — no cargo step, crate or binary in `scripts/` or the gates (ADR 001)
- **Do not edit `src/f64/`** or the transformed tests and benches — regenerate them with `gen_f64.py`
- **Do not drop or defer Rust functionality** — everything ports
- Do not modify `lib/` files (vendored stdlib / dep snapshots)
- Do not hardcode toolchain versions in CI YAML — `cyrius = "X.Y.Z"` in `cyrius.cyml` is the source of truth
- Do not widen a parity tolerance class to make a row pass
- Do not add unnecessary dependencies — keep it lean
- Do not abort or panic in library code
- Do not break backward compatibility without a major version bump
- Do not skip benchmarks before claiming performance improvements
- Do not skip tests before claiming changes work
- Do not commit `build/`, `tests/golden/` (generated; its digests are committed) or `rust-old/target/`

## Documentation Structure

```
Root files (required):
  README.md          — quick start, features, dependency stack, consumers, license
  CHANGELOG.md       — per-version changes (Added/Changed/Fixed/Removed)
  CLAUDE.md          — this file (development process, principles, DO NOTs)
  CONTRIBUTING.md    — fork, branch, cleanliness check, PR workflow
  SECURITY.md        — supported versions, scope, reporting
  CODE_OF_CONDUCT.md — Contributor Covenant
  LICENSE            — GPL-3.0-only (the notice)

docs/:
  development/jantu-port-plan.md — the port plan of record
  development/state.md           — live state
  development/roadmap.md         — the port, then the post-port releases
  development/port-parity.md     — measured parity baselines and probe results (M0 steps 8–9)
  benchmarks-rust-v-cyrius.md    — Rust vs Cyrius benchmark record
  adr/NNN-title.md               — architectural decision records (template.md)
  architecture/                  — module map, data flow, non-obvious constraints
  guides/                        — task-oriented how-tos
  examples/                      — runnable Cyrius examples (M7)
rust-old/                        — the frozen Rust 1.2.0 crate, its docs, benchmarks, scripts and CI
```

## CHANGELOG Format

Follow [Keep a Changelog](https://keepachangelog.com/):

```markdown
# Changelog

## [Unreleased]
### Added — new features
### Changed — changes to existing features
### Fixed — bug fixes
### Removed — removed features
### Performance — benchmark-proven improvements (include numbers)

## [X.Y.Z] - YYYY-MM-DD
### Added
- **module_name** — what was added and why
```

Rules:
- Every PR/commit that changes behavior gets a CHANGELOG entry
- Performance claims MUST include benchmark numbers
- Breaking changes get a **Breaking** section with migration guide
- Group by module when multiple changes in one release

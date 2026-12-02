# jantu — Current State

> Refreshed every milestone part. `CLAUDE.md` is preferences/process/procedures (durable); this file is **state**
> (volatile).

## Version

**1.2.0** in `VERSION`, which stays at 1.2.0 until the port's release milestone (M7) sets 2.0.0. The Rust crate 1.2.0
(tag `1.2.0`, `035b1d6`) is the last Rust release, and the functional spec for the port.

## Port progress

The plan of record is [`jantu-port-plan.md`](jantu-port-plan.md), with decisions D1–D14 accepted 2026-12-02
(ADR 001): two precision tiers, f32 first.

| Milestone | Status |
|---|---|
| M0 part 1: steps 0–3 (freeze checks, scaffold, repairs, ADRs, manifest) | done 2026-12-02 |
| M0 part 2: steps 4–7 (math check, reference tooling, data and code generation, parity harness) | done 2026-12-02 |
| M0 part 3: steps 8–10 (three-target baselines, probes P0–P11, upstream drafts) | next |
| M1–M7 (2.0.0, f32 tier), M8 (2.1.0, f64 tier) | — |

**M0 part 2, 2026-12-02** (in bites 2a–2c; `port-parity.md` §0–§3):
- **Step 4, the math check:** `scripts/probes/p0_math.cyr`. Its 108 lines shared with mastishk's probe are
  byte-identical on this toolchain; jantu's `as usize`, `%` and f32 sections are new. `%` is silent on f32 too, and a
  decimal literal can double-round on its way to f32 (`1.0000000596046448`).
- **Step 5, the reference tooling** (`scripts/oracle/`, Python and MPFR only): `golden.py` (the `g:` binary32 token),
  `mpfr_ref.py` (exp, log, log1p, sin, cos, pow at 24 and 53 bits), `rustsrc.py` (per-tier constants, D9's literal
  check), `gen.py` (`--write`, `--check`, `--digests`), `digests.txt`. `tests/golden/` is ignored.
- **Step 6, data and code generation:**
  - `src/constants.cyr` (9 items, both tiers) and `tests/parity_const.cyr`; no float literal double-rounds (D9);
  - `scripts/vendor_crmath.py`: kimiya 2.0.1's `exp`, `pow`, `sin`, `cos` with the accurate-path internals (48
    functions, 39 tables) and pramana 2.0.1's `log1p` (6 functions), as `src/crmath*.cyr`;
  - `src/crf32.cyr`: binary32 by narrowing, the midpoint tie-break by each accurate path, and the f64 tier's wrappers.
    A scratch check against MPFR found 0 failures (`port-parity.md` §1);
  - `src/mathx.cyr`: the Rust-semantics helpers at both precisions and the exact `fmod`;
  - `scripts/gen_f64.py`: the f64-tier transform, its self-test and `--check` (no module yet).
- **Step 7, the parity harness:** `tests/parity.tcyr` on mastishk's (rasayan's) `parity_core.cyr` and `ulp.cyr`, with
  the `g:` token and binary32 ulps added. `[lib]` holds constants and the math layer; `dist/jantu.cyr` is 4,076 lines.
- **Corpus:** 13,447 rows (constants 17; math 13,430: A 6,690, B 442, C 6,298, both tiers), **all ok** on x86_64 ELF
  and `--bounds`; `mpfr_ref.py --check` agrees on every class-C row. `cyrius audit` is clean.
- **CI** now installs MPFR, checks and regenerates the corpus, re-verifies class C, checks the vendored primitives,
  the f64 transform and the bundle, and runs `cyrius test` and `test --bounds`.

**M0 part 1, 2026-12-02:**
- **Step 0:** 1.2.0 is tagged and published on crates.io (its latest version). crates.io lists two reverse
  dependencies, **bhava** and **kiran**. The benchmark record at that code is in `rust-old/bench-history.csv` (56
  rows, 2026-12-01T21:09:23Z).
- **Step 1:**
  - `cyrius port .` moved the crate into `rust-old/`: sources, tests, benches, examples, `Cargo.toml` and
    `Cargo.lock`, `Makefile`, `deny.toml`, `codecov.yml`, `rust-toolchain.toml`, `bench-history.csv` and `target/`
    (ignored). It wrote `rust-old/LINES_OF_SOURCE.txt` (6,510).
  - Moved by hand into `rust-old/`: the Rust CI and release workflows (`rust-old/.github/workflows/`, restored from a
    pre-scaffold backup, since the scaffold overwrote them in place), `scripts/bench-history.sh`,
    `scripts/version-bump.sh`, `docs/architecture/overview.md` and `docs/guides/usage.md`.
  - `rust-old/Cargo.lock` stays ignored: nothing builds the crate.
- **Step 2:** the scaffold overwrote what cyrius issue `2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench`
  describes, plus `docs/adr/README.md` and `template.md`. The repairs:
  - restored from the backup: the ADR index and template, and the roadmap, which now maps the 1.2.0 backlog to the
    port's releases;
  - `CLAUDE.md` rewritten as this repo's process with the Cyrius rule translations, the f32 conventions and the
    generated f64 tier;
  - the scaffold's Cyrius CI and release workflows kept; they gain `test --bounds`, `deps --locked`, `audit` and the
    reference checks with `scripts/gates.sh` at M0 part 3;
  - the scaffold stubs documented, so `cyrius audit` passes; the getting-started guide rewritten; a port notice in the
    README; `/tests/golden/` ignored (D2);
  - ADRs 002–005 written.
- **Step 3:** `cyrius.cyml` has `version = "${file:VERSION}"`, `dce = true`, `math` in `[deps]` and `bench` in
  `[test] stdlib`. `[lib]` is added when the first module lands (M1); `[lib.f64]` and `[lib.dual]` at M8.
- **Checks:**
  - `cyrius deps` locks 26 stdlib files; `cyrius deps --locked` agrees;
  - `cyrius build` (18,080 bytes after DCE), `cyrius test` (2 of 2) and `cyrius bench` run;
  - `cyrius vet` is clean, and `cyrius audit` is clean: fmt, lint, docs, tests and bench.

## Toolchain

- **Cyrius pin**: `6.7.18` (in `cyrius.cyml [package].cyrius`)
- **Reference tooling**: Python 3 (stdlib) plus MPFR (`libmpfr.so.6`) through ctypes, from M0 part 2. No Rust.

## Source

- **Rust spec:** 6,510 lines at `rust-old/`, of which 1,722 are library code; frozen and read as text.
- **Cyrius port:** the shared math layer (`src/constants.cyr`, `src/crmath*.cyr`, `src/crf32.cyr`, `src/mathx.cyr`)
  and the smoke stubs; no f32-tier module yet.

## Tests

The parity corpus: 13,447 rows, all ok (x86_64 ELF and `--bounds`). The smoke suite has 2 assertions. The Rust test
ledger stands at 0 of 363 (252 unit, 6 integration, 105 doc).

## Dependencies

- **stdlib** (`[deps]`): string, fmt, alloc, str, syscalls, io, math.
- **test stdlib**: assert, bench, overflow (the harness's saturating ulp distance).
- **vendored**: kimiya 2.0.1 and pramana 2.0.1 primitives (`src/crmath*.cyr`, `scripts/vendor_crmath.py`).

## Consumers

bhava 2.0.0 (Rust, optional `instinct` feature) and kiran use crates.io jantu 1.x. No Cyrius consumer yet.

## Next

M0 part 3: `scripts/gates.sh` and the three-target baselines (step 8: x86_64 PE and aarch64 join ELF), the probes
P0–P11 (step 9: P3's enumeration of the binary32 midpoint arguments, P6's f32 table into ADR 005, P11's transform on
`stress`, among them) and the upstream drafts (step 10).

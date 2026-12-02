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
| M0 part 2: steps 4–7 (math check, reference tooling, data and code generation, parity harness) | next |
| M0 part 3: steps 8–10 (three-target baselines, probes P0–P11, upstream drafts) | — |
| M1–M7 (2.0.0, f32 tier), M8 (2.1.0, f64 tier) | — |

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
- **Cyrius port:** the scaffold only (`src/main.cyr` and the test, bench and fuzz stubs).

## Tests

The smoke suite has 2 assertions. The Rust test ledger stands at 0 of 363 (252 unit, 6 integration, 105 doc).

## Dependencies

- **stdlib** (`[deps]`): string, fmt, alloc, str, syscalls, io, math.
- **test stdlib**: assert, bench.

## Consumers

bhava 2.0.0 (Rust, optional `instinct` feature) and kiran use crates.io jantu 1.x. No Cyrius consumer yet.

## Next

M0 part 2: the math check (step 4), the Python reference tooling in `scripts/oracle/` (step 5), data and code
generation, including `vendor_crmath.py`, `src/crf32.cyr` and `gen_f64.py` (step 6), and the parity harness (step 7).

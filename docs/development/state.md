# jantu — Current State

> Refreshed every milestone part. `CLAUDE.md` is preferences/process/procedures (durable); this file is **state**
> (volatile).

## Version

**2.2.0** in `VERSION` (2026-12-24): the move to cyrius 6.7.24. The vendored math and float printer, the JSON pre-pass
and the other stand-ins are gone, for the stdlib's own. The API is 2.1.0's; the few answers that change are named in the
CHANGELOG. The tag is the maintainer's. 2.1.0 (2026-12-11) was M8, the f64 tier (`jnt64_*`, `Jnt64*`, `JNT64_*`),
generated from the f32 source and shipped as `dist/jantu-f64.cyr` (`[lib.f64]`, standalone) and `dist/jantu-dual.cyr`
(`[lib.dual]`, both tiers). 2.0.2 (2026-12-09) was the patch for bhava's
Cyrius port. The Rust crate 1.2.0 (tag `1.2.0`, `035b1d6`) is the last Rust release, and the functional spec for the
port.

## Port progress

The plan of record is [`jantu-port-plan.md`](jantu-port-plan.md), with decisions D1–D14 accepted 2026-12-02
(ADR 001): two precision tiers, f32 first.

| Milestone | Status |
|---|---|
| M0 part 1: steps 0–3 (freeze checks, scaffold, repairs, ADRs, manifest) | done 2026-12-02 |
| M0 part 2: steps 4–7 (math check, reference tooling, data and code generation, parity harness) | done 2026-12-02 |
| M0 part 3: steps 8–10 (three-target baselines, probes P0–P11, upstream drafts) | done 2026-12-02 |
| M1 part 1: error, its rows and tests, math.rs's tests, surface parity, the Rust-test ledger | done 2026-12-02 |
| M1 part 2: logging, `JANTU_LOG`, fuzz | done 2026-12-02 |
| M1 part 3: `src/json.cyr`, `JantuError`'s codec, `src/fmtf.cyr` into `[lib]` | done 2026-12-02 |
| M1 part 4: Debug's primitives (an f32's `{:?}`, the `{:#?}` layout) | done 2026-12-02: **M1 complete** |
| M2 part 1: stress (the first f32-tier module, its shared part, its f64 twin and suite) | done 2026-12-02 |
| M2 part 2: instinct (DriveLevel, PriorityWeights, Instinct, dominant_instinct; generated `Default` / `new` literals) | done 2026-12-02 |
| M2 part 3: survival (select_threat_response, SurvivalState, ThreatResponse), the first integration test | done 2026-12-02 |
| M2 part 4: habituation (StimulusResponse, HabituationParams, expose and decay with their sessions) | done 2026-12-02 |
| M2 part 5: memory (MemoryTrace, MemoryType, the free functions; the reader's D11 clamp) | done 2026-12-02 |
| M2 exit: the reference scenarios (allostatic load, dual-process habituation) and bhava's call shapes | done 2026-12-02: **M2 complete** |
| M3 part 1: social (HierarchyPosition, the contests and cohesion), bhava's `dominance_from_rank` | done 2026-12-03 |
| M3 part 2: contagion (EmotionalState, Susceptibility, `aggregate_pressure`), bhava's contagion and cohesion shapes | done 2026-12-03 |
| M3 part 3: kin (Relatedness, Hamilton's rule, inclusive fitness, alarm calls) | done 2026-12-03 |
| M3 part 4: pack (HuntPhase, hunt success, `food_share`) | done 2026-12-03 |
| M3 part 5: swarm (SwarmBehavior, Pheromone, path selection, quorum) | done 2026-12-03 |
| M3 part 6: territory (TerritoryMark with its u64 owner id, `territorial_response`), bhava's territory shape | done 2026-12-03 |
| M3 part 7: signals (SignalModality, SignalFunction, Signal, range, cost, detection, response), bhava's signal shape | done 2026-12-03 |
| M3 exit: the reference scenarios (Hamilton's rule, emotional contagion, pheromone choice and quorum) | done 2026-12-03: **M3 complete** |
| M4 part 1: foraging (PreyItem, diet choice, the marginal value theorem, giving-up density, vigilance) | done 2026-12-03 |
| M4 part 2: landscape (HabitatType, perceived risk, the fear–foraging trade-off, dilution, habitat value), bhava's landscape shape | done 2026-12-03 |
| The binary32 log1p's fast path (probe P13, an exhaustive proof) | done 2026-12-03 |
| M4 part 3: gametheory (ContestStrategy, hawk–dove, bourgeois with D11's dropped parameter, war of attrition, producer–scrounger) | done 2026-12-03 |
| M4 part 4: coevolution (EcologicalRole, ArmsRaceTrait, TraitMatchup with its D11 clamp on read, the arms-race terms, Holling type II) | done 2026-12-03 |
| M4 part 5: mating (mate choice, sexual selection, the competition terms on the binary32 log1p) | done 2026-12-03 |
| M4 part 6: genetics (HeritableTrait with its D11 clamp on read, BehavioralGenome, inheritance, crossover, fitness), bhava's genome shape | done 2026-12-03 |
| M4 part 7: lifecycle (LifeStage, Kleiber scaling on the correctly rounded `powf`), the last integration test | done 2026-12-03 |
| The binary32 pow's fast path (probe P14: every x at jantu's exponents, 2³⁰ pairs) | done 2026-12-03 |
| M4 exit part 1: the contest scenarios (hawk–dove, bourgeois, attrition, producer–scrounger), Kleiber, Zahavi | done 2026-12-03 |
| M4 exit part 2: the foraging scenarios (optimal diet, the marginal value theorem, giving-up densities and the landscape of fear, Holling) | done 2026-12-03: **M4 complete** |
| M5 part 1: circadian (ActivityPattern, CircadianClock, the activity curve on the correctly rounded `cos`, the zeitgeber's exact wrap), bhava's alertness shape | done 2026-12-03 |
| The binary32 sin's and cos's fast path (probe P15: all 2³² arguments of each) | done 2026-12-03 |
| M5 part 2: migration (its strategies, seasons, phases and navigation, the urge on the correctly rounded `sin`, the energy cost on `powf`) | done 2026-12-03 |
| M5 part 3: bridge (the eight conversions to and from raasta's, vanaspati's, badal's and garjan's values) | done 2026-12-03 |
| M5 exit: the reference scenarios (the daily activity waveform, entrainment to a light cycle, the two-peak migration) | done 2026-12-03: **M5 complete** |
| M6 part 1: soorat's SwarmField (freelist-owned buffers, `from_agents` with its cap; P5 through the module) | done 2026-12-03 |
| M6 part 2: soorat's four other structures (AgentField, TerritoryMap, MigrationPath, SocialGraph) and their elements | done 2026-12-03 |
| M6 part 3: soorat's JSON and Debug (all nine types), the round-trip test, DCE checked | done 2026-12-03: **M6 complete** |
| M7 part 1: 1.2.0's four examples as `docs/examples/*.cyr`, their output gated against gen.py's `.expected` | done 2026-12-03 |
| M7 part 2: the docs for Cyrius: the migration guide, README, getting-started guide, architecture overview, CONTRIBUTING, SECURITY; this file's Source, Tests and Dependencies | done 2026-12-03 |
| M7 part 3: class F (1), 1.2.0's glibc bits modelled (`libm_model.py`) and reported in ADR 005 | done 2026-12-03 |
| M7 part 4: release 2.0.0: the benchmark record checked at 56 twins, `VERSION` 2.0.0 | done 2026-12-03: **M7 complete, 2.0.0** |
| 2.0.1 part 1: the P(-1) audit (`audit-2.0.1.md`): four reviews of `src/`, the tooling and docs, 1,000,000-input fuzz | done 2026-12-03 |
| 2.0.1 part 2: jantu's soorat module repaired (audit S1–S6): aliased push, `_clone` ×8, limits, readers | done 2026-12-03 |
| 2.0.1 part 3: the text layer (audit J1–J7): linear midpoint reads, lossy text equality, atomic log init | done 2026-12-04 |
| 2.0.1 part 4: math and modules (audit X1–X5, M1–M6, S7): one rounding past 2^53, one NaN, three speedups | done 2026-12-04 |
| 2.0.1 part 5: tooling (CI, the gates) and the 2.0.1 release | done 2026-12-04: **2.0.1** |
| 2.0.2: kimiya 2.0.2 and pramana 2.0.2 re-vendored, bhava 2.1.0's call shapes, bhava as a Cyrius consumer | done 2026-12-09: **2.0.2** |
| M8: release 2.1.0, the f64 tier: the bundles, the f64 corpus and harness, bench twins, fuzzing, class F (2) | done 2026-12-11: **2.1.0** |
| 2.2.0: cyrius 6.7.24, the stand-ins given back to the stdlib, 13 of the 15 upstream drafts closed | done 2026-12-24: **2.2.0** |

**2.2.0, 2026-12-24: the move to cyrius 6.7.24** (port-parity.md §44; port plan §10 has each request's status).
- **Gone:** `src/crmath.cyr`, `src/crmath_data.cyr`, `src/fmtf.cyr`, `scripts/vendor_crmath.py`,
  `scripts/vendor_fmtf.py`, and in the files that stay the narrowing with its midpoint tie-break, the transcribed `fmod`,
  the JSON pre-pass, the decimal comparison at a midpoint, the index of a document's numbers and the document-size guard.
  `src/*.cyr` is 8,930 lines, from 12,447.
- **In their place:** ganita's correctly rounded functions, `lib/math.cyr`'s `fmod`, `lib/float_text.cyr`, and bayan's
  own refusals and options. `src/crf32_data.cyr` (generated) holds the tables of the binary32 fast paths, which stay.
- **Unicode 18.0.0:** `src/ucd.cyr`'s Grapheme_Extend extract follows the stdlib's categories (52 ranges, from 49).
- **Tests:** json 231 assertions from 151, error 117 from 115, math 24 from 17; the 270,379 golden rows and their
  digests are 2.1.0's.
- **Issues:** 13 drafts closed and archived, each with what closed it; Grapheme_Extend (L8) and the WASM target (L4) stay
  open.
- **Speed:** the benches take 0.57 (f32 tier) and 0.56 (f64 tier) of 2.1.0's time, compiler and library together.
- **Gates:** every step of `scripts/gates.sh` passes; coverage 615 of 615 functions.

**M8, 2026-12-11: release 2.1.0, the f64 tier.** M8 complete (ADR 005, as built at M8).
- **Bundles:** `gen_f64.py` writes `[lib.f64]` (`[lib]` with each f32-tier module replaced by its twin) and `[lib.dual]`
  (`[lib]`, then the twins) into `cyrius.cyml`; `cyrius distlib` writes `dist/jantu-f64.cyr` (12,477 lines) and
  `dist/jantu-dual.cyr` (17,545). `--build` compiles both warning-free; `dce_check.py` builds a consumer of
  `dist/jantu-f64.cyr` alone (no f32-tier function in it) on the twins of bhava's bridge calls, and one of
  `dist/jantu-dual.cyr` calling both tiers.
- **f64 corpus:** `gen.py`'s 23 module builders take the tier (the f32 files byte for byte as before) and write
  `tests/golden/f64/` at binary64: 92,768 rows (A 13,367, B 50,581, C 25,498, T 3,322); 270,379 rows in all.
- **Harness:** `tests/parity.tcyr` split into `tests/parity_shared.cyr` (the shared dispatchers, both harnesses) and
  `tests/parity_tier.cyr` (the module dispatchers, under the f32 conventions), which `gen_f64.py` transforms into
  `tests/f64/parity_tier.cyr` beside the generated driver `tests/f64/parity.tcyr`. Every f64 row at 0 ulp; a one-ulp
  change to a golden row fails it.
- **Benches:** `tests/f64/jantu.bcyr` generated (names ending " (f64)"); the binary32 primitives' benches moved to
  `tests/crf32.bcyr` (their exact paths have no f64 twin, and `gen_f64.py` now refuses the call);
  `bench_record.py` checks 56 of 56 twins in both tiers and prints the f64 column.
- **Fuzz:** every f64-tier reader, with a write-back and re-read (`fuzz_f64`), under `--poison=ab --bounds`.
- **Class F (2):** `tests/precision.tcyr` runs six of P6's stall points in both tiers: the f32 tier stalls as 1.2.0
  does, the f64 tier moves. `docs/guides/precision.md` says which tier to choose. Surface parity checks 322 of 322
  f32-tier names have their twins.
- **Gates:** `scripts/gates.sh` ran every step in 755 s: both parity summaries clean and identical on x86_64 ELF,
  `--bounds`, PE and aarch64, 57 test files with 0 warning lines on each, coverage 615 of 615 functions, fuzz,
  cleanliness, probes, surface parity and the ledger clean. `cyrius audit` failed its docs step (the fuzz harness's
  `main` had lost its comment to `fuzz_f64`, and two new files' `main` had none); with the three comments it passes,
  and the steps a comment can reach were re-run clean.

**2.0.2, 2026-12-08–09: a patch for bhava's Cyrius port** (port-parity.md §43). 2.0.2 complete.
- **kimiya 2.0.2 and pramana 2.0.2 re-vendored** (tags `a4e70e2`, `1b34d37`), the two tags together:
  `vendor_crmath.py` gathers kimiya's `const` tables with its `var` scalars, copies each table's line byte for byte but
  for the name, and refuses one that is not kimiya's. `src/crf32.cyr`'s four fast paths drop the `&` before a table;
  pramana's `_pmn_log1p_td` comes without it from its source, and pramana's text is copied as it is. The sequencing
  waited a day for pramana's tag rather than patch its text here.
- **Static data:** a program on `dist/jantu.cyr` holds 21,376 B of `.bss` on x86_64 ELF, from 68,192 (aarch64 21,216
  from 68,008); jantu's own share is 3,312 B, from 50,128. The six tables are `.rodata` literals, stored once with
  kimiya's and every vendor's copy of the same tag (a probe found jantu's six names at kimiya's addresses).
- **Bit-identical:** a probe of 2.0.1's and 2.0.2's bundles (400,000 random patterns per function and eight
  specials, on ELF, aarch64 and PE) gives the same bits for the five binary32 functions, NaNs included, and for the
  five binary64 ones but a signaling NaN, now quieted.
- **bhava 2.1.0's call shapes:** `tests/bhava_compat.cyr`, `gen.py`'s models and `tests/bhava.tcyr` move from bhava
  2.0.0 to 2.1.0 (`clamp_or`, the re-clamped rank, the dropped outer clamp, two new tests). 262 `bhava.tsv` rows go
  from NaN to the neutral value, none other changes, and 11 are appended (2,465; the corpus 177,611).
- **Docs:** bhava's Cyrius port is recorded as a consumer here, in `CLAUDE.md` and the README; the roadmap's 2.2
  habituation item is opt-in or announced to bhava; the M8 row names bhava 3.1.0's need.
- **Speed:** no change in the code it touches, pinned and alternated against 2.0.1's bench binary; two short
  untouched rows move 1–3 ns by code placement (the benchmark record's 2.0.2 section).
- **Gates:** `scripts/gates.sh` exits 0 in 914 s, every step run: the corpus is 177,611 rows ok on x86_64 ELF,
  `--bounds`, PE and aarch64 with one summary line; 55 test files and 0 warning lines on each; `cr_verify.py`
  correctly rounded and identical on the three targets; coverage 612 of 615 functions; the cleanliness script,
  `cyrius audit`, the fuzz harness under `--poison=ab` and the probes clean.

**2.0.1 part 5, 2026-12-04: tooling and the release. 2.0.1 complete.**
- **CI** runs the cleanliness check (the new `scripts/cleanliness.sh`, which the gates call too: fmt, lint and doc on
  every file, both tiers), `cyrius vet`, the f64 tier's compile, the benchmark twins' check, the fuzz harness under
  `--poison=ab`, and a warning count on both test runs (audit T1).
- **The gates** fail on a missing tool instead of skipping it, and fuzz under `--poison=ab` (T2). `src/main.cyr`'s
  comment is fixed (D2).
- **Release:** `VERSION` 2.0.1 and `dist/jantu.cyr` regenerated. The CHANGELOG's `[2.0.1] - 2026-12-04` section is
  ordered Added, Changed, Fixed, Performance, and opens with what a 2.0.0 user gets. The README's banner and the
  dependency examples name 2.0.1.
- **Gates:** `scripts/gates.sh` exits 0 in 660 s at 2.0.1, with no step skipped, the fuzz under `--poison=ab` and
  the cleanliness script with 0 failures; the corpus is 177,600 rows on four targets; coverage 612 of 615 functions.

**2.0.1 part 4, 2026-12-04: math and modules** (audit X1–X5, M1–M6, S7; port-parity.md §42):
- **Fixed:**
  - `_jnt_of_int` rounds once past 2⁵³ (X1), with 170 appended math rows;
  - every library NaN for an argument outside a function's domain is Rust's `f32::NAN`, the same bits on every
    target (M6);
  - `jnt_aggregate_pressure` is `#must_use` (M3).
- **Faster, bit-identical:**
  - `expf` where it saturates, about 7× (X2);
  - `update_priority`, about 2× (M1);
  - `from_agents`, 125.2 → 109.0 µs (S7).
- **Docs:**
  - the max/min ±0 rule (X5, ADR 002 row 19), the out-pointer convention (M2, row 3) and π and τ (M4, row 17);
  - the transformed sources' comments hold in both tiers (M5);
  - crf32's numbers (X3, X4).
- **Cost:** soorat's guards from part 2 make an AgentField build-and-drop 2.7% slower than 2.0.0's (paired).
- **Gates:** exit 0 in 829 s; the corpus is 177,600 rows on four targets.

**2.0.1 part 3, 2026-12-04: the text layer** (audit J1–J7; port-parity.md §41):
- **Fixed:**
  - a document of binary32 midpoints reads in linear time: a number index built once for a text past 512 bytes, and
    16,000 midpoints in 25 ms against 15.2 s (J1);
  - texts compare as the Strings they write, in `jnt_error_eq` and soorat's `_eq` (J4);
  - `jnt_log_try_init` installs by compare-and-swap (J3);
  - a negative count is refused by the float-array readers (J2);
  - the environment read and its 16 KiB cache are documented (J5), and two comments corrected (J6, J7).
- **Proof:**
  - `tests/json.tcyr` has 151 assertions, among them the index against the scan on 500 numbers;
  - `tests/error.tcyr` has 115;
  - 196 appended soorat rows pass, and the corpus is 177,430 rows;
  - a scratch eight-thread race separated the old flag from the compare-and-swap (300 of 300 rounds against 0).
- **Speed:**
  - the single-midpoint read bench is 1.451 µs against 1.438. A short text keeps the scan; the index first built for
    every text cost 11%.
  - part 2's push is within noise of 2.0.0 (152.7 against 152.0–152.6 µs a 1,000-agent build), after the aliased
    case moved into a helper.
  - The full-bench rounds after the gates ran at load 5–6, with every row, untouched ones included, 5–9% slow. The
    paired, interleaved timings stand as the evidence.
- **Gates:** `scripts/gates.sh` exits 0 in 671 s; the corpus is 177,430 rows on four targets; coverage 612 of 615. The
  first run failed the lint loop and `cyrius audit` on a comment line past 120 columns in soorat's header (and its f64
  twin); the loop added in part 2 caught it.

**2.0.1 part 2, 2026-12-03: jantu's soorat module repaired** (audit S1–S6; port-parity.md §40):
- **Fixed:** a push copies an argument that is the container's own element before the container grows, and leaves
  that element with no text (S1). `jnt_<type>_clone` is added for the eight owning types (S2). Reserves and texts past
  2⁶² are refused (S3, S4). The readers check every push (S5). The docs are fixed (S6).
- **Proof:** `tests/soorat.tcyr` has 172 assertions in both tiers (from 123). 65 new `clone` rows pass (the corpus is
  177,234, the earlier soorat rows an exact prefix). The fuzz harness clones and pushes aliased under `--poison=ab`.
  The audit's probes are clean.
- **Cost:** the aliased-push check is inline, so an ordinary push takes 2.0.0's path. Measured at about 2% on a
  loaded host; part 3 found 3% on a quiet one and moved the aliased case into a helper, which brought the push
  within noise of 2.0.0.
- **Gates:** `scripts/gates.sh` exits 0 in 683 s; the corpus is 177,234 rows on four targets; coverage 612 of 615 functions (99%). The first run failed `cyrius audit` on one line of the generated f64 suite past 120 columns,
  which the gates' own lint loop skipped: the loop now lints `src/f64/` and `tests/f64/` too (audit T2, early).

**2.0.1 part 1, 2026-12-03: the P(-1) audit** ([`audit-2.0.1.md`](audit-2.0.1.md)):
- **Method:** the 2.0.0 gate run and bench rounds as the sweep and baseline; four independent reviews of `src/` (the
  text layer, the math layer, soorat, the 22 modules), each against the Rust spec and CLAUDE.md, with probes; the
  tooling and docs by hand; the fuzz harness over 1,000,000 inputs with a new seed, and under `--poison=ab`.
- **Findings:** two memory-safety bugs in soorat (S1: a push of the container's own element reads freed memory; S2:
  no `_clone`, so assignment aliases and a second drop double-frees), a quadratic-time f32 JSON read on midpoint
  numbers (J1), hardening, divergence, doc and tooling items, and five bit-identical speedups. No transcription error
  in the 22 modules, and the correctly rounded functions agree with MPFR on 9.8 million more inputs.
- **Decisions proposed:** texts compare as their lossy Strings (J4); keep `rust-old/` through 2.1.0, then a committed
  extract replaces the tooling's reads (D3); document the out-pointer order (M2).
- **Roadmap:** 2.0.1 is the P(-1) release and M8 moves after it as 2.1.0; 2.0.0's shipped D11 items are checked.

**M7 part 4, 2026-12-03: release 2.0.0. M7 complete.**
- **Benchmarks:** `scripts/bench_record.py` (`--check` in the gates) proves all 56 of 1.2.0's criterion benches have a
  twin of the same name, and builds the record's M7 table from three pinned rounds. Cyrius / Rust: geometric mean
  12.7×, median 14×, 4.2× to 36.8× over the 51 rows Rust did not fold to 0 ns.
- **Version:** `VERSION` 2.0.0, and `dist/jantu.cyr` regenerated with it. The CHANGELOG's section is `[2.0.0] -
  2026-12-03`, with Breaking (the migration guide) and Removed sections; `[Unreleased]` is empty.
- **Gates:** `scripts/gates.sh` exits 0 in 654 s at 2.0.0, the twin check among its steps; the corpus is 177,169 rows on four targets; coverage 596 of 599 functions (99%).

**M7 part 3, 2026-12-03** (ADR 005's class F (1) report; port-parity.md §39):
- **`scripts/oracle/libm_model.py`:** gen.py's f32 models with glibc's `expf`, `log1pf`, `sinf`, `cosf` and `powf`
  (ctypes) for MPFR's, as 1.2.0's `std` build calls them. Every module and the examples are regenerated and compared
  row by row; each glibc misrounding is traced to the module that met it.
- **Result on glibc 2.44:** 33 of 177,169 rows differ, by 1 or 2 ulp, all direct: math 11, midpoints 11, migration 8,
  signals, lifecycle and circadian 1 each. No flips, no session diverges, and the four examples print the same text.
  glibc misrounds `sinf` and `cosf` at about 1.7% of the arguments met, `powf` 0.37%, `expf` 0.025% and `log1pf` none.
- **Docs:** the report in ADR 005; the migration guide's and the README's accuracy sections state it.
- **Gates:** `scripts/gates.sh` exits 0 in 676 s, class F (1) among its steps (measured: 33 rows); the corpus is 177,169 rows on four targets; coverage 596 of 599 functions (99%).

**M7 part 2, 2026-12-03:**
- **Migration guide:** `docs/guides/migration-2.0.md`, ADR 002's rows as a consumer meets them: names, f32 results
  and habits, records, slices, enums and integers, the four D11 behaviour changes, soorat, JSON and Debug, errors,
  logging, accuracy, platforms.
- **Rewritten for Cyrius:** the README (modules, the bundle, a quick start, accuracy, platforms, principles),
  `docs/guides/getting-started.md` (the API's shapes, each with a snippet), `docs/architecture/README.md` (the layers,
  a call's data flow, the two tiers, the reference), `CONTRIBUTING.md` and `SECURITY.md` (attack surface, 2.0.x
  supported, 1.2.x frozen). This file's Source, Tests and Dependencies sections, last refreshed at M2.
- **Doc snippets:** `scripts/doc_snippets.py` (gates, CI) builds and runs every Cyrius block of the README and the
  guides: 14 of 14, warning-free. The values the comments claim were checked once against the port.
- **Gates:** `scripts/gates.sh` exits 0 in 612 s, the doc snippets among its steps; the corpus is 177,169 rows on four targets; coverage 596 of 599 functions (99%).

**M7 part 1, 2026-12-03** (port-parity.md §38):
- **Examples:** `docs/examples/basic.cyr`, `breeding.cyr`, `ecosystem.cyr` and `social_group.cyr` on `dist/jantu.cyr`,
  the same calls and text as 1.2.0's. `docs/examples/show.cyr` writes core::fmt's text.
- **Reference:** gen.py writes `docs/examples/<name>.expected` (125 lines) from its models; `EXAMPLE_SHA256` pins the
  Rust text they model. `scripts/examples.sh` (gates, CI) builds each warning-free and compares: 4 of 4 identical on
  the first run.
- **L13:** the stdlib's `fmt_float_buf` rounds every exact k + 0.5 down at 0 decimals (1.5 → `1.0`), and the examples
  print six values at `{:.0}`. `show.cyr`'s `fixed` stands in; a check of it agreed with Python's exact format on
  3,240 values. jantu's addendum to sharira's open cyrius issue is drafted.
- **Ledger:** `rust_test_ledger.py` lists the 4 examples with their ports and output (363 of 363 tests, 4 of 4
  examples).
- **Gates:** `scripts/gates.sh` exits 0 in 1,222 s, the examples among its steps (the machine was loaded: load average 13 to 14; the PE corpus took 233 s and the probes 250 s); the corpus is 177,169 rows on four targets; coverage 596 of 599 functions (99%).

**M6 part 3, 2026-12-03** (port-parity.md §37; ADR 002 row 6, as built): **M6 complete; every Rust test ported.**
- **JSON and Debug** of all nine soorat types: `jnt_<type>_to_json`, `_from_json`, `_debug`, byte-identical to
  serde_json and Rust's derived Debug. Texts write as `from_utf8_lossy` reads them, non-finite floats as `null`;
  readers build with blocks of their own and refuse with nothing kept. `JntSwarmField` gains `density_len` and
  `velocity_len` (1.2.0's derive does not tie them to `dimensions`).
- **Rows:** 254 codec rows (A), all on the first run; `soorat` has 969. The corpus is 177,169 rows on four targets.
- **Tests:** `tests/soorat.tcyr`, 123 assertions in both tiers: the last two Rust tests (`agent_field_serializes`,
  `serde_roundtrip_all_soorat_types`), refusals, cut texts, `null`, U+FFFD, every type's Debug in both forms, range
  ends, an inconsistent SwarmField, a 10,000-read soak.
- **Fuzz:** every soorat reader on the input, with a round trip; five seeds. **DCE:** `scripts/dce_check.py` (gates,
  CI): a consumer that never calls soorat drops all 99 of its functions.
- **Bench** (Cyrius only): 100 agents' JSON written and read back, 1.0 ms.
- **Bookkeeping:** soorat has 47 of 47 items; the surface diff is zero; the ledger has **363 of 363** tests ported.
- **Gates:** `scripts/gates.sh` exits 0 in 639 s, the DCE check among its steps; coverage 596 of 599 functions (99%).

**M6 part 2, 2026-12-03** (port-parity.md §36; ADR 002 row 6, as built):
- **`src/soorat.cyr`** gains AgentField of AgentViz, TerritoryMap of TerritoryRegion, MigrationPath, and SocialGraph of
  SocialNode and SocialEdge; **`src/soorat_shared.cyr`** holds the precision-free text copies and buffer growth. An
  element's `_new` copies its texts (any bytes, kept as given); a container grows by `_reserve` and `_push` (a move:
  the moved-from record keeps no text); `_len` / `_at` read; `_drop` frees what each owns; `_eq` is the derived
  `PartialEq`. Each Vec is a block behind a typed pointer field, which also keeps `cyrius test` free of the
  typed-pointer warning. Ids saturate into u32's range; the region's owner is a u64's word.
- **Rows:** 384 equality rows (A), all on the first run; `soorat` has 715. The corpus is 176,915 rows on four targets.
- **Tests:** `tests/soorat.tcyr`, 91 assertions in both tiers: the four structure tests, texts copied, moves, growth
  past every reserve, reads past the end, saturation, drops, a 10,000-cycle soak with no arena growth, and every
  type's equality (the f64 twins' `_eq` entered only here).
- **Fuzz** builds each structure from the input's bytes. **Bench** (Cyrius only): an AgentField of 1,000 agents built
  and dropped, 153 µs.
- **Bookkeeping:** soorat has 20 of 47 items (the 27 left are the JSON and Debug derives); the ledger has 361 of 363
  tests ported (the two left are the JSON's).
- **Gates:** `scripts/gates.sh` exits 0 in 633 s; coverage 540 of 543 functions (99%). The first run failed the probe
  gate: P5 included `src/soorat.cyr` without the new shared file, and the gate allows its build no warnings.

**M6 part 1, 2026-12-03** (port-parity.md §35; ADR 002 row 6, as built):
- **`src/soorat.cyr`** (the f32 tier): `JntSwarmField` in the caller's storage with freelist buffers (`fl_calloc`,
  sized by `sizeof(f32)`), `jnt_swarm_field_from_agents` (1.2.0's `axis_cells`, cap, checked product and out-of-grid
  rules; Err(`JNT_ERR_OUT_OF_MEMORY`) on a failed allocation, never an abort), `jnt_swarm_field_drop`, `_cells`,
  `_density_at`, `_velocity_at` (NaN past the field) and the derived equality `jnt_swarm_field_eq`.
- **Rows:** `soorat` has 331 (class B), all at 0 ulp, the `MAX_CELLS` grids among them, each checking every empty
  cell is +0. The corpus is 176,531 rows on four targets.
- **Tests:** `tests/soorat.tcyr`, 51 assertions: the nine SwarmField tests and the doc example, the accessors, the
  drop, the equality's NaN rule, a negative subnormal landing in cell 0, the cap from either axis, and a 10,000-cycle
  soak that reuses the same blocks with no arena growth; its f64 twin passes.
- **Fuzz** builds a field from the input's bits (about 1,400 non-empty of 50,000). **P5** gains the module's full
  field, cap and soak (§4.3), gated on native ELF for the address space.
- **Bookkeeping:** soorat has 4 of 47 items, the other 43 listed for parts 2 and 3; the ledger has 357 of 363 tests
  ported, the 6 left listed for parts 2 and 3.
- **Bench:** `soorat/swarm_field_1000_agents_64x64` 126 µs (Rust 7.07 µs; 143 µs as transcribed, before the
  `max_density` fold moved to occupied cells only, the same bits).
- **Gates:** `scripts/gates.sh` exits 0 in 653 s (the `MAX_CELLS` rows and P5's module checks on every target add
  about two minutes); coverage 450 of 453 functions (99%).

**The M5 exit, 2026-12-03** (port-parity.md §34): port plan §6.2's scenarios for M5's modules, as M3's and M4's.
- **circadian** (716 rows): the daily activity waveform (Aschoff; Daan & Aschoff), a sample a minute (36, class C):
  diurnal peaks once at noon, nocturnal at midnight, crepuscular twice at dawn and dusk, cathemeral flat; the mean is
  1 − amplitude/2. Entrainment to a light cycle (Aschoff; Pittendrigh & Daan), day by day on `zeitgeber_correction`
  (672 class T rows, 8 B): a clock settles at the phase angle light + (24 − τ)/rate and keeps slipping outside the
  range of entrainment, whose edges 24/(1 ∓ rate/2) the first failing periods bracket at four rates.
- **migration** (15 rows, class C): the two-peak year (Gwinner; Berthold). The obligate urge peaks on days 91 and 274
  and bottoms at the solstices, its passage seasons above the others, its mean 0.2 + 0.8·(2/π); the condition-driven
  strategies follow no calendar.
- **Rows and tests:** 731 rows, all ok on the first run, every earlier row unchanged (the committed generator's rows
  are a prefix of the new ones); the corpus is 176,200 rows on four targets. The suites gain the scenario tests in
  both tiers: circadian 118 assertions, migration 106.
- **M5 totals:** three modules, all 51 of their Rust tests (41 unit, 10 doc), 8 of 8 benches, bhava's alertness shape
  (232 rows), the binary32 sin's and cos's fast path (P15), and 731 scenario rows. The ledger has 347 of 363 tests
  ported, the 16 left all soorat's.
- **Gates:** `scripts/gates.sh` exits 0 in 529 s; coverage 438 of 441 functions (99%).

**M5 part 3, 2026-12-03** (port-parity.md §33):
- **`src/bridge.cyr`** (the f32 tier; no shared or data file): the eight conversions, `target_to_direction`,
  `group_spread_to_arrival_radius` (the correctly rounded `sqrt`, the group size saturated into u32's range),
  `canopy_to_concealment`, `food_to_foraging_weight`, `temperature_to_activity_scale` (the correctly rounded `exp`,
  both cut-offs inclusive), `precipitation_to_shelter_urgency`, `locomotion_to_footstep_params` and
  `threat_to_alarm_intensity`. An `[f32; 3]` is three consecutive values behind a pointer, and the footstep pair a
  `JntFootstepParams` record through an out-pointer (ADR 002 rows 4 and 5, as built).
- **Rows:** `bridge` has 3,488, all at 0 ulp: `temperature_to_activity_scale` 834 (C), the other seven 2,654 (B). The
  corpus is 175,469 rows on four targets.
- **Tests:** `tests/bridge.tcyr`, 45 assertions: bridge.rs's eleven tests, the direction into its own target, the
  saturated size, the clamps' NaN and −0, the temperature curve's peak, symmetry and cut-offs, the rain's −0, and the
  footsteps' edges; its f64 twin passes.
- **Fuzz:** every conversion on the input's bits: the aliased direction, the radius at least the spread, every
  bounded answer within [0, 1] (NaN only for a NaN input; never for the temperature), the footstep rules.
- **Bookkeeping:** bridge has 8 of 8 items; the ledger has 347 of 363 tests ported, the 16 left all soorat's (M6).
  M5 has all 51 of its tests and all 8 of its benches.
- **Bench:** `temperature_to_activity_scale` 46 ns (Rust 3), `precipitation_to_shelter_urgency` 9 ns (Rust 0),
  `locomotion_to_footstep_params` 13 ns (Rust 1).
- **Gates:** `scripts/gates.sh` exits 0 in 545 s; coverage 438 of 441 functions (99%).

**M5 part 2, 2026-12-03** (port-parity.md §32):
- **`src/migration.cyr`** (the f32 tier) and **`src/migration_shared.cyr`** (MigrationStrategy, Season, MigrationPhase
  and NavigationMethod, their codecs and Debug, `season_from_day`): `migratory_urge`, its seasonal pulse
  |sin(TAU·day/365)| on the correctly rounded `sin`, and `migration_energy_cost`, mass to the −0.3 on the correctly
  rounded `powf`. The `u16` day saturates through the new `_jnt_sat_u16` (src/mathx.cyr; ADR 002 row 7, as built).
  The urge clamps the conditions only in the arms that read them: the same bits, 83–84 → 72 ns.
- **Rows:** `migration` has 2,964, all at 0 ulp: `migratory_urge` 1,914 and `migration_energy_cost` 568 (C),
  `season_from_day` 374 and the codecs (A). The corpus is 171,981 rows on four targets.
- **Tests:** `tests/migration.tcyr`, 83 assertions: migration.rs's fifteen tests and six doc tests, the obligate floor
  and two peaks, the saturated day, the NaN rules, the cost's flight, headwind and mass edges, every season boundary
  and the codecs; its f64 twin passes.
- **Fuzz:** the four enum readers; the urge within [0, 1] (NaN only for no variant or a NaN condition), the cost
  finite and ≥ 0 (NaN only for a NaN headwind) and the season a variant, on the input's bits.
- **Bookkeeping:** migration has 38 of 38 items; the ledger has 336 of 363 tests ported.
- **Bench:** `migratory_urge_obligate` 72 ns (Rust 6), `migration_energy_cost` 107–108 ns (Rust 6), each one
  correctly rounded `sinf` or `powf` on its fast path.
- **Gates:** `scripts/gates.sh` exits 0 in 513 s; coverage 422 of 425 functions (99%).

**The binary32 sin's and cos's fast path, 2026-12-03** (port-parity.md §4.11, ADR 003 as built), after M5 part 1:
`_jnt_cr_sinf` and `_jnt_cr_cosf` evaluate f(|x|) in binary64 to 2⁻⁴⁹ for 0 < |x| < 2²⁰. That is kimiya's
Cody–Waite reduction (no binary32 below 2²⁰ lies within 2⁻²⁷·⁸ of a multiple of π/2) and its sin/cos table with short
polynomials. They narrow the value when it is more than 1,024 binary64 ulps from a binary32 midpoint, else take the
exact path. Probe P15 compared all 2³² arguments of each with the exact path: 0 differ, largest error 3 ulps, about
2,000 fallbacks each. `sinf` and `cosf` 94–96 → 44–46 ns; circadian's `activity_level` 123–128 → 70–71 ns. The probe
gate runs a strided sample of each on three targets; every golden row is unchanged. Every binary32 transcendental now
has a proven fast path. `scripts/gates.sh` exits 0 in 532 s.

**M5 part 1, 2026-12-03** (port-parity.md §31):
- **`src/circadian.cyr`** (the f32 tier), **`src/circadian_shared.cyr`** (ActivityPattern, its codec and Debug, the
  clock's field names) and the generated **`src/circadian_data.cyr`** (`new`'s 24.0, 0.0 and 0.7): CircadianClock
  (`new`, `activity_level` on the correctly rounded `cos` with Rust's f32 TAU and PI, `drive_modifier`) with its codec
  and Debug, and `zeitgeber_correction` with 1.2.0's fast path and full reduction both (Rust's `%` as the exact
  `_jnt_fmod`). No D11 change.
- **Rows:** `circadian` has 4,870, all at 0 ulp: `activity_level` 2,416 and `drive_modifier` 688 (C),
  `zeitgeber_correction` 1,671 (B, ±half a period and cumulative hours among them), the defaults and codecs (A).
  bhava's `alertness_from_activity`: 232 rows appended (`bhava.tsv` 2,454, the earlier rows unchanged). The corpus is
  169,017 rows on four targets.
- **Tests:** `tests/circadian.tcyr`, 90 assertions: circadian.rs's fifteen tests and four doc tests, the curve's exact
  peak and trough, the diurnal and nocturnal mirror, the zeitgeber at ±half and on cumulative hours, and the codecs;
  its f64 twin passes. `tests/bhava.tcyr` gains bhava's two alertness tests and its doc example (92 assertions).
- **Fuzz:** the clock's round trip asks only for finite numbers (an infinite one, as `1e39` reads, writes `null`), and
  FitnessTraits' (M4 part 5) now asks the same, as the other as-written readers' do.
- **Bookkeeping:** circadian has 16 of 16 items; the ledger has 315 of 363 tests ported.
- **Bench** (load 5): `activity_level` 123–128 ns (Rust 2), `drive_modifier` 126–132 ns (Rust 5), each a correctly
  rounded `cosf`, which has no fast path yet; `zeitgeber_correction` 18–19 ns (Rust 2).
- **Gates:** `scripts/gates.sh` exits 0 in 503 s; coverage 405 of 408 functions (99%).

**M4 exit part 2, 2026-12-03** (port-parity.md §30): port plan §6.2's foraging scenarios, as part 1's.
- **foraging** (136 rows): optimal diet (MacArthur & Pianka; Charnov's prey model). The diet narrows from three prey
  to one as the best grows common, an excluded prey stays out however common (the zero-one rule), and the diet has the
  best rate of any ranked prefix; at Charnov's indifference point rounding decides, and the suite asserts off it. The
  marginal value theorem (Charnov): longer journeys mean longer stays (4 … 25 ticks), faster depletion shorter, the
  patch's richness alone nothing, and the leaving tick maximises the long-term rate.
- **landscape** (240 rows, class C): giving-up densities on the landscape of fear (Brown; Laundré et al.), rising with
  distance from refuge and falling with cover; hunger keeps a forager at it.
- **coevolution** (30 rows): Holling's type II, exactly half the ceiling at 1/(a·h), 1000/1001 of it and of the linear
  response a thousandfold either side.
- **Rows and tests:** 406 rows, all ok on the first run; the corpus is 163,915 rows on four targets. The suites gain
  the scenario tests (foraging 64 assertions, landscape 46, coevolution 101), each passing in both tiers.
- **M4 totals:** seven modules, all 113 of their Rust tests and the last integration test ported, 20 of 20 benches,
  bhava's landscape and genome shapes (210 rows), the binary32 log1p's and pow's fast paths (P13, P14), and 910
  scenario rows. The ledger has 296 of 363 tests ported.
- **Gates:** `scripts/gates.sh` exits 0 in 484 s; coverage 388 of 391 functions (99%).

**M4 exit part 1, 2026-12-03** (port-parity.md §29): port plan §6.2's scenarios for gametheory, lifecycle and
mating, as the M3 exit's: scripts over the port's functions, rows appended to each module's file (the earlier rows
unchanged) and the literature's properties asserted in both tiers.
- **gametheory** (416 rows): the hawk–dove ESS by replicator dynamics (Maynard Smith & Price), reaching V/C within
  10⁻⁶ from either side with w_H − w_D exactly 0 there; the bourgeois ESS (Maynard Smith & Parker), uninvadable by
  hawks and doves while V < C and better than the mixed ESS; the war of attrition (Enquist & Leimar), shortening with
  asymmetry; the producer–scrounger equilibrium at Vickery's 1 − share − 1/G, within a step.
- **lifecycle** (45 rows, class C): Kleiber's ¾ law, doubling the mass multiplying the rate by 2^0.75 within an ulp;
  the mass-specific rate falling with size; heartbeats per lifetime 2,000 at every size (Levine).
- **mating** (43 rows): Zahavi's handicap, the best display rising with condition (0.40 to 0.60 at weight 4).
- **Rows and tests:** 504 rows, all ok on the first run; the corpus is 163,509 rows on four targets. The suites gain
  the scenario tests (gametheory 82 assertions, lifecycle 46, mating 77), each passing in both tiers.
- **Gates:** `scripts/gates.sh` exits 0 in 483 s; coverage 388 of 391 functions (99%).

**The binary32 pow's fast path, 2026-12-03** (port-parity.md §4.10, ADR 003 as built), after part 7:
`_jnt_cr_powf` evaluates x^y in binary64 to 2⁻⁵⁰ for x > 0 and y ≠ 0 finite with a normal binary32 result. ln x is a
double-double on kimiya's table, y·ln x has an exact high part, and e^t comes from kimiya's exp table. It narrows the
value when it is more than 1,024 binary64 ulps from a binary32 midpoint, else takes the exact path. Probe P14 compared
every binary32 x at 0.75, 0.25, −0.25, −0.3, 0.5 and 2, and 2³⁰ seeded pairs, with the exact path: 0 differ, largest
error 1 ulp. `powf` 145 → 88–89 ns, lifecycle's laws 157–165 → 96–97 ns. The probe gate runs samples of both modes
on three targets; every golden row is unchanged. `scripts/gates.sh` exits 0 in 447 s.

**M4 part 7, 2026-12-03** (port-parity.md §28):
- **`src/lifecycle.cyr`** (the f32 tier) and **`src/lifecycle_shared.cyr`** (LifeStage, its codec and Debug):
  `allometric_scale` (0 for a NaN or non-positive mass, else `constant · powf(mass, exponent)` on the correctly
  rounded `powf`) and Kleiber's three laws at lifecycle.rs's exponents 0.75, 0.25 and −0.25. No D11 change.
- **Rows:** `lifecycle` has 2,957, all at 0 ulp: `allometric_scale` 1,208 and each Kleiber law 572 (C), LifeStage's
  codec and Debug (A). The corpus is 163,005 rows on four targets.
- **Tests:** `tests/lifecycle.tcyr`, 38 assertions: lifecycle.rs's six tests and five doc tests, the guard, the
  power's special cases and exact powers of 16; its f64 twin passes. `tests/integration.tcyr` gains
  `allometric_scaling_consistency`: all six of 1.2.0's integration tests run.
- **Bookkeeping:** lifecycle has 14 of 14 items; the ledger has 296 of 363 tests ported; M4's seven modules have all
  113 of their tests and all 20 of their benches.
- **Bench** (load 3–5): the three laws 157–165 ns (Rust 5), each one correctly rounded `powf` (159 ns, P9), which has
  no fast path yet.
- **Gates:** `scripts/gates.sh` exits 0 in 535 s; coverage 388 of 391 functions (99%).

**`#inline` and the clamp helpers, 2026-12-03** (`docs/benchmarks-rust-v-cyrius.md`), after part 6: cyrius 6.7.18
refuses `#inline` on `_jnt_max` and `_jnt_min` (an `if`), `_jnt_clamp` (three parameters) and `_jnt_clamp01` (over 32
tokens), each with a warning. A branch-free max and min that `#inline` takes gives the same bits (every suite and all
160,048 rows pass) but no net gain in interleaved pinned rounds (`war_of_attrition_duration` 18 → 15 ns,
`producer_payoff` 30–31 → 33–34 ns), so it is not kept. Clamps written in place give the same bits and halve
`trait_pressure` (25 → 14–15 ns) and `crossover` (146 → 64 ns); that waits on the cyrius issue, whose jantu addendum
now carries these numbers. `src/` is unchanged.

**M4 part 6, 2026-12-03** (port-parity.md §27, ADR 002 row 11 as built):
- **`src/genetics.cyr`** (the f32 tier), **`src/genetics_shared.cyr`** (the field names) and the generated
  **`src/genetics_data.cyr`** (default_genome's ten literals, each nested `HeritableTrait::new(g, h)` expanded by
  `gen.py` after checking `new` stores both through a [0, 1] clamp): HeritableTrait (`new`, `phenotype`) and
  BehavioralGenome (`default_genome`, `Default`, five nested traits) with their codecs and Debug, `inherit_trait`,
  `crossover` (into `*out`, which may be a parent) and `genome_fitness` (both sums from Rust's −0.0 seed), in
  genetics.rs's order; each `&[f32; 5]` is a pointer to five values.
- **The D11 change:** HeritableTrait's reader clamps both fields, and BehavioralGenome's reads its traits through it
  (row 11).
- **Rows:** `genetics` has 3,532, all at 0 ulp: `phenotype` 1,328, `inherit_trait` 1,179, `genome_fitness` 490 (the
  −0.0 seed pinned by three), `new` 225, `crossover` 206 (B), the defaults and both types' codecs and Debug (A). bhava's
  `trait_seeds_from_genome`: 139 rows appended (`bhava.tsv` 2,222, the earlier rows unchanged). The corpus is 160,048
  rows on four targets.
- **Tests:** `tests/genetics.tcyr`, 50 assertions: genetics.rs's eleven tests and five doc tests, the clamps and NaN
  paths, the defaults, crossover into a parent, fitness's guards and seed, and the nested codecs; its f64 twin passes.
  `tests/bhava.tcyr` gains bhava's four genome tests, its TraitSeeds round trip and its doc example (88 assertions).
- **Bookkeeping:** genetics has 15 of 15 items; the ledger has 284 of 363 tests ported.
- **Bench** (load 5–6): `crossover` 160–173 ns (Rust 4), `genome_fitness` 124–146 ns (Rust 5), most of it calls to
  the clamp helpers.
- **Gates:** `scripts/gates.sh` exits 0 in 493 s; coverage 377 of 380 functions (99%).

**M4 part 5, 2026-12-03** (port-parity.md §26):
- **`src/mating.cyr`** (the f32 tier) and **`src/mating_shared.cyr`** (MatingSystem and CourtshipPhase, their codecs
  and Debug, FitnessTraits' field names): FitnessTraits (`attractiveness`) with its codec and Debug, `mate_acceptance`
  (the competition saturated into u32's range, its threshold raised on the correctly rounded `ln_1p`), `display_cost`
  and `selection_pressure` (on the correctly rounded `ln_1p`), in mating.rs's order. No D11 change: FitnessTraits'
  reader takes values as written.
- **Rows:** `mating` has 2,444, all at 0 ulp: `mate_acceptance` 1,196 (C, the threshold one step below, at and above
  the attractiveness), `selection_pressure` 379 (C, through both of the log1p's paths), `attractiveness` 386 (B),
  `display_cost` 356 (B), the three types' codecs and Debug (A). The corpus is 156,377 rows on four targets.
- **Tests:** `tests/mating.tcyr`, 74 assertions: mating.rs's twelve tests and six doc tests, the top candidate's
  attractiveness of exactly 1, acceptance at its edges (no room, NaN, saturated and negative counts), the cost's and
  pressure's guards and NaN paths, and the codecs; its f64 twin passes.
- **Bookkeeping:** mating has 27 of 27 items; the ledger has 268 of 363 tests ported.
- **Bench** (load 2–4): `attractiveness` 15 ns (Rust 1), `mate_acceptance` 79 ns (Rust 9), `display_cost` 20 ns
  (Rust 1), `selection_pressure` 41 ns (Rust 4).
- **Gates:** `scripts/gates.sh` exits 0 in 445 s; coverage 351 of 354 functions (99%).

**M4 part 4, 2026-12-03** (port-parity.md §25, ADR 002 row 11 as built):
- **`src/coevolution.cyr`** (the f32 tier) and **`src/coevolution_shared.cyr`** (EcologicalRole and ArmsRaceTrait,
  their codecs and Debug, TraitMatchup's field names): TraitMatchup (`new`'s clamps, the two advantages on Rust's
  NaN-dropping max) with its codec and Debug, `trait_pressure`, `red_queen_balance`, `encounter_rate` and
  `functional_response_type2` (the handling time floored by Rust's max), in coevolution.rs's order.
- **The D11 change:** TraitMatchup's reader clamps both traits to [0, 1] after reading all three fields (row 11).
- **Rows:** `coevolution` has 3,973, all at 0 ulp: `trait_pressure` 1,275, `encounter_rate` 1,130,
  `functional_response_type2` 600 (B, Holling's curve to saturation), TraitMatchup's `new` 225 (A) and advantages
  225 + 225 (B), `red_queen_balance` 169 (B), the three types' codecs and Debug (A). The corpus is 153,933 rows on
  four targets.
- **Tests:** `tests/coevolution.tcyr`, 89 assertions: coevolution.rs's thirteen tests and seven doc tests, the
  constructor and reader clamps, −0, the NaN paths of every function, the infinite-density NaN of Holling's formula,
  and the codecs; its f64 twin passes.
- **Bookkeeping:** coevolution has 29 of 29 items; the ledger has 250 of 363 tests ported.
- **Bench** (load 4): `trait_pressure` 24–26 ns (Rust 1), `functional_response_type2` 14–15 ns (Rust 1).
- **Gates:** `scripts/gates.sh` exits 0 in 474 s; coverage 331 of 334 functions (99%).

**M4 part 3, 2026-12-03** (port-parity.md §24, ADR 002 row 9 as built):
- **`src/gametheory.cyr`** (the f32 tier) and **`src/gametheory_shared.cyr`** (ContestStrategy, its codec and Debug):
  `hawk_dove_ess`, `hawk_dove_payoff` (Rust's bools as any nonzero i64), `bourgeois_payoff`,
  `war_of_attrition_duration` (Rust's min dropping a NaN) and `producer_payoff` (the group saturated into u32's range
  and floored at 1, the scroungers floored by Rust's max), in gametheory.rs's order.
- **The D11 change:** `bourgeois_payoff(is_owner, resource_value)` drops 1.2.0's unused `_contest_cost` (row 9).
- **Rows:** `gametheory` has 3,157, all at 0 ulp: `war_of_attrition_duration` 1,065, `producer_payoff` 1,055 (B,
  groups to u32's maximum and past it), `hawk_dove_ess` 596 (B, the value at, below and above the cost),
  `hawk_dove_payoff` 392 (B), `bourgeois_payoff` 28 (A), ContestStrategy's codec and Debug. The corpus is 149,960
  rows on four targets.
- **Tests:** `tests/gametheory.tcyr`, 50 assertions: gametheory.rs's thirteen tests and six doc tests, the ESS at V =
  C and with NaN, the bools, the floors, the group's floor and saturation, and the codec; its f64 twin passes.
- **Bookkeeping:** gametheory has 12 of 12 items; the ledger has 230 of 363 tests ported.
- **Bench** (load 3): `hawk_dove_ess` 11 ns (Rust 1), `war_of_attrition_duration` 18 ns (Rust 1), `producer_payoff`
  31 ns (Rust 2).
- **Gates:** `scripts/gates.sh` exits 0 in 463 s; coverage 305 of 308 functions (99%).

**The binary32 log1p's fast path, 2026-12-03** (port-parity.md §4.9, ADR 003 as built), between M4's parts:
`_jnt_cr_log1pf` evaluates ln(1 + x) in binary64 to 2⁻⁴⁸ (a degree-6 series below |x| = 2⁻⁸, kimiya's ln reduction and
table with a degree-5 polynomial above) and narrows it when it is more than 1,024 binary64 ulps from a binary32
midpoint, else takes the exact path. Probe P13 compared all 2³² binary32 arguments with the exact path: 0 differ,
largest error 5 ulps, 5,771 fallbacks. `log1pf` 98–99 → 35–37 ns, `landscape/perceived_risk` 139–147 → 67–68 ns. The
probe gate runs a 10⁶ sample on three targets; every golden row is unchanged. `scripts/gates.sh` exits 0 in 438 s.

**M4 part 2, 2026-12-03** (port-parity.md §23):
- **`src/landscape.cyr`** (the f32 tier) and **`src/landscape_shared.cyr`** (HabitatType, its codec and Debug):
  `perceived_risk` (`density · (1 − cover·0.8) + 0.3·ln_1p(distance)` over `1 +` itself, on the correctly rounded
  `ln_1p`; a NaN density or distance counts as 0 through Rust's max), `fear_foraging_efficiency`, `group_dilution`
  (the group saturated into u32's range, floored at 1, over the correctly rounded square root) and
  `net_habitat_value`, in landscape.rs's order. No D11 change.
- **Rows:** `landscape` has 2,001, all at 0 ulp: `perceived_risk` 920 (C, against MPFR's `log1pf`),
  `fear_foraging_efficiency` and `net_habitat_value` 356 each, `group_dilution` 340 (B, every group of 1 to 100 among
  them), HabitatType's codec and Debug. bhava's `stress_from_landscape` adds 71 rows, alone and fed `perceived_risk`
  (`bhava::flow::landscape_stress`; `bhava.tsv` 2,083, its earlier rows unchanged). The corpus is 146,803 rows on
  four targets.
- **Tests:** `tests/landscape.tcyr`, 43 assertions: landscape.rs's nine tests and five doc tests, perceived risk's
  floors and exact zero at a refuge, the clamps, dilution's floor, exact 1/√4 and saturated groups, and HabitatType's
  codec; its f64 twin passes. `tests/bhava.tcyr` gains bhava's 3 landscape tests and doc example (69 assertions).
- **Bookkeeping:** landscape has 13 of 13 items; the ledger has 211 of 363 tests ported.
- **Bench** (load 4–5): `perceived_risk` 139–147 ns (Rust 6; the correctly rounded `log1pf` is about 100 ns of it,
  P9), `fear_foraging_efficiency` 24 ns (Rust 1), `group_dilution` 24 ns (Rust 4).
- **Gates:** a PE corpus run that exits 0 without its parity summary now runs once more, named in the log: the first
  run of this part's gates lost the tail of that output under wine (every file passing), as M3 part 5's had, and three
  PE runs alone gave the full summary. `scripts/gates.sh` then exits 0 in 468 s (the retry not needed); coverage 292 of
  295 functions (98%).

**M4 part 1, 2026-12-03** (port-parity.md §22):
- **`src/foraging.cyr`** (the f32 tier) and **`src/foraging_shared.cyr`** (PreyItem's field names): PreyItem's
  `profitability` (0 for a handling time ≤ 0), `should_pursue`, `should_leave_patch`, `giving_up_density` and
  `vigilance_fraction`, in foraging.rs's order. The vigilance's group size, a u32, is an i64 saturated into u32's range
  and floored at 1; its dilution `1/√n` takes the correctly rounded square root. No D11 change.
- **Rows:** `foraging` has 3,598, all at 0 ulp: `should_pursue` 1,354 (B, near ties at the profitability),
  `vigilance_fraction` 976 (B, every group of 1 to 100 among them), `giving_up_density` 707, `profitability` 325 (B),
  `should_leave_patch` 169 (A), PreyItem's codec and Debug. The corpus is 144,731 rows on four targets.
- **Tests:** `tests/foraging.tcyr`, 45 assertions: foraging.rs's ten tests and five doc tests, profitability's guard,
  the two choices at a tie and with NaN, the density's clamps, vigilance's floor, its exact 1/√4 and saturated groups,
  and PreyItem's codec; its f64 twin passes. The fuzz harness reads every input as a PreyItem and runs the density and
  vigilance on its bits.
- **Bookkeeping:** foraging has 9 of 9 items; the ledger has 197 of 363 tests ported.
- **Bench** (load 3): `should_pursue` 8 ns (Rust 0), `giving_up_density` 16 ns (Rust 1), `vigilance_fraction` 37 ns
  (Rust 2).
- **Gates:** `scripts/gates.sh` exits 0 in 414 s; coverage 281 of 284 functions (98%).

**M3 exit, 2026-12-03** (port-parity.md §21):
- **Reference scenarios** (port plan §6.2), each scripted over the port's functions, pinned by rows appended to its
  module's file (the earlier rows unchanged), and asserted as properties in both tiers:
  - **Hamilton's rule** (Hamilton 1964): `kin::scenario::haldane`, the smallest paying benefit (36 rows), and
    `kin::scenario::alarm_threshold`, the smallest group an alarm call must warn (96). At a cost of 1 the act breaks
    even at "two brothers or eight cousins" (ties refuse), so it pays from 3 and 9; haplodiploid sisters pay sooner
    (2); Sherman's alarm calls need groups of 2, 2, 3, 5, 9 as relatedness falls from 1 to 1/8, more as lethality
    rises. At exact break-evens rounding decides, the same way in both tiers.
  - **Emotional contagion** (Hatfield et al. 1993): `contagion::scenario::hatfield`, 260 frames of one tick. An alarm
    in a resting group of eight spreads outward (onset at ticks 0, 1, 1, 3, 5, 8, 11, 15) and the group converges on
    fear; a high-ranked source reaches the far end at 13, a low-ranked one at 17; a weak alarm in a strongly calm group
    reaches no one and the source is calmed.
  - **Pheromone choice and quorum** (Goss et al. 1989, Deneubourg et al. 1990; Seeley & Visscher 2004, Franks et al.
    2003): `swarm::scenario::double_bridge`, 120 frames of ten ticks, and `swarm::scenario::quorum`, 270 decision
    ticks. The colony converges on the shorter branch (above 0.99 by tick 61), splits exactly evenly on equal ones,
    and escapes an early bias the sooner the faster its trails evaporate; a higher quorum decides later.
- **Rows:** 782 (B 402, T 380), all at 0 ulp. The corpus is 141,133 rows on four targets.
- **Tests:** `hamilton_scenario` in `tests/kin.tcyr` (58 assertions), `hatfield_scenario` in `tests/contagion.tcyr`
  (70), `double_bridge_scenario` and `quorum_scenario` in `tests/swarm.tcyr` (80); their f64 twins pass. Every
  property was checked on the binary32 and binary64 models first: the same values in both.
- **M3 totals:** seven modules, all 89 of their Rust tests and four integration tests ported, 14 of 14 benches, bhava's
  shapes over M3's types (692 rows), and the three reference scenarios. The ledger has 182 of 363 tests ported.
- **Gates:** `scripts/gates.sh` exits 0 in 432 s; coverage 265 of 268 functions (98%).

**M3 part 7, 2026-12-03** (port-parity.md §20, ADR 002 row 11 as built):
- **`src/signals.cyr`** (the f32 tier), **`src/signals_shared.cyr`** (SignalModality and SignalFunction, their codecs
  and Debug, Signal's field names) and the generated **`src/signals_data.cyr`** (`new`'s honesty): Signal's `new`,
  `signal_range` (its six factors, which gen.py reads from the spec's match), `signal_cost`, `detection_probability`
  (the sigmoid on the correctly rounded `expf`) and `receiver_response`, in signals.rs's order.
- **The D11 change:** Signal's reader clamps intensity and honesty to [0, 1] (row 11); `new` keeps 1.2.0's clamp, a
  NaN passing through. `signal_range` answers NaN for a modality that is no variant (1.2.0's match has no such case).
- **Rows:** `signals` has 4,270, all at 0 ulp: `detection_probability` 2,499 (C, against MPFR's `expf`; the sigmoid's
  middle among them), `receiver_response` 892, `signal_cost` 296, `signal_range` 102 (B), `new` 336 (A), the codecs and
  Debug. bhava's `mood_from_signal` adds 368 rows over signals as `new` makes them and with their honesty changed
  (`bhava.tsv` 2,012, its earlier rows unchanged). The corpus is 140,351 rows on four targets.
- **Tests:** `tests/signals.tcyr`, 78 assertions: signals.rs's thirteen tests and seven doc tests, the constructor
  against the reader, the six factors, the clamps, detection at the range and exactly 1/2 at the sigmoid's middle, and
  the codecs; its f64 twin passes. `tests/bhava.tcyr` gains bhava's 6 signal tests and doc example (64 assertions). The
  fuzz harness reads every input as the three types and runs detection, cost and response on its bits.
- **Bookkeeping:** signals has 31 of 31 items; the ledger has 182 of 363 tests ported, all 89 of M3's among them.
- **Bench** (load 3–5): `signal_range` 9 ns (Rust 1), `detection_probability` 72–73 ns (Rust 6; `expf` 25 ns).
- **Gates:** `scripts/gates.sh` exits 0 in 425 s; coverage 265 of 268 functions (98%).

**M3 part 6, 2026-12-03** (port-parity.md §19):
- **`src/territory.cyr`** (the f32 tier) and **`src/territory_shared.cyr`** (TerritoryMark's field names):
  TerritoryMark's `decay` (`(strength − rate).max(0)`, Rust's max dropping a NaN) and `is_active`, and
  `territorial_response` (both strengths floored by Rust's max), in territory.rs's order. No D11 change.
- **TerritoryMark:** its `[f32; 3]` position is three fields as Pheromone's; its owner id, a u64, is held as its 64-bit
  word, read from any JSON integer in u64's range (2⁶³ and up become negative words) and written and printed unsigned.
- **Rows:** `territory` has 1,582, all at 0 ulp: `territorial_response` 1,025 (B), `decay` 358 (B) and 96 session
  frames (T), `is_active` at 0.05, the codec and Debug with owners over u64's range. bhava's `mood_from_territorial`
  adds 75 rows, alone and fed `territorial_response` (`bhava::flow::territorial_mood`; `bhava.tsv` 1,644, its earlier
  rows unchanged). The corpus is 135,713 rows on four targets.
- **Tests:** `tests/territory.tcyr`, 34 assertions: territory.rs's five tests and two doc tests, decay's floor through
  NaN and a negative rate, the strict 0.05, the response's floors, and the codec over u64's whole range (a float,
  negative or overflowing owner refused); its f64 twin passes. `tests/integration.tcyr` gains `territory_lifecycle`
  (five of the six now ported; the last waits for lifecycle at M4). `tests/bhava.tcyr` gains bhava's 2 territorial
  tests and doc example (52 assertions). The fuzz harness reads every input as a TerritoryMark and runs decay and the
  response on its bits.
- **Bookkeeping:** territory has 7 of 7 items; the ledger has 162 of 363 tests ported.
- **Bench** (load 4): `territorial_response` 15 ns (Rust 1).
- **Gates:** `scripts/gates.sh` exits 0 in 427 s; coverage 243 of 246 functions (98%).

**M3 part 5, 2026-12-03** (port-parity.md §18):
- **`src/swarm.cyr`** (the f32 tier) and **`src/swarm_shared.cyr`** (SwarmBehavior and PheromoneType, their codecs
  and Debug, Pheromone's field names): Pheromone's `evaporate` and `is_detectable`, `path_selection_probability` (the
  sum from Rust's −0.0 seed over a `&[f32]`, 0 for a total ≤ 0) and `quorum_reached` (both counts saturated into
  u32's range), in swarm.rs's order. No D11 change.
- **Pheromone's position:** `[f32; 3]` is three fields, `position_x`, `position_y` and `position_z`, as garjan and
  bijli flatten theirs (struct fields cannot be arrays); the codec copies them through a local `f32[3]` into
  `src/json.cyr`'s and `src/debug.cyr`'s array helpers, so the document is serde's three-number array and Debug the
  nested list.
- **Rows:** `swarm` has 2,567, all at 0 ulp: `quorum_reached` 1,512 (B, near ties at the rounded share),
  `path_selection_probability` 466 (B), `evaporate` 332 (B) and 105 session frames (T, down to the subnormals), the
  codecs and Debug of the three types. The corpus is 134,056 rows on four targets.
- **Tests:** `tests/swarm.tcyr`, 70 assertions: swarm.rs's seven tests and five doc tests, evaporation's clamp and its
  decay below detection, path choice's edges and a sum whose order shows in either tier, the quorum's rounded share and
  saturated counts, and the codecs (a position of two or four numbers refused); its f64 twin passes.
  `tests/integration.tcyr` gains `swarm_decision_making`. The fuzz harness reads every input as the three types and
  runs path choice and the quorum on its bits.
- **Bookkeeping:** swarm has 25 of 25 items; the ledger has 154 of 363 tests ported.
- **Bench** (load 5): `path_selection_probability` 19–21 ns (Rust 3), `quorum_reached` 17–19 ns (Rust 1).
- **Gates:** `scripts/gates.sh` exits 0 in 386 s; coverage 231 of 234 functions (98%). The first run's PE corpus was
  cut off by wine after the `json` module at a load of 7, with nothing failed; the PE corpus alone and then the full
  gates passed on the rerun.

**M3 part 4, 2026-12-03** (port-parity.md §17):
- **`src/pack.cyr`** (the f32 tier) and **`src/pack_shared.cyr`** (HuntPhase, its codec and Debug):
  `hunt_success_probability` (`1 − expf(−0.3·n)` over the difficulty floored by Rust's max plus 0.01, capped at
  0.95) and `food_share` (1.2.0's closed form), in pack.rs's order. Both pack sizes are i64s saturated into u32's
  range (ADR 002 row 7). No D11 change.
- **Rows:** `pack` has 2,600, all at 0 ulp: `hunt_success_probability` 596 (C, against MPFR's `expf`), `food_share`
  1,970 (B: every pack of 1 to 500 at the test's three ranks, sizes to u32's maximum and past it), HuntPhase's codec
  and Debug. The corpus is 131,489 rows on four targets.
- **Tests:** `tests/pack.tcyr`, 44 assertions: pack.rs's eight tests and three doc tests (the closed form within 1e-4
  of the series, summed from −0.0, for every pack of 1 to 500), the hunt's edges (no pack, the exact cap, a NaN or
  infinite difficulty, saturated sizes), a whole pack's shares summing to 1, and the codec; its f64 twin passes.
  `tests/integration.tcyr` gains `alpha_predator_hunts_successfully`. The fuzz harness reads every input as a
  HuntPhase and runs both functions on its bits.
- **Bookkeeping:** pack has 12 of 12 items; the ledger has 141 of 363 tests ported.
- **Bench** (load 6): `hunt_success_probability` 52–57 ns (Rust 5), `food_share` 15–17 ns and `food_share_10000`
  15–16 ns (Rust 1 and 1: constant time in both).
- **Gates:** `scripts/gates.sh` exits 0 in 401 s; coverage 211 of 214 functions (98%).

**M3 part 3, 2026-12-03** (port-parity.md §16):
- **`src/kin.cyr`** (the f32 tier) and **`src/kin_shared.cyr`**: `hamiltons_rule`, `inclusive_fitness` and
  `should_alarm_call` in kin.rs's order; Relatedness, a unit struct (`struct JntRelatedness { }`, which the toolchain
  takes at size 0), its serde form `null` both ways (only `null` reads, as serde_json's unit struct) and its Debug its
  name. Its eight coefficients are M0's generated constants (ADR 002 row 17). The alarm call's group size is an i64
  saturated into u32's range (row 7). No D11 change.
- **Rows:** `kin` has 3,713, all at 0 ulp: `hamiltons_rule` 1,308 (B, near ties where the product rounds onto, below
  or above the cost), `should_alarm_call` 1,545 (B, group sizes to u32's maximum and past it, near ties),
  `inclusive_fitness` 841 (B), and the unit struct's codec and Debug. The corpus is 128,889 rows on four targets.
- **Tests:** `tests/kin.tcyr`, 44 assertions: kin.rs's nine tests and four doc tests, the eight coefficients, the
  rule at a tie and with NaN, the relatedness clamp, the group size at 0 and saturated, and the unit struct's codec;
  its f64 twin passes. The fuzz harness reads every input as a Relatedness and runs the rule and the alarm call on its
  bits.
- **Bookkeeping:** kin has 15 of 15 items (the 8 constants among them); the ledger has 129 of 363 tests ported.
- **Bench** (load 4): `hamiltons_rule` 6 ns (Rust 0), `should_alarm_call` 26 ns (Rust 1); inlining the rule into the
  alarm call gained nothing, so it stays a call.
- **Gates:** `scripts/gates.sh` exits 0 in 407 s; coverage 204 of 207 functions (98%).

**M3 part 2, 2026-12-03** (port-parity.md §15, ADR 002 rows 5 and 11 as built):
- **`src/contagion.cyr`** (the f32 tier) and **`src/contagion_shared.cyr`** (EmotionalState, its codec and Debug,
  Susceptibility's field names): Susceptibility (`new` with 1.2.0's clamps, `effective`), `emotional_influence`,
  `aggregate_pressure`, `contagion_transfer`, each in contagion.rs's operation order.
- **aggregate_pressure** takes a slice of `JntInfluence { state; magnitude }`, sums each state from +0 (`0.0_f32`)
  and ranks the totals as `max_by` does (the last of equals; a NaN total gives way). Its `Option` is the answer 1 with
  a `JntPressure` filled, or 0 for none; a state that is no variant answers −1 with nothing written. No D11 change.
- **The D11 change:** Susceptibility's reader clamps every field to [0, 1], as `new` does (row 11); `new` keeps
  Rust's clamp, a NaN passing through.
- **Rows:** `contagion` has 4,804, all at 0 ulp: `emotional_influence` 2,771 (B), `effective` 787 (B), `new` 687,
  `contagion_transfer` 300, `aggregate_pressure` 100 (ties, NaN, ±inf, cancelling and absorbing sums, the bench's
  20), the codecs and Debug. bhava's `mood_from_contagion` and `trust_from_cohesion` add 190 rows, among them
  `bhava::flow::` rows that feed them `aggregate_pressure`'s and `group_cohesion`'s answers as bhava documents
  (`bhava.tsv` 1,569, its earlier rows unchanged). The corpus is 125,176 rows on four targets.
- **Tests:** `tests/contagion.tcyr`, 64 assertions: contagion.rs's ten tests and five doc tests, the constructor
  against the reader, the codecs on short buffers and refused documents, the influence's range edges, the pressure's
  ties, NaN totals and a state that is no variant, and the transfer's clamp; its f64 twin passes. `tests/bhava.tcyr`
  gains bhava's 8 tests and 2 doc examples of the two shapes (46 assertions). The fuzz harness reads every input as
  both types and runs the influence, the transfer and the pressure on its bits.
- **Bookkeeping:** contagion has 17 of 17 items; the ledger has 116 of 363 tests ported.
- **Bench** (load 5): `emotional_influence` 26–29 ns (Rust 2), `aggregate_pressure_20` 115–168 ns (Rust 26).
- **Gates:** `scripts/gates.sh` exits 0 in 365 s; coverage 195 of 198 functions (98%).

**M3 part 1, 2026-12-03** (port-parity.md §14):
- **`src/social.cyr`** (the f32 tier) and **`src/social_shared.cyr`** (SocialRole, its codec and Debug):
  HierarchyPosition, clamped by its constructor and its validating reader, with `value`, the two predicates,
  `contest`, `eq` and `cmp`; `group_cohesion`, its sum left to right from Rust's −0.0 seed. No D11 change.
- **Slices:** `_jnt_at` / `_jnt64_at` and `_jnt_put` / `_jnt64_put` (`src/mathx.cyr`) read and set a slice's element.
  A tier module reads through `_jnt_at` (no 32-bit load may appear in one), and a caller's `var a: f32[N]` becomes
  `f64[N]` in the transform. `_jnt_at` is `#inline`, which makes `group_cohesion_100` 1.65 times faster.
- **Rows:** `social` has 6,207, all at 0 ulp: `contest` 4,879 (B, near ties among them), `group_cohesion` 697 (B,
  slices up to 1,000 long, sums whose order shows), the comparisons, the codecs and Debug. bhava's
  `dominance_from_rank` adds 59 rows, appended to `bhava.tsv` (1,379), its earlier rows unchanged. The corpus is
  120,182 rows on four targets.
- **Tests:** `tests/social.tcyr`, 82 assertions: social.rs's eight tests and three doc tests, the thresholds, the
  comparisons, the codecs on short buffers and refused documents, the contest's ties and NaN, the cohesion's edges,
  and a sum whose order shows in either tier; its f64 twin passes. `tests/integration.tcyr` gains `social_dynamics`;
  `tests/bhava.tcyr` gains bhava's 2 rank tests and doc example (30 assertions). The fuzz harness reads every input as
  both types and runs the cohesion and the contest on its bits.
- **Bookkeeping:** social has 25 of 25 items; the ledger has 101 of 363 tests ported.
- **Bench** (load 5): `hierarchy_contest` 7 ns (Rust 1), `group_cohesion_100` 278–284 ns (Rust 40; 461–474 ns before
  `_jnt_at` was inlined).
- **Gates:** `scripts/gates.sh` exits 0 in 455 s; coverage 176 of 179 functions (98%).

**M2 exit, 2026-12-02** (port-parity.md §13):
- **Reference scenarios** (port plan §6.2): allostatic load (McEwen & Stellar) as `stress::scenario::allostatic_load`,
  59 frames, and dual-process habituation (Groves & Thompson) as `habituation::scenario::dual_process`, 17 frames.
  Suite tests assert their properties in both tiers: `allostatic_load_scenario` in `tests/stress.tcyr` (now 61
  assertions) and `dual_process_scenario` in `tests/habituation.tcyr` (57).
- **bhava's call shapes:** bhava 2.0.0's six conversions over the M2 types, transcribed in `gen.py` and
  `tests/bhava_compat.cyr`, pinned by `tests/golden/bhava.tsv` (1,320 rows, its sessions among them).
  `tests/bhava.tcyr` runs bhava's 13 tests and 6 doc examples of them (25 assertions).
- **M2 totals:** five modules, 79 of 79 Rust tests and the first integration test ported, 13 of 13 benches twinned.
  The corpus is 113,916 rows on four targets.

**M2 part 5, 2026-12-02** (port-parity.md §12, ADR 002 row 11 as built):
- **`src/memory.cyr`** (the f32 tier), **`src/memory_shared.cyr`** (MemoryType, its codec and Debug, the field names)
  and the generated **`src/memory_data.cyr`** (`new`'s count). `reinforce` and `forget` are transcribed in
  memory.rs's order; `forget` and `social_recognition` take the correctly rounded `expf`.
- **The D11 change:** the MemoryTrace reader clamps strength to [0, 1] and valence to [−1, 1] as `new` does; 1.2.0
  kept whatever it read. `new` keeps 1.2.0's clamps exactly. Counts are i64s saturated into u32's range (row 7).
- **Rows:** `memory` has 8,881, all at 0 ulp: `reinforce` 2,210 (B), `forget` 3,464 (C), `social_recognition` 456 (C),
  572 session frames (T), and the rest. The corpus is 112,520 rows on four targets.
- **Tests:** `tests/memory.tcyr`, 71 assertions: memory.rs's fourteen tests and five doc tests, the reader's clamps,
  the counts, the 27,958 boundary (binary32 stalls there, binary64 does not: the suite checks each tier's behaviour),
  and the surface; its f64 twin passes. The fuzz harness reads every input as both types.
- **Bookkeeping:** memory has 24 of 24 items; the ledger has 89 of 363 tests ported.
- **Bench** (load 9): `reinforce` 24–25 ns (Rust 5), `forget` 58 ns (Rust 3), `social_recognition` 86–87 ns
  (Rust 5). Habituation re-run at the same load: `expose` 29–32, `decay` 74–88, `response_multiplier` 6 ns.

**M2 part 4, 2026-12-02** (port-parity.md §11, ADR 002 rows 7 and 18):
- **`src/habituation.cyr`** (the f32 tier), **`src/habituation_shared.cyr`** (the field names) and the generated
  **`src/habituation_data.cyr`** (the default parameters, `new`'s literals, and the count's `0` as the first shared
  integer `const`). `expose` and `decay` are transcribed in habituation.rs's order, `decay` on the correctly rounded
  `expf`; the sensitization ceiling D11 defers to 2.2 is not here.
- **Two port rules:** the u32 exposure count is an i64 saturated into u32's range (`_jnt_sat_u32`, row 7 as built);
  `expose`'s clamp by `habituation_max`, the one clamp of 97 whose bound is not a literal, runs its comparisons
  where 1.2.0 panics on a ceiling below 0 or NaN (row 18). No value 1.2.0 returns changes.
- **Rows:** `habituation` has 9,568, all at 0 ulp: `expose` 3,629 (B), `decay` 3,473 (C), 577 session frames (T), the
  thresholds, the two free functions and both structs' codecs and Debug. The corpus is 103,639 rows on four targets.
- **Tests:** `tests/habituation.tcyr`, 49 assertions: habituation.rs's eleven tests and four doc tests, the count's
  saturation, `expose` under a negative and a NaN ceiling, and the surface; its f64 twin passes. The fuzz harness
  reads every input as both structs and runs the updates under any parameters read.
- **Bookkeeping:** habituation has 18 of 18 items; the ledger has 70 of 363 tests ported; coverage 96%.
- **Bench** (re-run at M2 part 5, load 9): `expose` 29–32 ns (Rust 5), `decay` 74–88 ns (Rust 5),
  `response_multiplier` 6 ns (Rust 0).

**M2 part 3, 2026-12-02** (port-parity.md §10):
- **`src/survival.cyr`** (the f32 tier) and **`src/survival_shared.cyr`** (SurvivalState and ThreatResponse, their
  codecs and Debug). `select_threat_response` is transcribed exactly: its four scores, Rust's NaN-dropping max, and
  `max_by`'s later-wins rule on ties and NaN, which D11 leaves as it is.
- **Rows:** `survival` has 4,781, all ok: 4,723 trait sets (a grid of quarters with 74 ties at the top, an edge grid
  with NaN and ±inf, draws) and the enums' codecs and Debug. The corpus is 94,071 rows on four targets.
- **Tests:** `tests/survival.tcyr`, 41 assertions: survival.rs's six tests and three doc tests, the tie and NaN rule;
  its f64 twin passes. `tests/integration.tcyr` holds the first integration test, `fearful_fast_creature_flees`.
- **Bookkeeping:** survival has 20 of 20 items; the ledger has 55 of 363 tests ported (the integration test
  included); coverage 96%.
- **Bench:** `select_threat_response` 24–25 ns (Rust 2).

**M2 part 2, 2026-12-02** (port-parity.md §9, ADR 002 rows 5, 10 and 16 as built):
- **`src/instinct.cyr`** (the f32 tier), with **`src/instinct_shared.cyr`** (InstinctType, its codec and Debug, the
  field names):
  - DriveLevel, clamped in its constructor, its updates and its reader, with `eq` and `cmp` (Rust's `partial_cmp`,
    2 for `None`);
  - PriorityWeights with `default` and `for_type`;
  - Instinct with `new` and its two priority updates;
  - `dominant_instinct`, returning an index or −1, a NaN priority ranked lowest (D11).

  Each type has its serde codec and Debug.
- **Generated literals:** every module's `Default` and `new` literals are now `src/<module>_data.cyr`, written by
  `gen.py` from the spec's text in both tiers (`src/instinct_data.cyr`; stress's `new` moved to
  `src/stress_data.cyr`). `gen_f64.py` renames them in the f64 tier.
- **Rows:** `instinct` has 1,319, all at 0 ulp. The corpus is 89,290 rows on four targets.
- **Tests:** `tests/instinct.tcyr`, 78 assertions: instinct.rs's twelve tests and eight doc tests, and the surface. The
  f64 suite passes the same 78. The fuzz harness reads every input as each instinct type.
- **Bookkeeping:** instinct has 38 of 38 items; the ledger, 45 of 363 tests; coverage 96%.
- **Benches:** `drive_level_new` 12 ns (Rust 0), `update_priority` 20 ns (Rust 1), `dominant_instinct_9` 46 ns
  (Rust 4): clamp and call costs the compiler won't inline.

**The binary32 exp's fast path, 2026-12-02** (port-parity.md §4.8, ADR 003 as built), between M2's parts:
`_jnt_cr_expf` evaluates e^x in binary64 to 2⁻⁴⁵ (kimiya's reduction and table, a degree-3 polynomial) and narrows it
when it is more than 1,024 binary64 ulps from a binary32 midpoint, else takes the exact path. Probe P12 compared all
2³² binary32 arguments with the exact path: 0 differ, largest error 165 ulps, 2,038 fallbacks. `expf` 52 → 26 ns,
`stress/recover` 148 → 92 ns. The probe gate runs a 10⁶ sample on three targets.

**M2 part 1, 2026-12-02** (port-parity.md §8, ADR 005 as built):
- **`src/stress.cyr`**, the first f32-tier module: StressState with `new`, `default`, the two stateful updates
  (`apply_stressor`, `recover`, transcribed in stress.rs's operation order), the predicates and the impact;
  `stress_drive_modifier` and `immune_function`; StressState's serde codec and Debug.
- **`src/stress_shared.cyr`**: StressorType, its codec and Debug, and the field names. They are precision-free, so
  both tiers share one copy (ADR 005 as built; a new CLAUDE.md rule).
- **The f64 tier:** `gen_f64.py` writes `src/f64/stress.cyr` and `tests/f64/stress.tcyr`; the suite passes on the
  twin, and the gates compile the f64 tier (`gen_f64.py --build`), as the plan asks from M1.
- **Helpers** for every all-float struct and unit enum to come: `_jnt_jw_fields` / `_jnt_jr_fields` /
  `_jnt_fields_from_json` (with `_jnt64_` twins), `_jnt_jw_variant`, `_jnt_variant_from_json`, `_jnt_dbg_fields`,
  `_jnt_dbg_variant`.
- **Rows:** `stress` has 5,732, all at 0 ulp: `recover` (class C, 2,835), 604 session frames (class T), the codecs and
  Debug. The corpus is 87,971 rows.
- **Tests:** `tests/stress.tcyr`, 50 assertions: stress.rs's twelve tests and four doc tests, and the Cyrius surface.
  The f64 suite runs the same 50. The fuzz harness reads every input as a StressState and a StressorType.
- **Bookkeeping:** stress has 23 of 23 public items; the ledger has 25 of 363 tests ported; coverage 94%.
- **Benches** against 1.2.0's: `apply_stressor` 28 ns (Rust 3), `recover` 148 ns (Rust 20; 92 ns since the exp's
  fast path), `stress_drive_modifier` 11 ns (Rust 2). The cost is two correctly rounded `expf` calls and clamp calls
  the compiler won't inline (the benchmark record).

**M1 part 4, 2026-12-02** (port-parity.md §7, ADR 004 as built):
- **`src/debug.cyr`** (shared by both tiers), the primitives every `jnt_<type>_debug(sb, p, alt, depth)` writer is
  built from:
  - the `{:?}` of an f32 (`_jnt_dbg_num`) and an f64 (`_jnt64_dbg_num`, through `_jnt_fmt_f64_debug`, the form the
    vendored printer lacked);
  - core::fmt's struct, tuple and list builders, each value writing its own indentation from its depth (the
    PadAdapter's text);
  - an f32 array and a one-f32 newtype (`DriveLevel(0.5)`), in each tier.

  Every helper appends to the caller's buffer and returns the whole length. `JantuError` keeps its own writer.
- **Rows:** `debug` has 25,342: `{:?}` of 10,212 f32s and 15,046 f64s, and 84 layout rows on 1.2.0's Instinct,
  `DriveLevel`, arrays, Vecs nested three deep, and a struct of soorat's field kinds, each in both forms. The corpus
  is 82,239 rows.
- **Against rustc:** `scripts/oracle/debug_xcheck.py` (gates and CI) runs the models over pravash's recordings (rustc's
  `{:?}` of 2,565 f32s and 6,871 f64s; 49 structs in both forms) and selah's Display of 12,030 floats: 0 differences.
- **Tests:** `tests/debug.tcyr`, 34 assertions (the f64 form's bounds, empty shapes, three levels, short buffers).
  The fuzz harness adds the float Debug writers.
- **Also:**
  - `src/fmtf.cyr`'s generated header names its own ledger row, L12. It had carried selah's numbering, which read as
    jantu's L7.
  - `src/debug.cyr` joins `[lib]` and `gen_f64.py`'s shared files.
  - The probes give a PE run that wine truncated one named retry. It happened to P7 at a load average of 16.

**M1 part 3, 2026-12-02** (port-parity.md §6, ADR 004 as built):
- **`src/json.cyr`** (shared by both tiers), with `src/fmtf.cyr` now in `[lib]`:
  - **writers** of serde_json's text (floats, Strings, unsigned integers, bools, keys, unit variants, arrays) into the
    caller's buffer, returning the whole length; nothing allocates;
  - **readers**: pramana's pre-pass (`UPSTREAM(L7)`, with the long-exponent rewrite, L9) into bayan's tree, held in a
    4 KiB arena inside the caller's document storage or a freelist block released at close; serde's rules for
    structs (map and sequence forms), unit and newtype variants, Strings, unsigned integers, bools, fixed arrays;
  - **an exact f32 read**: the binary32 nearest the text, midpoints included (pravash's stand-in, `UPSTREAM(L10)`);
    an integer converts once;
  - `JantuError`'s codec: `jnt_error_to_json` (−1 for a code with no variant) and `jnt_error_from_json` (the text
    into the caller's buffer).
- **Rows:** `json` has 42,177 and `error` gains 390 (the codec both ways). The corpus is 56,897 rows, all ok on four
  targets.
- **Against serde_json:** `scripts/oracle/json_xcheck.py` (gates and CI) runs the models over 31,972 rows serde_json
  wrote and decided for selah, rasayan and pravash: 0 differences, and 5 rows mapped to bayan's known gaps in unread
  members.
- **Tests:** `tests/json.tcyr` (139 assertions: writers on a short buffer, the pre-pass, 1.x's document shapes, a
  midpoint found by its place, a million-digit mantissa, the size guard, a 10,000-read soak with the global heap
  unmoved); `tests/error.tcyr` gains `serde_roundtrip_jantu_error` and the codec's surface (109 assertions).
- **Fuzz:** the readers join the harness: of 50,000 inputs, 3,947 numbers read and re-read through their text, and
  1,171 `JantuError`s round-trip.
- **`gen_f64.py`:** a shared file's helper with no `_jnt64_` twin keeps its name in the f64 tier (`_jnt_jw_key`,
  `jnt_sb_on`); one with a twin is renamed to it. Self-tested.
- **Bookkeeping:** error has 11 of 11 items; the ledger has 9 of 363 tests ported, none pending at a later part;
  coverage 11 of 11 public functions.
- **Benches:** seven JSON rows in `tests/jantu.bcyr` (the benchmark record's M1 part 3).

**M1 part 2, 2026-12-02:**
- **`src/logging.cyr`** (shared by both tiers):
  - `jnt_log_try_init` reads `JANTU_LOG` with rasayan's grammar (ADR 002 row 13, as built) and sets sakshi's level
    once. A later call returns `Err(JNT_ERR_ALREADY_INITIALIZED)`, a new code (8), as 1.2.0's global subscriber
    refuses a second;
  - `jnt_log_init` does the same and never fails.

  jantu emits no events, so the filter decides only the host's level. `jantu=<level>` items are checked but set
  nothing, as in Rust (`jantu=debug` alone leaves the host OFF). A refused value warns once and applies `warn`.
- **Rows:** `logging` has 140, all ok. The corpus is 14,330 rows on four targets. `logging_xcheck.py` checks the 59
  read forms against Rust's filter through rasayan's measurement: all identical for the host's events (port-parity.md
  §5).
- **Tests:** `tests/logging.tcyr`, 75 assertions: logging.rs's `repeated_init_does_not_panic` and `try_init`'s doc
  test, every form by name, sakshi's level, and the refusal's warning through sakshi's emit hook.
- **Fuzz:** `tests/jantu.fcyr` runs 50,000 seeded inputs through `JANTU_LOG` and the text writers, under
  `--poison --bounds`.
- **Benches:** the reader takes about 143 ns, and `init` once installed about 5 ns.
- **Deps:** `result`, `sakshi` and `log` join `[deps]`, and `src/logging.cyr` joins `[lib]`.
- **Bookkeeping:**
  - surface parity: logging has 3 of 3 items;
  - the ledger: 8 of 363 tests ported;
  - coverage: 9 of 9 public functions executed.
- **Gates:** `scripts/gates.sh` exits 0 in 201 s, with the logging cross-check as a new step.

**M1 part 1, 2026-12-02:**
- **`src/error.cyr`** (shared by both tiers):
  - the `JNT_ERR_*` codes, in `JantuError`'s variant order (1–4), then `OUT_OF_MEMORY`, `DESERIALIZE` and
    `BUFFER_TOO_SMALL`;
  - `jnt_error_name` and `jnt_error_message`.
  - `JantuError`'s value is `JntError { code; text; len; }`, its text borrowed from the caller's storage. It has
    `jnt_error_new` and `jnt_error_eq`, thiserror's Display and the derived Debug (`{:?}`, `{:#?}`). Each writes into
    a caller's buffer through `jnt_sb_on`, never grows it, and returns the whole length (ADR 002 row 2, as built).
  - Rust's `{:?}` of a str is mastishk's `_debug_str` with jantu's prefix. The Grapheme_Extend ranges it needs are
    `src/ucd.cyr`, generated from a committed Unicode 17.0.0 extract (`UPSTREAM(L8)`; an addendum to mastishk's
    draft).
- **Rows:** `error` has 711, all ok. The corpus is 14,190 rows, all ok on ELF, `--bounds`, PE and aarch64.
- **Tests:**
  - `tests/error.tcyr`, 80 assertions: error.rs's `error_display` and `implements_core_error`, and `JantuError`'s doc
    test;
  - `tests/math.tcyr`, 17: math.rs's three tests on the correctly rounded binary32 path. Its paths test agrees bit
    for bit with the narrowed binary64 primitives at all 326 arguments.

  `serde_roundtrip_jantu_error` ports with the codec at part 3.
- **Bookkeeping**, in the gates and CI:
  - `scripts/surface_parity.py`: error has 9 of 11 items, and the 2 JSON codecs are listed for part 3;
  - `scripts/rust_test_ledger.py` (`docs/development/rust-test-ledger.md`): it counts all 363 tests, the 105 doc tests
    included, 6 of them ported.
- **Coverage** is now gated: 7 of 7 public functions executed. **Benches:** the error writers in `tests/jantu.bcyr`,
  recorded in `docs/benchmarks-rust-v-cyrius.md`, which this part starts. A str's Debug costs about 0.9 µs per
  non-ASCII char, in the stdlib's category lookup.
- **Gates:** `scripts/gates.sh` exits 0 in 160 s.

**M0 part 3, 2026-12-02** (in bites 3a–3e; `port-parity.md` §4):
- **Step 8, the gates:** `scripts/gates.sh` runs the reference checks, the corpus on x86_64 ELF, `--bounds`, PE (wine)
  and aarch64 (qemu) one target at a time (one summary line on all four), the probes, benches, fuzzing, coverage,
  fmt / lint / doc, the lock and `cyrius audit`. `cr_verify.py --quick` checks the vendored binary64 primitives against
  MPFR on all three targets. CI adds `vendor_fmtf.py --check`.
- **Step 9, the probes** (`scripts/probes/run.sh`):
  - P0 holds 18 f32 facts on three targets.
  - P2: the exact `fmod`, 10⁶ pairs per precision, and the zeitgeber, 200,000 quadruples, are identical to Python on
    three targets. The zeitgeber's fast path gives different bits from its fallback in 5.9% of the cases that take
    it.
  - P3 scanned `crf32` exhaustively, 22.5 · 10⁹ arguments: 32 midpoints, all decided correctly; plain narrowing would
    misround 18. Its 10⁷ sample hashes the same on three targets. The list is the golden `midpoints` module.
  - P4 (slices) and P11 have 0 differences. P11 covers `stress`, its 10 tests and its bench, with their f64 twins
    from `gen_f64.py --file`.
  - P5: soorat's full grid allocates and frees, and 10⁴ cycles grow nothing.
  - P7: JSON and Debug text are byte-identical, and 19 1.x document shapes go through bayan. Four bayan gaps are open
    issues; M1 takes pramana's pre-pass (ledger L7).
  - P10: `[lib]` builds for bare-metal ELF and AGNOS; the stdlib leaves are listed.
  - P6's stall and rate tables are in ADR 005. P9 costs correct rounding at 2–3 times the builtins, and
    `stress/recover` at 147 ns against Rust's 20 ns.
- **Also:**
  - `src/fmtf.cyr` (selah 1.0.1, `vendor_fmtf.py`), which `[lib]` takes at M1;
  - `_jnt_f32_is_mid`'s fast path, which brings the tie-break from about 50 ns to about 6 ns;
  - `rustsrc.decimal_to` fixed (`mpfr_strtofr`);
  - `bayan` and `freelist` in `[deps]`;
  - new CLAUDE.md rules on struct arrays, packed layout, shifts, and comments under the transform.
- **Step 10:** 11 upstream drafts in `docs/development/issues/` (README). Nine are addenda to open ganita, cyrius and
  bayan issues; two are new cyrius requests (WASM, `f32` generics).

**M0 part 2, 2026-12-02** (in bites 2a–2c; `port-parity.md` §0–§3):
- **Step 4, the math check:** `scripts/probes/p1_math.cyr`. Its 108 lines shared with mastishk's probe are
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

- **Cyrius pin**: `6.7.24` (in `cyrius.cyml [package].cyrius`). A consumer needs 6.7.23 or newer.
- **Reference tooling**: Python 3 (stdlib) plus MPFR (`libmpfr.so.6`) through ctypes, from M0 part 2. No Rust.

## Source

- **Rust spec:** 6,510 lines at `rust-old/`, of which 1,722 are library code; frozen and read as text.
- **Cyrius port** (8,930 lines in `src/*.cyr`; 282 of them generated: `src/constants.cyr`, `src/ucd.cyr` and the
  `_data.cyr` files; nothing is vendored since 2.2.0):
  - the shared math layer: `src/constants.cyr` and `src/crf32_data.cyr` (generated), `src/crf32.cyr` and
    `src/mathx.cyr`;
  - the shared text layer: `src/error.cyr` with its generated `src/ucd.cyr`, `src/json.cyr`, `src/debug.cyr` and
    `src/logging.cyr`;
  - the f32 tier: all 23 modules, `src/<module>.cyr` by hand, each with its `_shared.cyr` (bridge has none) and, where
    it has constructor literals, a generated `_data.cyr`;
  - the generated f64 tier, `src/f64/` (23 modules), shipped from 2.1.0;
  - the smoke stub, `src/main.cyr`.
- **Bundles:** `dist/jantu.cyr` (`[lib]`), `dist/jantu-f64.cyr` (`[lib.f64]`) and `dist/jantu-dual.cyr`
  (`[lib.dual]`), each with its `.deps` for consumers' `cyrius deps`.

## Tests

The parity corpus: **270,379 rows**, all ok on x86_64 ELF, `--bounds`, PE and aarch64, in two harnesses: the f64
tier's **92,768** (`tests/golden/f64/`, 23 modules, every row at 0 ulp; `tests/f64/parity.tcyr`, generated) and
**177,611** in 31 modules (`tests/parity.tcyr`), the f32 tier's and the shared files':
constants 17, math 13,600, midpoints 32, error 1,101, logging 140, json 42,177, debug 25,342, stress 5,791, instinct
1,319, survival 4,781, habituation 9,585, memory 8,881, social 6,207, contagion 5,064, kin 3,845, pack 2,600, swarm
2,957, territory 1,582, signals 4,270, foraging 3,734, landscape 2,241, gametheory 3,573, coevolution 4,003, mating
2,487, genetics 3,532, lifecycle 3,002, circadian 5,586, migration 2,979, bridge 3,488, soorat 1,230, bhava 2,465.
- **Suites** (assertions): json 231, soorat 173, circadian 118, error 117, migration 107, bhava 104 (bhava 2.1.0's
  own call shapes), coevolution 101, social 82, gametheory 82, instinct 81, swarm 80, signals 79, mating 77, logging
  75, contagion 73, memory 71, foraging 64, stress 61, kin 58, habituation 57, genetics 50, lifecycle 46, landscape
  46, bridge 45, pack 44, survival 41, territory 34, debug 34, math 24, integration 23 and the smoke suite 2. With the
  23 module suites' f64 twins in `tests/f64/`, both parity harnesses and `tests/precision.tcyr` (12: the two tiers at
  P6's stall points), `cyrius test` passes 57 files.
- **Rust test ledger** (`rust-test-ledger.md`): **363 of 363** ported (258 unit and integration, 105 doc), and the 4
  examples. **Surface parity:** every public Rust item has its Cyrius name.
- **Examples:** `scripts/examples.sh`, 4 of 4 outputs identical to gen.py's `.expected`. **Doc snippets:**
  `scripts/doc_snippets.py` builds and runs every Cyrius block in the README and the guides.
- **Fuzz:** 50,000 inputs over 81 seeds (`tests/jantu.fcyr`): every reader, every text writer, `JANTU_LOG`, and each
  module's functions bounded on the input's bits; from 2.1.0 every f64-tier reader too (9,730 values read).
- **Cross-checks:** `logging_xcheck.py` (59 forms against Rust's filter), `json_xcheck.py` (31,972 rows serde_json
  recorded) and `debug_xcheck.py` (rustc's Debug of 9,436 floats and 49 structs; 12,030 Display values).
- **Probes** P0–P11, the DCE check (and the f64 and dual bundles' consumers) and coverage (615 of 615 functions) are
  gated in `scripts/gates.sh`.

## Dependencies

- **stdlib** (`[deps]`): string, fmt, float_text, alloc, str, syscalls, io, math, ganita, result, sakshi, log, bayan,
  unicode/categories, freelist.
- **test stdlib**: assert, bench, overflow (the harness's saturating ulp distance).
- **vendored**: nothing since 2.2.0. (Through 2.1.0: kimiya's and pramana's primitives and selah's float printer.)
- **reference tooling**: Python 3 (stdlib) and MPFR through ctypes. No Rust.

## Consumers

- **bhava 3.x (Cyrius port of bhava 2.1.0)**: bhava 3.1.3 pins jantu 2.1.0 twice, `dist/jantu.cyr` under its `instinct`
  feature and `dist/jantu-f64.cyr` under `instinct64`. For 2.2.0 it needs cyrius 6.7.23 or newer. It calls `jnt_hierarchy_position_value`,
  `jnt_dominant_instinct` and `jnt_stimulus_response_response_multiplier` from its bridge; reads the fields of
  JntInstinct, JntStressState, JntMemoryTrace, JntBehavioralGenome and JntSignal; matches the members of
  ThreatResponse, InstinctType, EmotionalState and SignalFunction; and, in its tests and doc examples, takes the
  constructors, `jnt_behavioral_genome_default_genome`, `jnt_circadian_clock_activity_level`,
  `jnt_territorial_response` and `jnt_hierarchy_position_from_json`. `tests/bhava_compat.cyr` and
  `tests/golden/bhava.tsv` hold its call shapes (bhava 2.1.0's `src/compat.rs`). Its f64 bridge (3.1.0) takes `dist/jantu-f64.cyr`, where every name the f32 bridge
  calls has its twin (`dce_check.py` builds the four calls). A rename, a renumbered member or a model change reaching
  these is versioned and announced to bhava (roadmap, 2.3).
- **Rust crate 1.x** (crates.io): kiran, and bhava's Rust releases (2.1.0 resolves jantu 1.2.0, optional `instinct`
  feature).

## Next

Tag 2.2.0 (the maintainer's); bhava re-pins it when it moves to cyrius 6.7.23 or newer. File the two open drafts
(`docs/development/issues/`). Then the tooling's reads of `rust-old/` move to a committed extract (roadmap), and 2.3 has
the model changes.

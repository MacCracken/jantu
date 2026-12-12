# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [2.1.0] - 2026-12-11

The f64 tier (M8; ADR 005, port plan D1 and D5): every module of 2.0.2 in binary64, generated from the f32 source by
`scripts/gen_f64.py`, with the same formulas in the same order and every operation and transcendental correctly
rounded at binary64. The f32 tier is unchanged: its results are 2.0.2's, bit for bit.
- **What a consumer gets:** two new bundles. `dist/jantu-f64.cyr` (`[lib.f64]`) is the f64 tier alone, the shared
  files once; it stands alone, so a program that wants only the f64 tier takes it instead of `dist/jantu.cyr`.
  `dist/jantu-dual.cyr` (`[lib.dual]`) holds both tiers in one program. Never take two bundles together: each holds
  the shared files. Names are `jnt64_*`, `Jnt64*` and `JNT64_*`; enum members, error codes and integer constants
  (`JNT_*`) are shared by both tiers. An f64-tier function returns a typed `f64`.
- **For bhava's f64 `instinct` bridge** (its 3.1.0): every jantu name its f32 bridge calls has its twin
  (`jnt64_dominant_instinct`, `jnt64_hierarchy_position_value`, `jnt64_stimulus_response_response_multiplier`,
  `jnt64_territorial_response`, and the structs `Jnt64Instinct`, `Jnt64StressState`, `Jnt64HierarchyPosition`,
  `Jnt64StimulusResponse`, `Jnt64MemoryTrace`, `Jnt64BehavioralGenome`, `Jnt64HeritableTrait`, `Jnt64Signal`).

### Added
- **The f64 tier's bundles:** `gen_f64.py` writes `cyrius.cyml`'s `[lib.f64]` and `[lib.dual]` lists from `[lib]`, and
  `--check` keeps them current; `--build` compiles both warning-free. `scripts/dce_check.py` builds a consumer of
  `dist/jantu-f64.cyr` alone (which holds no f32-tier function) on the twins of bhava's bridge calls, and one of
  `dist/jantu-dual.cyr` calling both tiers.
- **The f64 golden corpus:** `scripts/oracle/gen.py`'s 23 module builders take the tier and write
  `tests/golden/f64/<module>.tsv` at binary64 (MPFR at 53 bits): 92,768 rows (A 13,367, B 50,581, C 25,498,
  T 3,322), listed in `tests/golden/modules.txt` as `f64/<module>`. bhava's rows stay binary32 (they model bhava
  2.1.0's bridge). The corpus is 270,379 rows; the f32 files are byte for byte 2.0.2's.
- **The f64 tier's harness:** `tests/f64/parity.tcyr` and `tests/f64/parity_tier.cyr`, generated, replay the f64 rows
  against `src/f64/`. All 92,768 are at 0 ulp on x86_64 ELF, `--bounds`, PE and aarch64.
- **The f64 tier's benchmarks:** `tests/f64/jantu.bcyr`, generated from `tests/jantu.bcyr`, every bench's name ending
  in " (f64)"; `scripts/bench_record.py` checks that each of the 56 twins has its f64 twin, and prints the f64 tier
  as the record's third column.
- **Fuzzing the f64 readers:** `tests/jantu.fcyr`'s `fuzz_f64` runs every `jnt64_*_from_json` on each input, writes
  what it takes back (JSON and `{:#?}`) and reads it again, under `--poison=ab --bounds`.
- **Class F (2) on the port:** `tests/precision.tcyr` runs six of probe P6's stall points in both tiers (memory
  `forget` at count 30,000, chronic decay at safety 0.0003, `apply_stressor(4e-7)`, `DriveLevel::increase(2e-8)`,
  `Pheromone::evaporate(2e-8)`, `expose(1e-5)` at sensitization 100): the f32 tier stalls as 1.2.0 does, the f64 tier
  moves (ADR 005, as built at M8).
- **`docs/guides/precision.md`:** which tier to choose, and the f32 tier's stalls.
- **Surface parity** checks that every f32-tier function, struct and float constant has its f64 twin (322 of 322).

### Changed
- **The parity harness is split** so the f64 tier's can be generated: `tests/parity_shared.cyr` holds the shared
  files' dispatchers and helpers (both harnesses include it), and `tests/parity_tier.cyr` the modules' dispatchers,
  written under the f32 conventions (a result through `_par_got_g`, float slices as typed arrays and pointers, a cell's
  +0 by arithmetic). `tests/parity.tcyr` skips the `f64/` modules. Its rows and results are unchanged.
- **The binary32 primitives' benchmarks** (`math/expf` … `math/cosf`, their exact paths alone) move from
  `tests/jantu.bcyr` to `tests/crf32.bcyr`, unchanged: the exact paths have no f64 twin, so that file is never
  transformed, and `gen_f64.py` now refuses a `_jnt_cr_*_exact` call in a transformed file. `debug/f64 (0.1)` leaves
  `tests/jantu.bcyr`: its twin `debug/f64 (0.1) (f64)` measures the same call.
- **The gates** expect two parity summaries in every test run, both clean, and the same two on every target;
  `scripts/cleanliness.sh` covers the generated benches and dispatchers.
- README, getting-started and migration guides: the two new bundles, and the dependency examples name 2.1.0.

## [2.0.2] - 2026-12-09

A patch for bhava's Cyrius port, which calls jantu under its `instinct` feature and is the first consumer of the
Cyrius library. Every non-NaN result is 2.0.1's, on x86_64 ELF, x86_64 PE and aarch64.
- **What changes for callers:** none in the f32 tier, which returns 2.0.1's bits, NaN payloads included. The
  vendored binary64 primitives (kimiya's `exp`, `pow`, `sin` and `cos`, pramana's `log1p`, which the f64 tier will
  call) now return a signaling NaN argument quieted.
- **What changes for a program:** about 47 KB less static data. A program built on `dist/jantu.cyr` holds 21,376 B of
  `.bss` on x86_64 ELF, from 68,192 B (aarch64 21,216 from 68,008), and shares the table bytes with every other
  library that vendors kimiya 2.0.2.
- **bhava's call shapes** are bhava 2.1.0's, not 2.0.0's (`tests/golden/bhava.tsv`, `tests/bhava_compat.cyr`,
  `tests/bhava.tcyr`).

### Changed
- **The correctly rounded primitives are re-vendored from kimiya 2.0.2** (tag `2.0.2`, `a4e70e2`; its Migration
  notes) **and pramana 2.0.2** (tag `2.0.2`, `1b34d37`), whose `log1p` is written on kimiya's ln core, so the two tags
  move together. kimiya's tables are `const` string literals since 2.0.2. `scripts/vendor_crmath.py` gathers the `const` items of
  its `src/mathx_data.cyr` with the `var` ones and copies each line byte for byte, renaming only the name, and
  refuses a table line that is not kimiya's. `src/crmath_data.cyr` holds 6 tables and 33 scalars, as before. A table
  is read without `&` (a const has no storage, and cyrius 6.7.18 refuses the `&`): `_jnt_expf_fast`,
  `_jnt_log1pf_fast`, `_jnt_powf_fast` and `_jnt_sincosf_fast` in `src/crf32.cyr`. `_jnt_pmn_log1p_td` comes from
  pramana 2.0.2 already fixed at the source; pramana's text is copied as it is.
  - Why: the six tables (46,792 B) were writable global arrays. They counted toward the compiler's 131,072 B
    static-data advisory, and dead-code elimination keeps every global. bhava's core with jantu's bundle (its
    `instinct` build) held 115,528 B, with 15.5 KB left for all of bhava's later modules. As literals they count as
    no static data, and identical literals are stored once, so bhava's copy of the same kimiya tables and jantu's
    share one. A probe of jantu's bundle with kimiya 2.0.2's own tables found all six of jantu's names at kimiya's
    addresses.
  - Measured on cyrius 6.7.18 against a program without the bundle (port-parity.md §43): jantu's share of `.bss` is
    3,312 B, from 50,128 (ELF), and 3,304 from 50,096 (aarch64). The bytes move to `.rodata`.
- **bhava's call shapes move to bhava 2.1.0** (tag `2.1.0`, `de03300`), its port's spec. 2.1.0 replaces 18 of 2.0.0's
  `.clamp` calls with `clamp_or(x, lo, hi, nan_default)`, which gives a neutral value for a NaN, re-clamps
  `dominance_from_rank` and drops `stress_from_landscape`'s outer clamp. `tests/bhava_compat.cyr` and `gen.py`'s
  models transcribe it. 262 rows of `tests/golden/bhava.tsv` that gave NaN now give the neutral value, and no other
  output changes. 11 rows are appended that give `dominance_from_rank` ranks written to the field unclamped, for its
  re-clamp (2,465 rows; the corpus is 177,611). `tests/bhava.tcyr` ports 2.1.0's two new tests,
  `dominance_from_rank_clamped_and_nan_safe` and `bridges_map_nan_to_neutral` (104 assertions, from 92). The rows
  stay because bhava's port plan (§6.2) replays them as its consumer call shapes.
- **Docs: bhava is a Cyrius consumer.** `state.md`, `CLAUDE.md` and the README record bhava's Cyrius port (3.x), which
  pins jantu under its `instinct` feature, and the surface it calls. The roadmap's 2.2 habituation item would change
  `response_multiplier`, which bhava's `reactivity_from_habituation` reads, so it ships opt-in or is announced to
  bhava. Its M8 row (2.1.0) notes that bhava's 3.1.0 f64 `instinct` bridge needs the f64 tier. The migration guide's
  2.1.0 note says which names keep one name in both tiers. The dependency examples name 2.0.2.

### Fixed
- **A signaling NaN given to the binary64 `exp`, `pow`, `sin`, `cos` or `log1p` comes back quiet** (kimiya 2.0.2,
  pramana 2.0.2). Its sign and payload are kept, as glibc keeps them, and `pow(sNaN, ±0)` and `pow(+1, sNaN)` are a
  quiet NaN, not 1. These are the f64 tier's `_jnt64_cr_*` (2.1.0). The f32 tier was quiet already, since widening an
  f32 quiets it. No row and no workaround depended on the old behaviour: the rows compare any NaN as equal.

### Performance
- No change in the code this release touches (`docs/benchmarks-rust-v-cyrius.md`, 2.0.2). The bench binaries of
  2.0.1 and 2.0.2 ran alternately, pinned to one core, three rounds each, with medians in ns, 2.0.1 → 2.0.2:
  `math/expf` 26 → 26, `math/log1pf (25)` 36 → 36, `math/powf` 92 → 91, `math/sinf (0.75)` 46 → 46, `math/cosf (100)`
  45 → 45, `memory/forget` 56 → 56 and `stress/recover` 93 → 95. Two short rows whose code is untouched,
  `landscape/group_dilution` (24 → 27–28) and `bridge/precipitation_to_shelter_urgency` (9 → 10), moved by code
  placement: a 2.0.1 build with only a NaN branch they never run added moved `group_dilution` as well.

## [2.0.1] - 2026-12-04

The P(-1) hardening release on 2.0.0: an audit of `src/`, the tooling and the docs, and its repairs
([`docs/development/audit-2.0.1.md`](docs/development/audit-2.0.1.md)). Every 2.0.0 user should take it.
- **What it fixes:** two memory-safety bugs in soorat (a push of a container's own element, and records that own
  memory copied by assignment), a quadratic-time JSON read on hostile input, and a race in logging's first
  initialization.
- **What changes for callers:**
  - eight `jnt_<type>_clone` functions are added;
  - `jnt_aggregate_pressure` warns when its answer is discarded;
  - texts that are not UTF-8 now compare as the Strings they write;
  - a NaN for an argument outside a function's domain has Rust's `f32::NAN` bits on every target.
- **Unchanged:** no other result and no JSON or Debug text. The corpus grows to 177,600 rows, every earlier row
  unchanged.

M8, the f64 tier, follows as 2.1.0.

### Added
- **soorat: `jnt_<type>_clone`** (2.0.1 part 2; audit S2) for the eight types that own blocks: AgentViz, AgentField,
  TerritoryMap, MigrationPath, SocialNode, SocialEdge, SocialGraph and SwarmField. This is Rust's derived `Clone`, a
  deep copy built in full before `*out` is written (Err(`JNT_ERR_OUT_OF_MEMORY`) with nothing kept). 2.0.0 had none,
  and assigning such a record shares its blocks. 65 golden rows check each clone after its source's drop.
  `surface_parity.py` now counts the eight derives.
- **The audit** (2.0.1 part 1): four independent reviews of `src/` against the Rust spec and CLAUDE.md, with probes; the
  tooling and docs; the fuzz harness over 1,000,000 inputs with a new seed and under `--poison=ab` (both pass). Its
  ledger lists every finding with its evidence and the repair plan by part.

### Changed
- **`jnt_aggregate_pressure` is `#must_use`** (audit M3), as Rust's `aggregate_pressure` is: a caller that discards
  its answer, and with it whether `*out` was filled, now gets a compiler warning.
- **Docs** (audit X3–X5, M2, M4, M5). Rust leaves `max` and `min` of +0 and −0 unspecified, and the port gives the
  second operand (ADR 002 row 19). The out-pointer convention and the written-in-place π and τ are recorded (rows 3,
  17). The transformed sources' comments now hold in both tiers.
- **CI and the gates** (audit T1, T2, D2).
  - **CI** now runs what the gates run but cannot do on three targets: the cleanliness check (fmt, lint and doc on
    every file, the generated f64 tier included, through the new `scripts/cleanliness.sh`) and `cyrius vet`; the f64
    tier's compile (`gen_f64.py --build`); the benchmark twins' check; the fuzz harness under `--poison=ab`; and a
    warning count on `cyrius test` and `cyrius test --bounds`.
  - **The gates** fail on a missing tool instead of skipping it, lint the generated tier, and fuzz under two poison
    fills.
  - **`src/main.cyr`**'s stale comment is fixed.
- **Roadmap:** 2.0.1 is the P(-1) release, and M8 (2.1.0) follows it. 2.0.0's shipped D11 items are checked off.
  Deleting `rust-old/` waits until the tooling reads a committed extract instead.

### Fixed
- **soorat: a push of the container's own element** (audit S1). In 2.0.0, `push(&f, at(&f, i))` on a full container
  read the element after the growth had freed its block: two elements then owned one text, which was freed twice, and
  a block over 4 KiB faulted. The push now copies such an argument first and leaves element i with no text. It applies
  to AgentField, SocialGraph's nodes and edges, TerritoryMap and a path's waypoints.
- **math: `n as f32` past 2⁵³** (audit X1). `_jnt_of_int` rounded twice through binary64: 2⁵⁴ + 2³⁰ + 1 gave
  0x5A800000, not 0x5A800001. No call site reaches it, since every count is a u32, but the helper takes any i64, and
  its f64 twin rounded once. It now rounds once everywhere, checked against an exact rounding on 8,014 integers and by
  170 appended golden rows.
- **One NaN on every target** (audit M6). A variant that is no variant (`for_type`, `signal_range`,
  `migratory_urge`) and a read past a soorat list gave `0/0`, whose sign differs between x86_64 and aarch64. They now
  give Rust's `f32::NAN` (`_jnt_nan()`).
- **json: linear-time reads of midpoint numbers** (audit J1). The f32 reader goes back to a number's text when its f64
  is exactly a binary32 midpoint. In 2.0.0 it found that text with a tree walk and a text scan per number, so a
  hostile document of midpoints read in quadratic time: 16,000 of them in 15.2 s. A text past 512 bytes now builds a
  sorted number index once, and the same document reads in 25 ms. No value changes.
- **Text equality** (audit J4). `jnt_error_eq` and soorat's `_eq` compare texts as the Strings `from_utf8_lossy` makes
  of them, as the writers write them and Rust compares them. In 2.0.0, `x\xff` and `x\xfe`, which both write
  `"x\u{fffd}"`, compared unequal. 196 golden rows pin it.
- **logging: one install across threads** (audit J3). `jnt_log_try_init` takes its flag by compare-and-swap. 2.0.0's
  load and store let several first calls on several threads all answer Ok.
- **json: a negative count** (audit J2) is refused by `_jnt_jr_nums` and its f64 twin. SECURITY.md and ADR 002 row 13
  record that `getenv` reads `/proc/self/environ` and keeps about 16 KiB (J5). Two comments are corrected (J6, J7).
- **soorat: hardening** (audit S3–S6). A reserve past 2⁶² items no longer wraps its count and answers Ok without room.
  A text past 2⁶² bytes is out of memory. The readers check every push, and the docs say `*out` is overwritten without
  being dropped.
- **Migration and getting-started guides:** only a plain record is copied by assignment; soorat's owning types use
  `_clone`.

### Performance
- **`expf` where it saturates** (audit X2). x ≤ −103.97208 gives +0 and x ≥ 88.72284 +inf without the exact path:
  about 7× faster there, bit-identical (the exact path agreed on all 2,038,340,661 patterns). Strong signals and long
  decays reach these arguments.
- **`update_priority`** (audit M1) reads its one default weight instead of building nine: about 2× faster,
  bit-identical.
- **`SwarmField::from_agents`** (audit S7): its stores are an inlined two-parameter `_jnt_put_at`. It takes 109.0 µs
  against 125.2 for the bench's 1,000 agents, with byte-identical buffers.
- **The cost of the soorat guards:** an AgentField of 1,000 agents built and dropped takes 2.7% longer (155 against
  151 µs), the reserve's and the text's 2⁶² checks and the push's range test (audit S1, S3, S4).

## [2.0.0] - 2026-12-03

The Cyrius port of the Rust crate 1.2.0: the f32 tier. Every Rust module, public item, test (363 of 363), benchmark
(56 of 56) and example (4 of 4) has its Cyrius counterpart. Every result is the source's formula in binary32, in
1.2.0's operation order, with the transcendentals correctly rounded, and the same bits on every target. 177,169 golden
rows hold the accurate values, written by Python models on MPFR (no Rust runs anywhere, ADR 001), and pass at 0 ulp on
x86_64 ELF, x86_64 PE and aarch64. Plan of record:
[`docs/development/jantu-port-plan.md`](docs/development/jantu-port-plan.md); decisions in `docs/adr/`. 2.1.0 adds
the f64 tier.

### Breaking
- **Language**: jantu is a Cyrius library (6.7.18). The Rust crate 1.2.0 is frozen in `rust-old/` as the functional
  spec and stays on crates.io for Rust users; it gets no further releases.
- **The API's shapes** (ADR 002), each mapped in the migration guide,
  [`docs/guides/migration-2.0.md`](docs/guides/migration-2.0.md):
  - every name carries jantu's prefix (`jnt_`, `Jnt`, `JNT_`; port plan D4);
  - a function that returns an f32 returns its bits in an `i64`, to bind to a typed `f32` (Cyrius refuses `: f32`
    returns);
  - methods are free functions over a pointer, constructors fill an out-pointer, and `JantuError` is a `JNT_ERR_*`
    code in a value-form `Result`;
  - slices are a pointer and a count, an `Option` is an index or a presence flag, and soorat's structures live in the
    caller's storage with an explicit `_drop`;
  - JSON and Debug write into a caller's buffer, byte-identical to 1.2.0's serde_json and derived Debug.
- **Behaviour, on purpose** (D11, ADR 002 rows 8–11, 18): `bourgeois_payoff` drops its unused cost parameter;
  `dominant_instinct` ranks a NaN priority below every number; the JSON readers of `Susceptibility`, `TraitMatchup`,
  `HeritableTrait`, `Signal` and `MemoryTrace` clamp as their constructors do; `TerritoryRegion::owner_id` is a u64;
  `StimulusResponse::expose` answers where 1.2.0 panicked on a negative or NaN `habituation_max`.
- **Results**: correctly rounded, so they can differ from 1.2.0's in the last bit where glibc misrounds. Against a
  model of 1.2.0 on glibc 2.44, 33 of the 177,169 rows differ, by 1 or 2 ulp, and no discrete result changes (ADR
  005's class F (1) report).

### Removed
- **The `personality` feature**, a no-op since 1.2.0, and the `std` / `logging` / `soorat-compat` switches: Cyrius
  has no `std` split, logging is in the bundle, and the compiler drops the soorat code a program never calls.
- **The WASM and bare-metal ARM targets** (D10, ADR 002 row 15): Cyrius has no WASM target. A WASM consumer stays on
  Rust 1.2.x.

### Changed
- **Build**: `cyrius.cyml` replaces `Cargo.toml` (`version = "${file:VERSION}"`, `dce = true`); the scaffold's Cyrius
  CI and release workflows replace the Rust ones, which moved to `rust-old/.github/workflows/`.
- **Docs**: `CLAUDE.md` rewritten for the Cyrius process (the f32 conventions, the generated f64 tier, no Rust in the
  tooling); `docs/development/roadmap.md` maps the 1.2.0 backlog to the port's releases; `docs/development/state.md`
  added.
- **Docs for 2.0.0** (M7 part 2): the README, `docs/guides/getting-started.md`, `docs/architecture/README.md` (the
  layers, a call's data flow, the two tiers, the reference), `CONTRIBUTING.md` and `SECURITY.md` rewritten for the
  Cyrius library. `state.md`'s Source, Tests and Dependencies sections are brought up to the port as it stands.
- **Gates** (M4 part 2): a PE corpus run that exits 0 with no parity summary runs once more, named in the log.
  wine dropped the tail of that run's output twice (in M3 and M4, cut off mid-module, every file passing); the probes'
  runner already retried PE runs the same way. A real failure repeats and still fails the gates.
- **Manifest**: `bayan` and `freelist` join `[deps] stdlib`, and the lock follows. `[lib]` gains `src/ucd.cyr` and
  `src/error.cyr`, and the bundle's sidecar (`dist/jantu.deps`) names the stdlib's `unicode` and `string`.
- **ADR 002 row 2** records `JantuError` as built, and row 13 the logging grammar.
- **Manifest**: `result`, `sakshi` and `log` join `[deps] stdlib`, and `src/logging.cyr` joins `[lib]`.
- **CI and the gates** check `src/fmtf.cyr` against selah's tag (`vendor_fmtf.py --check`).
- **`CLAUDE.md`** gains the rules the probes found:
  - no subscript on an array of structs;
  - packed struct layout;
  - `>>` is zero-fill and `>>>` arithmetic;
  - the f64 transform rewrites comments too.
- **ADR 002 row 15** says what a bare-metal consumer can use (P10).
- **The port plan** gains ledger row L7: bayan's tree gaps, read through pramana's pre-pass; and at M1 part 3 rows L9
  (the f64 parse's long exponents), L10 (no binary32 decimal parse) and L11 (`vec`'s abort past `VEC_CAP_MAX`).
- **Manifest** (M1 part 3): `src/fmtf.cyr` and `src/json.cyr` join `[lib]`; the bundle's sidecar names `vec`. At
  part 4, `src/debug.cyr` joins it.
- **`src/fmtf.cyr`'s header** names jantu's ledger row for the printer, L12; it had carried selah's numbering, which
  read as jantu's L7.
- **`scripts/probes/run.sh`**: a probe's PE run whose output is shorter than its ELF run's gets one more try, and the
  log says so. On a loaded host wine sometimes drops the tail of a program's output and still exits 0; this happened to
  P7 at a load average of 16, and three runs by hand were whole. A real difference still repeats, and the whole output
  is still compared.
- **`scripts/gen_f64.py`**: a shared file's helper with no `_jnt64_` twin (`_jnt_jw_key`, `jnt_sb_on`) keeps its name
  in the f64 tier, and one with a twin (`_jnt_jw_num`) is renamed to it. At M2 part 1 it also treats a module's
  `src/<module>_shared.cyr` as shared, transforms each module's suite into `tests/f64/`, and compiles the f64 tier in
  the gates (`--build`; ADR 005 as built).
- **`scripts/oracle/mpfr_ref.py --check`** counts a module's class C and T rows, which `gen.py --check` re-derives,
  and still checks every primitive row against MPFR.
- **`scripts/surface_parity.py` and `scripts/rust_test_ledger.py`** drop their M1 part 3 LATER entries: error has all
  11 items, and 9 of 363 Rust tests are ported.

### Added
- **error** (M1 part 1, `src/error.cyr`, shared by both tiers):
  - the `JNT_ERR_*` codes in `JantuError`'s variant order, then the Cyrius-only ones;
  - `jnt_error_name` and `jnt_error_message`;
  - `JantuError`'s value, `JntError` (a code and a borrowed text), with `jnt_error_new` and `jnt_error_eq`;
  - thiserror's Display (`jnt_error_display`) and the derived Debug, `{:?}` and `{:#?}` (`jnt_error_debug`), into a
    caller's buffer (`jnt_sb_on`), never allocating.

  Rust's `{:?}` of a str is mastishk's writer, with its Grapheme_Extend table generated as `src/ucd.cyr` from a
  committed Unicode 17.0.0 extract (`UPSTREAM(L8)`). The JSON codec lands at M1 part 3.
- **logging** (M1 part 2, `src/logging.cyr`, shared by both tiers): `jnt_log_init` and `jnt_log_try_init` read
  `JANTU_LOG` with rasayan's grammar and set sakshi's level once, as 1.2.0's global subscriber. A later `try_init`
  returns `Err(JNT_ERR_ALREADY_INITIALIZED)`, a new append-only code. jantu emits no events, so a `jantu=<level>` item
  sets nothing the host sees, as in Rust: the level is the last level word's, or OFF. A refused value warns once and
  applies `warn`. It comes with 140 `logging` rows and `scripts/oracle/logging_xcheck.py`, which checks them against
  Rust's filter through rasayan's measurement: the 59 read forms are identical for the host's events (port-parity.md
  §5). `tests/logging.tcyr` has 75 assertions, among them logging.rs's test and doc test.
- **json** (M1 part 3, `src/json.cyr`, shared by both tiers; ADR 004 as built, port-parity.md §6): the helpers every
  type's codec is built from.
  - **Writers** of serde_json's text (floats through `src/fmtf.cyr`, Strings, unsigned integers, bools, keys, unit
    variants, arrays) append to the caller's buffer and return the whole length. They never allocate.
  - **Readers** apply serde's derive rules to bayan's tree: structs in map and sequence form, unit and newtype
    variants, Strings, unsigned integers, bools and fixed arrays. pramana's pre-pass closes bayan's gaps
    (`UPSTREAM(L7)`, `UPSTREAM(L9)`). The tree lives in a 4 KiB arena in the caller's storage, or a freelist block
    released at close, so a read keeps nothing.
  - **An f32 reads as the binary32 nearest its text**, midpoints included (pravash's stand-in, `UPSTREAM(L10)`), and
    an integer converts once, as `as f32` does.
  - **`JantuError`'s codec**: `jnt_error_to_json` writes 1.x's externally tagged document, and `jnt_error_from_json`
    reads one, decoding the text into the caller's buffer (`JNT_ERR_BUFFER_TOO_SMALL` when it doesn't fit).

  It comes with 42,177 `json` rows and 390 codec rows in `error`. `scripts/oracle/json_xcheck.py` checks the models
  against 31,972 rows serde_json wrote and decided for selah, rasayan and pravash: 0 differences, and 5 rows mapped to
  bayan's known gaps in unread members. `tests/json.tcyr` has 139 assertions, and `tests/error.tcyr` gains error.rs's
  `serde_roundtrip_jantu_error`.
- **debug** (M1 part 4, `src/debug.cyr`, shared by both tiers; ADR 004 as built, port-parity.md §7): the primitives
  every type's Debug writer is built from. They write Rust's `{:?}` of an f32 and an f64, the f64 form added beside
  the vendored printer, which had none (`UPSTREAM(L12)`). They also cover core::fmt's struct, tuple and list builders
  in both `{:?}` and `{:#?}`, with each value writing its own indentation from its depth. Every helper writes into
  the caller's buffer and returns the whole length. It comes with 25,342 `debug` rows and
  `scripts/oracle/debug_xcheck.py`, which checks the models against rustc's recorded text: pravash's 9,436 floats and
  49 structs in both forms, and selah's Display of 12,030 floats, with 0 differences. `tests/debug.tcyr` has 34
  assertions.
- **stress** (M2 part 1, `src/stress.cyr`, the first f32-tier module, with `src/stress_shared.cyr`; port-parity.md §8):
  StressState (`new`, `default`, `apply_stressor`, `recover`, `is_distressed`, `is_chronically_stressed`,
  `behavioral_impact`), `stress_drive_modifier`, `immune_function`, StressorType, and both types' serde codecs and
  Debug. Its 5,732 rows pass at 0 ulp, among them `recover` against MPFR's `expf` and 604 frames of 64 sessions
  (class T). `tests/stress.tcyr` holds stress.rs's 12 tests and 4 doc tests, plus 34 more assertions on the Cyrius
  surface. `scripts/gen_f64.py` writes its f64 twin, `src/f64/stress.cyr`, and the f64 suite
  `tests/f64/stress.tcyr`, which passes.
- **instinct** (M2 part 2, `src/instinct.cyr` with `src/instinct_shared.cyr`; port-parity.md §9): DriveLevel (clamped
  in its constructor, updates and reader; `eq` and `cmp`), InstinctType, PriorityWeights (`default`, `for_type`),
  Instinct (`new`, `update_priority`, `update_priority_with`) and `dominant_instinct`, which returns an index or −1 and
  ranks a NaN priority lowest (D11, ADR 002 row 10). Each type has its serde codec and Debug. Its 1,319 rows pass at 0
  ulp. `tests/instinct.tcyr` holds instinct.rs's 12 tests and 8 doc tests, plus the Cyrius surface (78 assertions),
  and its f64 twin passes.
- **survival** (M2 part 3, `src/survival.cyr` with `src/survival_shared.cyr`; port-parity.md §10):
  `select_threat_response`, transcribed with `max_by`'s later-wins rule on ties and NaN, and SurvivalState and
  ThreatResponse with their codecs and Debug. Its 4,781 rows pass, 74 of them tied at the top score.
  `tests/survival.tcyr` holds survival.rs's 6 tests and 3 doc tests (41 assertions). `tests/integration.tcyr` starts
  the integration suite with 1.2.0's `fearful_fast_creature_flees`.
- **habituation** (M2 part 4, `src/habituation.cyr` with `src/habituation_shared.cyr` and the generated
  `src/habituation_data.cyr`; port-parity.md §11): StimulusResponse (`new`, `default`, `expose`, `decay`,
  `response_multiplier`, `is_habituated`, `is_sensitized`), HabituationParams (`default`), `dishabituation_boost` and
  `generalized_habituation`, with both structs' serde codecs and Debug. `expose` and `decay` are transcribed in
  habituation.rs's order, with `decay` on the correctly rounded `expf`. Its 9,568 rows pass at 0 ulp, 577 of them
  session frames (class T). The exposure count is an i64 saturated into u32's range (`_jnt_sat_u32`, ADR 002 row 7).
  Where `expose`'s clamp by `habituation_max` makes 1.2.0 panic (a ceiling below 0 or NaN), the port runs the clamp's
  comparisons instead (ADR 002 row 18). `tests/habituation.tcyr` holds habituation.rs's 11 tests and 4 doc tests (49
  assertions), and its f64 twin passes.
- **memory** (M2 part 5, `src/memory.cyr` with `src/memory_shared.cyr` and the generated `src/memory_data.cyr`;
  port-parity.md §12): MemoryTrace (`new`, `reinforce`, `forget`, `is_accessible`, `is_aversive`, `is_appetitive`),
  MemoryType, `neophobia_modifier`, `spatial_reliability` and `social_recognition`, with the serde codecs and Debug of
  both types. `reinforce` and `forget` are transcribed in memory.rs's order, `forget` and `social_recognition` on the
  correctly rounded `expf`. Its 8,881 rows pass at 0 ulp, 572 of them session frames (class T). The D11 change: the
  MemoryTrace reader clamps strength and valence as `new` does, where 1.2.0 kept any value (ADR 002 row 11). Counts
  are i64s saturated into u32's range. `tests/memory.tcyr` holds memory.rs's 14 tests and 5 doc tests (71
  assertions), with binary32's stall at a count of 27,958 checked in the f32 tier and its absence in the f64 tier.
- **Reference scenarios** (the M2 exit; port-parity.md §13): allostatic load (McEwen & Stellar) and dual-process
  habituation (Groves & Thompson, with Thompson & Spencer's properties) as scripted sessions, 59 and 17 class-T frames,
  and as suite tests that assert the properties in both tiers: a transient acute response, load that builds under
  repeated hits and outlasts them; decrement, the intensity effect, spontaneous recovery, faster re-habituation,
  dishabituation and sensitization.
- **bhava's call shapes** (the M2 exit; port-parity.md §13): bhava 2.0.0's six conversions from stress, instincts,
  habituation and memory, transcribed in `gen.py` and `tests/bhava_compat.cyr`, pinned by 1,320 rows in a new
  `tests/golden/bhava.tsv` (bhava's sessions among them, as 60-Hz game loops). `tests/bhava.tcyr` runs bhava's own 13
  tests and 6 doc examples of them on the port.
- **social** (M3 part 1, `src/social.cyr` with `src/social_shared.cyr`; port-parity.md §14): HierarchyPosition
  (clamped by its constructor and its validating reader, with `value`, `is_dominant`, `is_subordinate`, `contest`, the
  derived `eq` and `cmp`), SocialRole, and `group_cohesion`, with the serde codecs and Debug of both types.
  `group_cohesion` sums left to right from the −0.0 seed of Rust's float `Sum`, as social.rs does, over a `&[f32]`
  read through `_jnt_at`. Its 6,207 rows pass at 0 ulp. No D11 change: nothing in social.rs panics.
  `tests/social.tcyr` holds social.rs's 8 tests and 3 doc tests (82 assertions, the sum's order shown in either
  tier), and its f64 twin passes. `tests/integration.tcyr` gains `social_dynamics`. bhava's `dominance_from_rank`
  joins its call shapes: 59 rows appended to `bhava.tsv`, the earlier rows unchanged, and its 2 tests and doc example
  in `tests/bhava.tcyr`.
- **contagion** (M3 part 2, `src/contagion.cyr` with `src/contagion_shared.cyr`; port-parity.md §15): EmotionalState,
  Susceptibility (`new`, `effective`), `emotional_influence`, `aggregate_pressure` and `contagion_transfer`, with the
  serde codecs and Debug of both types. `aggregate_pressure` takes a slice of `JntInfluence { state; magnitude }`, sums
  each state from +0 and ranks the four totals as `max_by` does, the last of equals and a NaN total giving way; its
  `Option` is a presence answer (1, or 0 for none) and an out-pointer `JntPressure` (ADR 002 row 5 as built). The D11
  change: Susceptibility's reader clamps every field to [0, 1] as `new` does (row 11). Its 4,804 rows pass at 0 ulp.
  `tests/contagion.tcyr` holds contagion.rs's 10 tests and 5 doc tests (64 assertions), and its f64 twin passes.
  bhava's `mood_from_contagion` and `trust_from_cohesion` join its call shapes, alone and fed by `aggregate_pressure`
  and `group_cohesion` as bhava documents them (190 rows appended to `bhava.tsv`), with their 8 tests and 2 doc
  examples in `tests/bhava.tcyr`.
- **kin** (M3 part 3, `src/kin.cyr` with `src/kin_shared.cyr`; port-parity.md §16): `hamiltons_rule`,
  `inclusive_fitness` and `should_alarm_call`, transcribed in kin.rs's order, and Relatedness, a unit struct
  (`struct JntRelatedness { }`) whose serde form is `null` both ways and whose Debug is its name; its eight
  coefficients are M0's generated constants. The alarm call's group size is an i64 saturated into u32's range (ADR 002
  row 7). Its 3,713 rows pass at 0 ulp. `tests/kin.tcyr` holds kin.rs's 9 tests and 4 doc tests (44 assertions), and
  its f64 twin passes.
- **pack** (M3 part 4, `src/pack.cyr` with `src/pack_shared.cyr`; port-parity.md §17): HuntPhase,
  `hunt_success_probability` (its size factor on the correctly rounded `expf`, the difficulty floored by Rust's
  NaN-dropping max, capped at 0.95) and `food_share` (1.2.0's closed form, constant time at any pack size), in
  pack.rs's order. Both pack sizes are i64s saturated into u32's range (ADR 002 row 7). Its 2,600 rows pass at 0 ulp,
  the exponential's among them. `tests/pack.tcyr` holds pack.rs's 8 tests and 3 doc tests (44 assertions: the closed
  form against the series for every pack of 1 to 500), and its f64 twin passes. `tests/integration.tcyr` gains
  `alpha_predator_hunts_successfully`.
- **swarm** (M3 part 5, `src/swarm.cyr` with `src/swarm_shared.cyr`; port-parity.md §18): SwarmBehavior,
  PheromoneType, Pheromone (`evaporate`, `is_detectable`), `path_selection_probability` (its sum from the −0.0 seed
  of Rust's `Sum`, over a `&[f32]`) and `quorum_reached` (two counts saturated into u32's range), in swarm.rs's order,
  with the codecs and Debug of all three types. Pheromone's `[f32; 3]` position is three fields, `position_x`,
  `position_y` and `position_z` (the sibling ports' form), written and read as serde's three-number array. Its 2,567
  rows pass at 0 ulp, 105 evaporation session frames among them. `tests/swarm.tcyr` holds swarm.rs's 7 tests and 5
  doc tests (70 assertions), and its f64 twin passes. `tests/integration.tcyr` gains `swarm_decision_making`.
- **territory** (M3 part 6, `src/territory.cyr` with `src/territory_shared.cyr`; port-parity.md §19): TerritoryMark
  (`decay`, floored by Rust's NaN-dropping max; `is_active`) and `territorial_response`, in territory.rs's order, with
  TerritoryMark's codec and Debug. Its `[f32; 3]` position is three fields as Pheromone's, and its u64 owner id is held
  as its 64-bit word, read over u64's whole range and written unsigned. Its 1,582 rows pass at 0 ulp, 96 decay session
  frames among them. `tests/territory.tcyr` holds territory.rs's 5 tests and 2 doc tests (34 assertions), and its f64
  twin passes. `tests/integration.tcyr` gains `territory_lifecycle`. bhava's `mood_from_territorial` joins its call
  shapes, alone and fed `territorial_response`'s answer (75 rows appended to `bhava.tsv`), with its 2 tests and doc
  example in `tests/bhava.tcyr`.
- **signals** (M3 part 7, `src/signals.cyr` with `src/signals_shared.cyr` and the generated `src/signals_data.cyr`;
  port-parity.md §20): SignalModality, SignalFunction, Signal (`new`, its honesty a generated literal), `signal_range`
  (the modality factors, checked against the spec's match), `signal_cost`, `detection_probability` (its sigmoid on the
  correctly rounded `expf`) and `receiver_response`, in signals.rs's order, with the codecs and Debug of all three
  types. The D11 change: Signal's reader clamps intensity and honesty to [0, 1] as `new` clamps the intensity (ADR 002
  row 11). Its 4,270 rows pass at 0 ulp, the exponential's among them. `tests/signals.tcyr` holds signals.rs's 13
  tests and 7 doc tests (78 assertions), and its f64 twin passes. bhava's `mood_from_signal` joins its call shapes
  (368 rows appended to `bhava.tsv`), with its 6 tests and doc example in `tests/bhava.tcyr`.
- **foraging** (M4 part 1, `src/foraging.cyr` with `src/foraging_shared.cyr`; port-parity.md §22): PreyItem
  (`profitability`) with its codec and Debug, `should_pursue` (MacArthur & Pianka's diet choice), `should_leave_patch`
  (Charnov's marginal value theorem), `giving_up_density` (Brown) and `vigilance_fraction` (its group size saturated
  into u32's range and floored at 1, its dilution on the correctly rounded square root), in foraging.rs's order. Its
  3,598 rows pass at 0 ulp. `tests/foraging.tcyr` holds foraging.rs's 10 tests and 5 doc tests (45 assertions), and
  its f64 twin passes.
- **landscape** (M4 part 2, `src/landscape.cyr` with `src/landscape_shared.cyr`; port-parity.md §23): HabitatType,
  `perceived_risk` (its refuge penalty on the correctly rounded `ln_1p`, the density and distance floored by Rust's
  NaN-dropping max), `fear_foraging_efficiency`, `group_dilution` (its group size saturated into u32's range and
  floored at 1, over the correctly rounded square root) and `net_habitat_value`, in landscape.rs's order. Its 2,001
  rows pass at 0 ulp, the logarithm's among them. `tests/landscape.tcyr` holds landscape.rs's 9 tests and 5 doc tests
  (43 assertions), and its f64 twin passes. bhava's `stress_from_landscape` joins its call shapes, alone and fed
  `perceived_risk`'s answer (71 rows appended to `bhava.tsv`), with its 3 tests and doc example in `tests/bhava.tcyr`.
- **gametheory** (M4 part 3, `src/gametheory.cyr` with `src/gametheory_shared.cyr`; port-parity.md §24):
  ContestStrategy, `hawk_dove_ess`, `hawk_dove_payoff` (its two bools any nonzero value), `bourgeois_payoff`,
  `war_of_attrition_duration` (Rust's NaN-dropping min) and `producer_payoff` (its group size saturated into u32's range
  and floored at 1, the scroungers floored by Rust's max), in gametheory.rs's order. The D11 change:
  `bourgeois_payoff` drops 1.2.0's unused `_contest_cost` (ADR 002 row 9). Its 3,157 rows pass at 0 ulp.
  `tests/gametheory.tcyr` holds gametheory.rs's 13 tests and 6 doc tests (50 assertions), and its f64 twin passes.
- **coevolution** (M4 part 4, `src/coevolution.cyr` with `src/coevolution_shared.cyr`; port-parity.md §25):
  EcologicalRole, ArmsRaceTrait, TraitMatchup (`new`'s clamps, `predator_advantage` and `prey_advantage` on Rust's
  NaN-dropping max) with its codec and Debug, `trait_pressure`, `red_queen_balance`, `encounter_rate` (Lotka–Volterra)
  and `functional_response_type2` (Holling's type II, its handling time floored by Rust's max), in coevolution.rs's
  order. The D11 change: TraitMatchup's reader clamps both traits, as `new` does (ADR 002 row 11). Its 3,973 rows pass
  at 0 ulp. `tests/coevolution.tcyr` holds coevolution.rs's 13 tests and 7 doc tests (89 assertions), and its f64
  twin passes.
- **mating** (M4 part 5, `src/mating.cyr` with `src/mating_shared.cyr`; port-parity.md §26): MatingSystem,
  CourtshipPhase, FitnessTraits (`attractiveness`, its weighted sum in 1.2.0's order) with its codec and Debug,
  `mate_acceptance` (the competition saturated into u32's range, its threshold raised on the correctly rounded `ln_1p`),
  `display_cost` (Zahavi's handicap) and `selection_pressure` (on the correctly rounded `ln_1p`), in mating.rs's order.
  No D11 change: FitnessTraits' reader takes values as written, as 1.2.0's did. Its 2,444 rows pass at 0 ulp, the
  1,575 class-C rows among them. `tests/mating.tcyr` holds mating.rs's 12 tests and 6 doc tests (74 assertions), and
  its f64 twin passes.
- **genetics** (M4 part 6, `src/genetics.cyr` with `src/genetics_shared.cyr` and the generated `src/genetics_data.cyr`;
  port-parity.md §27): HeritableTrait (`new`'s clamps, `phenotype`) and BehavioralGenome (`default_genome`, `Default`,
  its five traits nested) with their codecs and Debug, `inherit_trait`, `crossover` and `genome_fitness` (its two sums
  from Rust's −0.0 seed), in genetics.rs's order; a `&[f32; 5]` argument is a pointer to five values. The D11 change:
  HeritableTrait's reader, and so BehavioralGenome's, clamps both fields, as `new` does (ADR 002 row 11). Its 3,532
  rows pass at 0 ulp. `tests/genetics.tcyr` holds genetics.rs's 11 tests and 5 doc tests (50 assertions), and its f64
  twin passes. bhava's `trait_seeds_from_genome` joins its call shapes, alone and fed `crossover`'s offspring (139 rows
  appended to `bhava.tsv`), with its 5 tests and doc example in `tests/bhava.tcyr` (its TraitSeeds codec over the
  port's field helpers, for the round-trip test).
- **lifecycle** (M4 part 7, `src/lifecycle.cyr` with `src/lifecycle_shared.cyr`; port-parity.md §28): LifeStage,
  `allometric_scale` (0 for a NaN or non-positive mass, else `constant · powf(mass, exponent)` on the correctly rounded
  `powf`) and Kleiber's three laws, `basal_metabolic_rate`, `estimated_lifespan_years` and `heart_rate_bpm`, at
  lifecycle.rs's exponents 0.75, 0.25 and −0.25. Its 2,957 rows pass at 0 ulp, the 2,924 class-C rows among them.
  `tests/lifecycle.tcyr` holds lifecycle.rs's 6 tests and 5 doc tests (38 assertions), and its f64 twin passes.
  `tests/integration.tcyr` gains `allometric_scaling_consistency`: all six of 1.2.0's integration tests now run.
- **circadian** (M5 part 1, `src/circadian.cyr` with `src/circadian_shared.cyr` and the generated
  `src/circadian_data.cyr`; port-parity.md §31): ActivityPattern and CircadianClock (`new`, `activity_level` on the
  correctly rounded `cos` with Rust's f32 TAU and PI, `drive_modifier`) with their codecs and Debug, and
  `zeitgeber_correction`. The zeitgeber keeps 1.2.0's one-wrap fast path and its full reduction both, Rust's `%` as the
  exact `_jnt_fmod`. No D11 change: CircadianClock's reader takes values as written. Its 4,870 rows pass at 0 ulp, the
  3,104 class-C rows among them. `tests/circadian.tcyr` holds circadian.rs's 15 tests and 4 doc tests (90 assertions),
  and its f64 twin passes. bhava's `alertness_from_activity` joins its call shapes, alone and fed a clock's activity
  (232 rows appended to `bhava.tsv`), with its 2 tests and doc example in `tests/bhava.tcyr`. The fuzz harness's
  FitnessTraits round trip now asks only for finite traits, as the other as-written readers' do (an infinite one
  writes `null`).
- **migration** (M5 part 2, `src/migration.cyr` with `src/migration_shared.cyr`; port-parity.md §32):
  MigrationStrategy, Season, MigrationPhase and NavigationMethod with their codecs and Debug; `migratory_urge` (its
  seasonal pulse |sin(TAU·day/365)| on the correctly rounded `sin`, two peaks a year); `migration_energy_cost` (mass to
  the −0.3 on the correctly rounded `powf`); `season_from_day`. The `u16` day saturates into its range through the new
  `_jnt_sat_u16` (ADR 002 row 7, as built). The urge clamps the conditions only in the arms that read them: the same
  bits, and the obligate bench goes from 83–84 to 72 ns (Rust: 6 ns). Its 2,964 rows pass at 0 ulp, the 2,482 class-C rows among them.
  `tests/migration.tcyr` holds migration.rs's 15 tests and 6 doc tests (83 assertions), and its f64 twin passes. The
  fuzz harness reads each enum and bounds the urge, the cost and the season on the input's bits.
- **bridge** (M5 part 3, `src/bridge.cyr`; port-parity.md §33): bridge.rs's eight conversions to and from raasta's,
  vanaspati's, badal's and garjan's plain values: `target_to_direction`, `group_spread_to_arrival_radius` (the
  correctly rounded `sqrt`, the group size saturated into u32's range), `canopy_to_concealment`,
  `food_to_foraging_weight`, `temperature_to_activity_scale` (the correctly rounded `exp`, both cut-offs inclusive),
  `precipitation_to_shelter_urgency`, `locomotion_to_footstep_params` and `threat_to_alarm_intensity`. An `[f32; 3]`
  is three consecutive values behind a pointer, and the footstep pair a `JntFootstepParams` record filled through an
  out-pointer (ADR 002 rows 4 and 5, as built). Its 3,488 rows pass at 0 ulp, the 834 class-C rows among them.
  `tests/bridge.tcyr` holds bridge.rs's 11 tests (45 assertions), and its f64 twin passes. The fuzz harness bounds
  every conversion on the input's bits.
- **The benchmark record's 56 twins** (M7 part 4): `scripts/bench_record.py` checks, in the gates, that each of
  1.2.0's 56 criterion benches has a Cyrius twin of the same name, and builds `docs/benchmarks-rust-v-cyrius.md`'s M7
  table from pinned `cyrius bench` rounds. Cyrius / Rust: geometric mean 12.7×, median 14×, 4.2× to 36.8× (the clamp
  calls `#inline` refuses and the correctly rounded transcendentals; each row returns the reference's bits).
- **Class F (1)** (M7 part 3; ADR 005's report; port-parity.md §39): `scripts/oracle/libm_model.py` models 1.2.0's
  `std` build: gen.py's f32 models with the host glibc's `expf`, `log1pf`, `sinf`, `cosf` and `powf` (ctypes), the
  whole corpus and the examples regenerated and compared row by row. On glibc 2.44, 33 of 177,169 rows differ, by 1
  or 2 ulp, all direct. 22 are the primitives' own rows and 11 behaviour rows. No discrete result changes, no session
  diverges, and the examples print the same text. The gates run it as a measured step; the migration guide and the
  README state the result.
- **Migration guide** (M7 part 2): `docs/guides/migration-2.0.md` maps 1.2.0's API onto 2.0.0's, row by row from ADR
  002: getting the library and the features, D4's names, the bits-in-an-`i64` f32 results and the f32 habits around
  them, records and methods, slices and `Option`, enums and integers, the four deliberate behaviour changes, soorat's
  ownership, JSON and Debug, errors, logging, accuracy and platforms.
- **Doc snippets** (M7 part 2): `scripts/doc_snippets.py` (gates and CI) builds every Cyrius block of the README and
  the guides, a fragment inside a `main` after the bundle's include, warning-free, and runs it: 14 of 14.
- **examples** (M7 part 1; port-parity.md §38): 1.2.0's four examples as `docs/examples/basic.cyr`, `breeding.cyr`,
  `ecosystem.cyr` and `social_group.cyr`, each built on `dist/jantu.cyr` as a consumer builds.
  - **The reference:** `gen.py` writes each one's output, `docs/examples/<name>.expected`, from the same calls on its
    models (f32, MPFR's transcendentals), formatted as core::fmt formats them.
  - **The check:** `scripts/examples.sh` (gates and CI) builds each warning-free and compares its output byte for
    byte. All four were identical on the first run.
  - **The formatter:** `docs/examples/show.cyr` writes Rust's `{:w.p}`, `{}`, `{:w}` and enum `{:?}` text. Its exact
    `{:.p}` stands in for the stdlib's `fmt_float_buf` (`UPSTREAM(L13)`), which at 0 decimals rounds every exact
    k + 0.5 down (1.5 prints `1.0`). jantu's addendum to sharira's open issue is drafted in `docs/development/issues/`.
  - **The ledger** lists the examples and fails if one is missing its port or its output.
- **soorat, part 3** (M6 part 3; port-parity.md §37; ADR 002 row 6, as built): the JSON and Debug of all nine types.
  - **The API:** `jnt_<type>_to_json`, `_from_json` and `_debug` for each, byte-identical to serde_json and Rust's
    derived Debug.
  - **Writers:** texts write as `String::from_utf8_lossy` reads them, and non-finite floats as `null`.
  - **Readers:** they build values with blocks of their own and refuse with nothing kept. `JntSwarmField` gains
    `density_len` and `velocity_len`, since 1.2.0's derive does not tie the lists to `dimensions`.
  - **Rows and tests:** 254 rows pass on the first run. soorat.rs's last two tests are ported (`tests/soorat.tcyr`,
    123 assertions in both tiers): all 363 of 1.2.0's tests now run.
  - **Fuzz:** every reader runs on the input with a round trip.
  - **DCE:** `scripts/dce_check.py` (gates and CI) proves a consumer that never calls soorat carries none of its 99
    functions.
  - **Bench (Cyrius only):** 100 agents' JSON written and read back in 1.0 ms.

  **M6 is complete.**
- **soorat, part 2** (M6 part 2, `src/soorat.cyr` with `src/soorat_shared.cyr`; port-parity.md §36; ADR 002 row 6, as
  built): AgentField of AgentViz, TerritoryMap of TerritoryRegion, MigrationPath, and SocialGraph of SocialNode and
  SocialEdge.
  - **Elements:** each `_new` copies its texts into blocks of its own (any bytes, kept as given). Node and edge ids
    saturate into u32's range, and the region's owner is a u64's word.
  - **Containers:** they grow by `_reserve` and `_push`, a push moving its element in as `Vec::push` does. `_len` /
    `_at` read them, `_drop` frees what each owns, and `_eq` is the derived `PartialEq`.
  - **Rows and tests:** 384 equality rows pass on the first run. `tests/soorat.tcyr` gains soorat.rs's four structure
    tests and the surface (91 assertions in both tiers).
  - **Fuzz:** the harness builds each structure from the input's bytes.
  - **Bench (Cyrius only):** an AgentField of 1,000 agents built and dropped in 153 µs.
- **soorat, part 1** (M6 part 1, `src/soorat.cyr`; port-parity.md §35; ADR 002 row 6, as built): `SwarmField`, the
  one allocating structure so far.
  - **Ownership:** `JntSwarmField` lives in the caller's storage, and its density and velocity buffers are freelist
    blocks that `jnt_swarm_field_drop` frees.
  - **`jnt_swarm_field_from_agents`:** 1.2.0's `axis_cells` (`ceil(extent / cell)`, at least one cell), the
    `MAX_CELLS` cap on each axis and on the product, and agents binned by Rust's saturating `as usize` after their
    `>= 0` checks. A failed allocation is Err(`JNT_ERR_OUT_OF_MEMORY`), never an abort.
  - **Reads and equality:** `jnt_swarm_field_cells`, `_density_at` and `_velocity_at` (NaN past the field), and the
    derived equality `jnt_swarm_field_eq`.
  - **Rows and tests:** 331 rows pass at 0 ulp, the `MAX_CELLS` grids and one past the cap among them.
    `tests/soorat.tcyr` holds soorat.rs's nine SwarmField tests and `from_agents`'s doc example (51 assertions), and
    its f64 twin passes.
  - **Fuzz:** the harness builds a field from the input's bits.
  - **P5:** the probe gains the module's full field, cap and 10,000-cycle soak.
  - **Speed:** folding `max_density` at occupied cells alone keeps the bits and takes the bench from 143 to 126 µs
    (Rust: 7.07 µs).
- **Reference scenarios, the M5 exit** (port-parity.md §34), scripted over the port's functions as M3's and M4's
  exits were, with rows appended (the earlier rows unchanged) and properties asserted in both tiers:
  - the daily activity waveform (Aschoff 1966; Daan & Aschoff 1975), a sample a minute: diurnal clocks peak once at
    noon, nocturnal ones at midnight, crepuscular ones twice, at dawn and dusk, and the mean is 1 − amplitude/2;
  - entrainment to a light cycle (Aschoff 1965; Pittendrigh & Daan 1976), day by day on `zeitgeber_correction`: a
    clock settles at the phase angle light + (24 − τ)/rate. It keeps slipping outside the range of entrainment, whose
    edges, 24/(1 ∓ rate/2), the script's first failing periods bracket;
  - the two-peak migration (Gwinner 1977, 1996; Berthold 1996): the obligate urge peaks on days 91 and 274 and bottoms
    at the solstices, with its passage seasons above the others; the condition-driven strategies follow no calendar.

  731 rows: circadian 716 (672 class T), migration 15 (class C). The suites reach 118 (circadian) and 106 (migration)
  assertions. **M5 is complete.**
- **Reference scenarios, M4 exit part 2** (port-parity.md §30), the foraging group, as part 1's:
  - optimal diet (MacArthur & Pianka 1966; Charnov 1976): the diet narrows as the best prey grows common, an excluded
    prey stays out however common (the zero-one rule), and the diet chosen has the best rate of any ranked prefix;
  - the marginal value theorem (Charnov 1976): longer journeys mean longer stays, faster depletion shorter, and the
    forager leaves at the rate-maximising tick;
  - giving-up densities on the landscape of fear (Brown 1988; Laundré et al. 2001): they rise with distance from refuge
    and fall with cover;
  - Holling's type II (1959): exactly half the ceiling at 1/(a·h).

  406 rows: foraging 136, landscape 240 (class C), coevolution 30. **M4 is complete.**
- **Reference scenarios, M4 exit part 1** (port-parity.md §29), scripted over the port's functions as the M3 exit's,
  rows appended (the earlier rows unchanged) and properties asserted in both tiers:
  - the hawk–dove ESS by replicator dynamics (Maynard Smith & Price 1973), converging to V/C from either side;
  - the bourgeois ESS (Maynard Smith & Parker 1976), uninvadable by hawks or doves while V < C;
  - the war of attrition (Enquist & Leimar 1983), shortening as the asymmetry grows;
  - the producer–scrounger equilibrium at Vickery et al.'s (1991) 1 − share − 1/G;
  - Kleiber's ¾ law with Levine's invariant heartbeats per lifetime;
  - Zahavi's handicap (Grafen 1990), the best display rising with condition.

  504 rows: gametheory 416, lifecycle 45 (class C), mating 43.
- **Reference scenarios** (the M3 exit; port-parity.md §21): Hamilton's rule (Hamilton 1964, with Haldane's "two
  brothers or eight cousins" and Sherman's alarm calls), emotional contagion through a group (Hatfield et al. 1993),
  and pheromone choice and quorum sensing (the double bridge of Goss et al. 1989 and Deneubourg et al. 1990; Seeley &
  Visscher 2004, Franks et al. 2003), scripted over the port's functions. They add 782 rows appended to the kin,
  contagion and swarm files (the earlier rows unchanged), and suite tests that assert the literature's properties in
  both tiers: the break-even ties and the haplodiploid sisters' lower threshold; an alarm's onset ordered by distance,
  a rank effect, convergence and a calm majority's suppression; convergence on the short branch, an exact even split
  on equal ones, evaporation escaping an early bias, and a higher quorum deciding later.
- **Slices**: `_jnt_at` / `_jnt64_at` read element i of a `&[f32]` / `&[f64]` and `_jnt_put` / `_jnt64_put` set one
  (`src/mathx.cyr`). A tier module reads a slice only through `_jnt_at`, which `gen_f64.py` renames, as no 32-bit load
  may appear in one; a caller builds the slice in a `var a: f32[N]`, which the transform makes `f64[N]`.
- **Generated constructor literals**: `gen.py` writes each module's `Default` and `new` literals as
  `src/<module>_data.cyr`, both tiers (instinct's weights and defaults; stress's `new`, which had been typed by hand;
  habituation's, with the first integer literal as a shared `const`; genetics' `default_genome`, each nested
  `HeritableTrait::new(g, h)` expanded to its two fields after checking that `new` stores them through a [0, 1] clamp).
  `_jnt_partial_cmp` / `_jnt64_partial_cmp` (Rust's `partial_cmp`) join `src/mathx.cyr`.
- **Codec helpers** for an all-float struct and a unit enum (`_jnt_jw_fields`, `_jnt_jr_fields`,
  `_jnt_fields_from_json` with `_jnt64_` twins, `_jnt_jw_variant`, `_jnt_variant_from_json`, `_jnt_dbg_fields`,
  `_jnt_dbg_variant`): each type's codec and Debug is a line. A refused document leaves the caller's struct untouched.
- **Fuzz**: `tests/jantu.fcyr` runs 50,000 seeded inputs through `JANTU_LOG`, the text writers, the JSON readers,
  `JantuError`'s codec, the float Debug writers and each module's readers, under `--poison --bounds`. Every number
  read writes back to text that reads to the same bits, and every struct read round-trips.
- **Golden rows**: `error`, 1,101 rows (messages, Display, Debug, a str's Debug, the JSON codec), checked against a
  Python model of Rust's text; `logging`, 140; `json`, 42,177; `debug`, 25,342; `stress`, 5,791; `instinct`, 1,319;
  `survival`, 4,781; `habituation`, 9,585; `memory`, 8,881; `social`, 6,207; `contagion`, 5,064; `kin`, 3,845; `pack`,
  2,600; `swarm`, 2,957; `territory`, 1,582; `signals`, 4,270; `foraging`, 3,734; `landscape`, 2,241; `gametheory`,
  3,573; `coevolution`, 4,003; `mating`, 2,487; `genetics`, 3,532; `lifecycle`, 3,002; `circadian`, 5,586; `migration`,
  2,979; `bridge`, 3,488; `soorat`, 969; `bhava`, 2,454. The corpus is 177,169 rows, all ok on four targets.
- **Tests**: `tests/error.tcyr` (80 assertions: error.rs's `error_display` and `implements_core_error` and
  JantuError's doc test), and `tests/math.tcyr` (17: math.rs's three tests, on the correctly rounded binary32 path).
- **`scripts/surface_parity.py`** and **`scripts/rust_test_ledger.py`** (after mastishk's), in the gates and in CI.
  The ledger also counts the 105 doc tests, each named after the item it documents, so it covers all 363 of 1.2.0's
  tests. Both scripts list what a later part of the same milestone delivers, rather than passing it silently.
- **Benchmarks**: `tests/jantu.bcyr` times the error writers. `docs/benchmarks-rust-v-cyrius.md` starts the record.
- **ADRs 001–005**: the port and its accepted decisions D1–D14; API divergences; correct rounding at both precisions;
  JSON byte-identical to serde_json and Rust's Debug text; two precision tiers, f32 first.
- **Reference tooling** (`scripts/oracle/`, Python + MPFR, no Rust): the golden corpus generator with both precision
  tiers (`g:` binary32, `f:` binary64 tokens), the MPFR binding and its accuracy check, the spec readers with D9's
  literal check, committed digests (the corpus itself is generated, never committed).
- **Math layer**: correctly rounded `exp`, `pow`, `sin`, `cos` (kimiya 2.0.1) and `log1p` (pramana 2.0.1), vendored by
  `scripts/vendor_crmath.py`; `src/crf32.cyr`, correctly rounded binary32 by narrowing with an exact midpoint
  tie-break; `src/mathx.cyr`, Rust's float semantics at both precisions; generated `src/constants.cyr`.
- **Parity harness** (`tests/parity.tcyr`): the golden rows, all ok, with binary32 ulp comparison.
- **`scripts/gen_f64.py`**: the f64 tier's transform of the f32 source, with a self-test, `--check` and `--file`
  (one file to its twin).
- **`scripts/gates.sh`**: one cleanliness and parity run. It covers the reference checks; the corpus on x86_64 ELF,
  `--bounds`, PE (wine) and aarch64 (qemu), one target at a time, with the same summary required from each; the
  probes; benches, fuzzing, coverage, fmt / lint / doc, the lock and `cyrius audit`.
- **Probes P0–P11** (`scripts/probes/`, `run.sh`; write-up in `docs/development/port-parity.md` §4). The gated ones
  pass on three targets:
  - **P0**: 18 f32 facts hold and 4 refusals are pinned;
  - **P2**: the exact `fmod` at both precisions, and circadian's zeitgeber, whose fast path gives different bits from
    its fallback in 5.9% of the cases that take it;
  - **P3**: an exhaustive midpoint scan of `crf32` and a 10⁷ cross-target sample;
  - **P4**: slices; **P5**: soorat's memory;
  - **P7**: JSON and Debug text, byte-identical, and 19 1.x document shapes through bayan;
  - **P8**: float hygiene; **P10**: bare metal and AGNOS;
  - **P11**: the f64 transform on `stress`, its tests and its bench.

  P1, P6 and P9 are measurements.
- **The binary32 midpoint list** (`scripts/oracle/f32_midpoints.tsv`). These are the 32 arguments at which
  `crf32`'s narrowing needs its tie-break: from all 2³² inputs of `expf`, `log1pf`, `sinf` and `cosf`, and every
  positive base of `powf` at the library's five exponents. Each is checked against MPFR, and they are the golden
  `midpoints` rows. Plain narrowing would misround 18 of them. The corpus is now 13,479 rows.
- **`scripts/oracle/cr_verify.py`** (after mastishk's): the vendored binary64 primitives against MPFR on three targets,
  with a tamper self-test.
- **`src/fmtf.cyr`**: selah 1.0.1's shortest-digit printer (serde_json's f32 and f64 text, Rust's Display and Debug),
  vendored by `scripts/vendor_fmtf.py` with `--check`. It joined `[lib]` with `src/json.cyr` at M1 part 3.
- **Upstream drafts** (`docs/development/issues/`): addenda to nine open issues in ganita, cyrius and bayan, and two
  new cyrius requests (a WASM target; `f32` as a generic type argument).
- **ADR 005** gains P6's stall and rate tables in both tiers. They also list the slow processes the plan's model had
  missed: chronic-stress decay, small per-call amounts, sensitization at large values, and pheromone evaporation.

### Fixed
- **`rustsrc.decimal_to`** took MPFR's success flag for its ternary value, so a decimal text could double-round on its
  way to a subnormal binary32. It now uses `mpfr_strtofr`, and the model agrees with all 24,060 of selah's recorded
  Rust rows.

### Performance
- **The binary32 exp** (`_jnt_cr_expf`, M2): a binary64 evaluation to 2⁻⁴⁵ and a rounding test on its bits come
  before the exact path, which takes the rest. That is CORE-MATH's method for binary32 functions; about 1 argument in
  10⁶ falls back. Probe P12 (`scripts/probes/p12_expf.py --scan`) compares the two over all 2³² binary32 arguments: 0
  differ, and the fast value's largest error is 165 binary64 ulps against a guard of 1,024. `expf` goes from 52 to
  26 ns and `stress/recover` from 148 to 92 ns (Rust: 20 ns), pinned, at a load average of 8. A strided sample of the
  scan runs in the gates on x86_64 ELF, aarch64 and PE.
- **The binary32 log1p** (`_jnt_cr_log1pf`, between M4's parts): the exp's method. A binary64 evaluation to 2⁻⁴⁸ (the
  series below 2⁻⁸, kimiya's ln reduction and table above) and the same rounding test come before the exact path,
  which takes the rest. Probe P13 (`scripts/probes/p13_log1pf.py --scan`) compares the two over all 2³² binary32
  arguments: 0 differ, the fast value's largest error is 5 binary64 ulps against a guard of 1,024, and 5,771 arguments
  fall back. `log1pf` goes from 98–99 to 35–37 ns (23–24 ns below 2⁻⁸) and `landscape/perceived_risk` from 139–147 to
  67–68 ns (Rust: 6 ns), pinned. A strided sample of the scan runs in the probe gate on x86_64 ELF, aarch64 and PE.
- **The binary32 sin and cos** (`_jnt_cr_sinf`, `_jnt_cr_cosf`, after M5 part 1): the same method for 0 < |x| < 2²⁰.
  kimiya's Cody–Waite reduction by π/2 and its sin/cos table at i/256, in plain binary64 (no binary32 below 2²⁰ lies
  within 2⁻²⁷·⁸ of a multiple of π/2), give a value within 2⁻⁴⁹ of f(|x|), then the same rounding test. Probe P15
  (`scripts/probes/p15_sincosf.py --scan`) compares the two over all 2³² binary32 arguments of each: 0 differ, the fast
  value's largest error 3 binary64 ulps against a guard of 1,024, about 2,000 fallbacks each. `sinf` goes from 96 to
  45–46 ns and `cosf` from 94–95 to 44–46 ns. circadian's `activity_level` goes from 123–128 to 70–71 ns (Rust: 2 ns),
  pinned. A strided sample runs in the probe gate on x86_64 ELF, aarch64 and PE.
- **The binary32 pow** (`_jnt_cr_powf`, after M4 part 7): the same method, for x > 0 and y ≠ 0 finite with a normal
  binary32 result. ln x is a double-double on kimiya's table, exact in its reduction for a binary32 x; y·ln x keeps an
  exact high part by y's 24 bits; e^t comes from kimiya's exp table. That gives a value within 2⁻⁵⁰ of x^y, then the
  same rounding test; the exact path takes the rest. Two arguments cannot be scanned exhaustively, so probe P14
  (`scripts/probes/p14_powf.py`) compares the two on every binary32 x at jantu's exponents (0.75, 0.25, −0.25, −0.3)
  and at 0.5 and 2, and on 2³⁰ seeded pairs. 0 differ, and the fast value's largest error is 1 binary64 ulp against a
  guard of 1,024. `powf` goes from 145 to 88–89 ns, and lifecycle's three laws from 157–165 to 96–97 ns (Rust: 5 ns),
  pinned. Samples of both modes run in the probe gate on x86_64 ELF, aarch64 and PE.
- **`_jnt_at` inlined** (M3 part 1): `#inline` on the slice reader takes `social/group_cohesion_100` from 461–474 ns
  to 278–284 ns (Rust: 40 ns), pinned, three rounds each at a load average of 5.
- **`_jnt_f32_is_mid`** decides with two integer tests on the bits for every normal binary32 result. That cut the
  binary32 tie-break's overhead from about 50 ns to about 6 ns a call (P9: `_jnt_cr_expf` 65 ns, against 59 ns for
  the binary64 primitive, loop floor included).

## [1.2.0] - 2026-12-01

P(-1) scaffold-hardening release: full audit with toolchain and dependency refresh.

### Changed
- **MSRV 1.89 → 1.100** (edition 2024, already the latest edition). Consumers on older toolchains should stay on 1.1.x
- **Float math is selected by the `std` feature** (`math` module). With `std`: platform intrinsics, unchanged from 1.1.0. Without `std`: `libm`, which is portable and bit-identical across platforms but slower (`powf` ~35 ns vs ~5 ns, `exp` ~10–15 ns slower, measured on the all-libm run in `bench-history.csv`). **Migration:** 1.1.0 default-feature builds on hosted targets silently got std's intrinsics because `std` leaked in through `thiserror`; to keep that speed, enable `features = ["std"]`. (bhava's `instinct` feature should forward `jantu/std`.)
- `thiserror` used with `default-features = false`; the `std` feature now forwards to `serde/std` and `thiserror/std`
- `personality` feature is now a deprecated no-op (bhava depends on jantu via bhava's `instinct` feature, not the other way round; jantu never used bhava)
- `logging::init()` no longer panics when a global subscriber is already installed
- Dev-dependency criterion 0.5 → 0.8 (benches use `std::hint::black_box`)
- CI: `actions/checkout` v4 → v7, `codecov/codecov-action` v4 → v7, `softprops/action-gh-release` v2 → v3, prebuilt `cargo-audit`/`cargo-llvm-cov` via `taiki-e/install-action`
- `scripts/bench-history.sh` labels each run (`# <timestamp> v<version> <sha>`) and benches with `--all-features`
- `cargo deny` license allowlist trimmed to licenses actually present

### Added
- `logging::try_init()` returning whether the subscriber was installed
- `SwarmField::MAX_CELLS` (2048²) allocation cap
- `impl Default for BehavioralGenome`
- `JantuError` now derives `Clone`, `PartialEq`, `Eq`, `Serialize`, `Deserialize`
- CI jobs: bare-metal `no_std` (`thumbv7em-none-eabihf`) and WASM builds, `--no-default-features` test/clippy runs
- Makefile targets `nostd` and `msrv`
- Benchmarks for `foraging`, `gametheory`, `kin`, `landscape`, `bridge`, and `integration::soorat`; `pack/food_share_10000`
- Serde roundtrip tests for `PriorityWeights`, `JantuError`, and all `integration::soorat` types

### Fixed
- **`no_std` build was not actually `no_std`**: `thiserror`'s default `std` feature linked `std` into the graph, which silently made std-only `f32::exp`/`powf`/`cos`/`sqrt` available. On bare-metal targets 1.1.0 failed to compile. Now verified on `thumbv7em-none-eabihf`
- **`cargo test` with default features did not compile** (`vec!`/`to_string` missing under `no_std`); CI only ran `--all-features`
- **`SwarmField::from_agents` unbounded allocation**: a small `cell_size` or non-finite bounds overflowed `nx * nz` (panic in debug) or requested a multi-gigabyte / `usize::MAX` allocation (abort). Grids are now validated and capped
- **`SwarmField::from_agents` miscounted out-of-grid agents**: negative offsets and NaN positions saturated to cell 0 on the float→int cast, so every agent left of/below the grid landed in row/column 0. `dimensions` could also disagree with `density.len()` on degenerate grids
- **`migratory_urge` seasonal peaks** (`Obligate`, `Partial`): `|cos(2φ)|` produced four peaks per year (including both solstices) instead of the documented two. Now `|sin(φ)|`: peaks at day ~91 (spring) and ~274 (autumn), minima at the solstices
- **`zeitgeber_correction`** only wrapped once, so phases more than 1.5 periods apart (e.g. cumulative simulation hours) took the long way round. Now uses a full modular wrap
- **`DriveLevel` / `HierarchyPosition` invariant**: NaN passed through `clamp`, and derived `Deserialize` bypassed the constructor so untrusted input could set any value. Both now clamp on construction, mutation, and deserialization (wire format unchanged)
- **`food_share`** summed an arithmetic series in an O(n) loop (~4·10⁹ iterations at `u32::MAX`); replaced with the closed form
- MSRV CI job never tested the MSRV: `rust-toolchain.toml` (`channel = "stable"`) overrode the installed toolchain. Now uses `cargo +1.100`
- Robustness: negative `prey_difficulty` (`hunt_success_probability`), negative intruder strength (`territorial_response`), negative handling time (`functional_response_type2`), negative elapsed time (`social_recognition`), NaN mass (`allometric_scale`, `migration_energy_cost`), non-finite periods (`CircadianClock::activity_level`), and inconsistent clamping in `should_alarm_call`
- Doc/code mismatches: memory "power-law" forgetting (exponential), signals "inverse square" (quadratic falloff), coevolution "tanh-like", bridge "exponential"/"mass ∝ size³" comments
- Docs: README/usage/architecture module and feature tables (missing six modules, `soorat-compat`), SECURITY supported versions and dependency list, roadmap (1.1.0 work still unchecked)

### Removed
- Unused dependencies: `bhava`, `hisab`, `tracing` (and transitively `chrono`, clearing RUSTSEC-2026-0543 from `cargo audit`); `Cargo.lock` 100 → 90 crates. Default build now depends only on `serde`, `thiserror`, `libm` (plus their proc-macro build deps)
- `homepage` manifest key (duplicated `repository`, flagged by cargo)

### Performance

Criterion, `--all-features`, same machine; baseline = 1.1.0 (8778f1c) built from a clean `git archive`. Both runs are labelled in `bench-history.csv`.

| Benchmark | 1.1.0 | 1.2.0 | Note |
|-----------|------:|------:|------|
| `pack/food_share` (n = 10) | 9 ns | 1 ns | O(n) loop → closed form |
| `pack/food_share_10000` | — | 1 ns | constant time at any pack size |
| `migration/migratory_urge_obligate` | 9 ns | 6 ns | `abs(sin φ)` replaces `abs(cos 2φ)` |
| `mating/selection_pressure` | 6 ns | 4 ns | |
| `circadian/zeitgeber_correction` | 2 ns | 2 ns | full wrap added with no cost on the in-cycle fast path |
| `soorat/swarm_field_1000_agents_64x64` | — | 7.1 µs | new |

No benchmark regressed by ≥ 2 ns. 16 new benchmarks (40 → 56). The `no_std` path (`libm`) is slower for transcendentals — `powf` ~35 ns vs ~5 ns, `exp` +10–15 ns — per the superseded all-libm run recorded in `bench-history.csv`.

### Stats

- `--all-features`: 252 unit + 6 integration + 105 doc-tests = **363 tests passing** (was 335)
- `--no-default-features`: 236 unit + 6 integration + 103 doc-tests = **345 passing** (did not compile in 1.1.0)
- 56 criterion benchmarks
- Clippy clean with `--all-features` and `--no-default-features` (`-D warnings`); `cargo audit` clean; `cargo deny` clean with no stray allowances
- Builds verified: `thumbv7em-none-eabihf` (bare-metal `no_std`, with and without `soorat-compat`), `wasm32-unknown-unknown`, MSRV 1.100

## [1.1.0]

### Added
- **bridge** — cross-crate primitive-value bridges for raasta (target direction, group arrival radius), vanaspati (canopy concealment, food foraging weight), badal (temperature to activity, precipitation to shelter urgency), garjan (locomotion to footstep params, threat to alarm intensity)
- **integration/soorat** — feature-gated `soorat-compat` module with visualization data structures: `AgentField` (positions, headings, states), `TerritoryMap` (ownership regions), `MigrationPath` (waypoint sequences), `SocialGraph` (rank/relationship network), `SwarmField` (density/velocity grid from agent positions)

### Updated
- bhava 1.0.0 -> 1.2.0, hisab 1.1.0 -> 1.3.0, zerocopy 0.8.47 -> 0.8.48

## [Unreleased-pre-1.1]

### Added

- **foraging** module: `PreyItem` profitability, `should_pursue()` optimal diet (MacArthur & Pianka 1966), `should_leave_patch()` marginal value theorem (Charnov 1976), `giving_up_density()` (Brown 1988), `vigilance_fraction()` with group dilution
- **gametheory** module: `hawk_dove_ess()` ESS frequency (Maynard Smith & Price 1973), `hawk_dove_payoff()`, `bourgeois_payoff()` owner-intruder strategy, `war_of_attrition_duration()`, `producer_payoff()` frequency-dependent scrounging
- **kin** module: `hamiltons_rule()` (Hamilton 1964), `Relatedness` constants (clone through first cousin + haplodiploid), `inclusive_fitness()`, `should_alarm_call()` with predation risk
- **landscape** module: `perceived_risk()` spatial fear (Laundré 2001), `fear_foraging_efficiency()` state-dependent risk-taking, `group_dilution()` many-eyes/dilution effect, `net_habitat_value()` risk-adjusted quality
- `allometric_scale()` general function for taxa-specific scaling exponents
- `PriorityWeights` configurable struct replacing hardcoded instinct multipliers
- `update_priority_with()` for species-specific instinct tuning
- Re-added `hisab` as optional dependency behind `std` feature (easing, interpolation, spring dynamics)
- Bhava integration: jantu is now an optional dependency of bhava 1.1.1 (`instinct` feature)

### Changed

- **stress**: acute decay changed from linear to exponential (cortisol half-life model)
- **stress**: chronic decay changed from linear to exponential
- **memory**: `forget()` changed from linear to exponential decay with reinforcement protection
- **swarm**: `Pheromone::evaporate()` changed from subtractive to multiplicative decay

### Fixed

- **contagion**: corrected "inverse-square falloff" documentation to "quadratic proximity falloff"

### Stats

- 207 unit tests + 6 integration tests + 103 doc-tests = **316 tests passing**
- 22 modules (up from 18)
- 40 criterion benchmarks, all sub-50ns
- Zero clippy warnings, zero `cargo audit` advisories
- `wasm32-unknown-unknown` build verified

## [1.0.0] - 2026-03-26

### Added

- **`no_std` support**: crate is now `no_std + alloc` by default — works on embedded targets and WASM without feature flags
- **WASM target**: verified compilation for `wasm32-unknown-unknown`
- **`std` feature flag**: opt-in for standard library; `logging` feature now implies `std`
- **Complete documentation**: doc-tests with examples on every public type, function, and enum (80 doc-tests, up from 28)
- **Usage guide**: `docs/guides/usage.md` with patterns for drive-based behavior, serialization, and module reference
- **habituation** module: `StimulusResponse` with dual-process (Groves & Thompson 1970) habituation/sensitization, `HabituationParams` config, `dishabituation_boost()`, `generalized_habituation()` with quadratic similarity falloff. Intensity-dampened habituation rate ensures strong stimuli sensitize rather than habituate
- **circadian** module: `CircadianClock` with sinusoidal activity oscillator, `ActivityPattern` enum (Diurnal/Nocturnal/Crepuscular/Cathemeral), `drive_modifier()` for rest-inverse scaling, `zeitgeber_correction()` for light-cycle entrainment with wraparound. Supports custom periods for non-Earth environments
- **contagion** module: `EmotionalState` enum (Fear/Aggression/Calm/Excitement), `Susceptibility` profile with rank/arousal modulation, `emotional_influence()` with inverse-square proximity falloff and rank boost, `aggregate_pressure()` for group-level emotional dominance, `contagion_transfer()` with state-match amplification
- **migration** module: `MigrationStrategy` enum (Obligate/Facultative/Partial/Sedentary/Nomadic), `Season`, `MigrationPhase`, `NavigationMethod` enums, `migratory_urge()` with strategy-specific seasonal/condition triggers, `migration_energy_cost()` with allometric scaling and flight efficiency, `season_from_day()`
- **mating** module: `MatingSystem` enum (Monogamous/Polygynous/Polyandrous/Promiscuous/Lek), `CourtshipPhase` enum (6 phases), `FitnessTraits` with weighted attractiveness scoring, `mate_acceptance()` with competition-adjusted thresholds, `display_cost()` implementing Zahavi's handicap principle (quadratic cost), `selection_pressure()` from operational sex ratio
- **coevolution** module: `EcologicalRole` enum, `ArmsRaceTrait` enum (6 trait categories), `TraitMatchup` with predator/prey advantage calculation, `trait_pressure()` with deficit-driven selection and diminishing returns, `red_queen_balance()`, `encounter_rate()` (Lotka-Volterra), `functional_response_type2()` (Holling Type II saturation)
- **stress** module: `StressorType` enum (6 categories), `StressState` with acute/chronic/resilience three-axis model (McEwen & Stellar 1993), `stress_drive_modifier()` amplifying anxiety drives and suppressing luxury drives, `immune_function()` computing immunosuppression from chronic stress
- **memory** module: `MemoryType` enum (7 categories), `MemoryTrace` with reinforcement-protected power-law forgetting, `neophobia_modifier()`, `spatial_reliability()` accounting for environment stability, `social_recognition()` with asymptotic encounter buildup and exponential decay
- **signals** module: `SignalModality` enum (6 channels), `SignalFunction` enum (8 purposes), `Signal` struct with honesty scoring, `signal_range()` with modality-specific propagation, `signal_cost()` implementing handicap principle, `detection_probability()` with sigmoid SNR function, `receiver_response()` with trust/familiarity/relevance weighting
- **genetics** module: `HeritableTrait` with genotype/heritability split and `phenotype()` expression, `BehavioralGenome` (5-trait personality: aggression/boldness/sociability/activity/exploration), `inherit_trait()` midparent blending with mutation, `crossover()` for full genome reproduction, `genome_fitness()` with weighted environment interaction
- 40 criterion benchmarks covering all modules (all sub-60ns)
- 166 unit tests + 6 integration tests, all passing

### Changed

- Replaced all `std::` references with `core::` equivalents for `no_std` compatibility
- serde dependency now uses `default-features = false` with `derive` + `alloc` features
- tracing dependency now uses `default-features = false`
- `logging` feature now requires `std` feature

### Removed

- Unused `hisab` dependency

### Fixed

- Removed `unwrap()` in `survival::select_threat_response()` — replaced with `map_or` fallback
- Fixed deprecated license identifier `GPL-3.0` → `GPL-3.0-only` in `Cargo.toml`
- Fixed unnecessary parentheses clippy lint in `pack::food_share()`

### Stats

- 166 unit tests + 6 integration tests + 80 doc-tests = **252 tests passing**
- 40 criterion benchmarks, all sub-50ns (heaviest: `group_cohesion_100` at 47ns)
- Zero clippy warnings (`--all-features --all-targets -D warnings`)
- Zero `cargo audit` advisories
- Zero `unsafe` blocks
- `wasm32-unknown-unknown` build verified

## [0.1.0] - 2026-03-26

### Added

- **instinct** module: `DriveLevel` (clamped 0-1 wrapper), `InstinctType` enum (9 drive types based on Tinbergen's ethological framework), `Instinct` struct with priority-weighted update system, `dominant_instinct()` selector
- **survival** module: `SurvivalState` enum (7 states), `ThreatResponse` enum implementing the 4F model (fight/flight/freeze/fawn), `select_threat_response()` with trait-based scoring
- **territory** module: `TerritoryMark` struct with decay and activity detection, `territorial_response()` aggression modifier
- **social** module: `SocialRole` enum (10 roles), `HierarchyPosition` (clamped 0-1 wrapper) with dominance contests, `group_cohesion()` distance-based calculation
- **swarm** module: `SwarmBehavior` enum, `Pheromone` struct with evaporation, `PheromoneType` enum, `path_selection_probability()` for ant-colony-style routing, `quorum_reached()` for collective decision-making
- **pack** module: `HuntPhase` enum (6 phases), `hunt_success_probability()` sigmoid with diminishing returns (capped at 95%), `food_share()` rank-based distribution
- **lifecycle** module: `LifeStage` enum (6 stages), Kleiber's law implementations for `basal_metabolic_rate()` (M^0.75), `estimated_lifespan_years()` (M^0.25), `heart_rate_bpm()` (M^-0.25)
- **error** module: `JantuError` enum with `thiserror` integration
- **logging** feature: optional tracing-subscriber with `JANTU_LOG` env filter
- **personality** feature: optional bhava personality system integration
- Serde `Serialize`/`Deserialize` on all types
- `#[non_exhaustive]` on all public enums
- `#[must_use]` on all pure functions
- Criterion benchmarks for all core functions
- Serde roundtrip tests for all types
- Integration tests covering cross-module creature behavior scenarios

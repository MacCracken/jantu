# Roadmap

## Now: the Cyrius port

jantu is moving from Rust to Cyrius. Rust 1.2.0 is the last Rust release and the functional spec, frozen in
`rust-old/`. The plan of record is [`jantu-port-plan.md`](jantu-port-plan.md), its decisions are in
[ADR 001](../adr/001-cyrius-port-rust-spec-accuracy-reference.md), and progress is in [`state.md`](state.md).

| Milestone | Scope | Release |
|---|---|---|
| M0 | scaffold, Python + MPFR reference tooling, parity harness, probes | — |
| M1 | foundation: correctly rounded primitives (binary64 and binary32), NaN-semantic helpers, errors, logging, JSON, Debug (done 2026-12-02) | — |
| M2 | drives and state: instinct, survival, stress, habituation, memory; the M2 reference scenarios and bhava's M2 call shapes (done 2026-12-02) | — |
| M3 | social and group: social, contagion, kin, pack, swarm, territory, signals; the M3 reference scenarios and bhava's M3 call shapes (done 2026-12-03) | — |
| M4 | ecology and life history: foraging, landscape, gametheory, coevolution, mating, genetics, lifecycle; the M4 reference scenarios, bhava's landscape and genome shapes (done 2026-12-03) | — |
| M5 | rhythms, movement and bridges: circadian, migration, bridge; the M5 reference scenarios and bhava's alertness shape (done 2026-12-03) | — |
| M6 | visualization: soorat, its nine types freelist-owned with their JSON and Debug, DCE checked (done 2026-12-03) | — |
| M7 | the f32 tier: the same types as 1.2.0, correctly rounded at binary32 (done 2026-12-03: the four examples, the docs for Cyrius, class F (1), the benchmark record, the release) | **2.0.0** |
| P(-1) | the hardening pass on 2.0.0: an audit of `src/`, the tooling and the docs, and its repairs ([`audit-2.0.1.md`](audit-2.0.1.md); done 2026-12-04) | **2.0.1** |
| — | a patch for bhava's Cyrius port: kimiya 2.0.2 and pramana 2.0.2 re-vendored (kimiya's tables as `const` literals: no static data), bhava 2.1.0's call shapes, bhava recorded as a Cyrius consumer (done 2026-12-09) | **2.0.2** |
| M8 | the f64 tier (`jnt64_*`), generated from the f32 source, after 2.0.2: `[lib.f64]` (`dist/jantu-f64.cyr`, standalone) and `[lib.dual]` (`dist/jantu-dual.cyr`), the f64 golden corpus, suites, benches and fuzzing; for bhava 3.1.0's (its M12) f64 `instinct` bridge, which calls the `jnt64_*` twins of the names its f32 bridge calls (done 2026-12-11) | **2.1.0** |
| — | the move to cyrius 6.7.24: the vendored math and float printer, the JSON pre-pass and the other stand-ins give way to the stdlib, which has what they stood in for since cyrius 6.7.19 to 6.7.23 (port plan §10); one stays, for Grapheme_Extend (L8) (done 2026-12-24) | **2.2.0** |

## Completed

### 1.2.0 — P(-1) audit & hardening (the final Rust release)
- [x] Genuine `no_std`: libm float math without `std` (intrinsics with `std`); thiserror without `std`; bare-metal CI target
- [x] Default-feature (`no_std`) test suite compiles and runs (`cargo test --no-default-features`)
- [x] MSRV 1.100, criterion 0.8, unused dependencies removed (bhava, hisab, tracing)
- [x] `SwarmField::from_agents` bounded allocation + out-of-grid/NaN agent rejection
- [x] `migratory_urge` seasonal peaks corrected (two equinox passages, not four)
- [x] `zeitgeber_correction` full modular wrap; clamped newtypes total (NaN, deserialization)
- [x] `food_share` O(1) closed form
- [x] Benchmarks for foraging, gametheory, kin, landscape, bridge, soorat
- [x] CI: no_std/WASM job, real MSRV job, feature matrix, current action versions

### 1.1.0 — Cross-crate bridges & soorat integration
- [x] `bridge.rs` — primitive-value conversions for raasta, vanaspati, badal, garjan
- [x] `integration/soorat.rs` (`soorat-compat`) — `AgentField`, `TerritoryMap`, `MigrationPath`, `SocialGraph`, `SwarmField`

### 1.0.x
- [x] `no_std + alloc` default, WASM, 22 modules (foraging, gametheory, kin, landscape, …)

## The 1.2.0 backlog, mapped to the port (port plan D11)

**In 2.0.0** (API fixes; ADR 002 rows 8–11), shipped:
- [x] **instinct**: `dominant_instinct` demotes a NaN priority instead of depending on input order
- [x] **range-documented structs** (`Susceptibility`, `TraitMatchup`, `HeritableTrait`, `Signal`, `MemoryTrace`):
  constructors clamp and the JSON readers clamp on read (Cyrius fields are public, so read-time validation stands in
  for private fields)
- [x] **soorat**: `TerritoryRegion::owner_id` becomes u64, like `TerritoryMark::owner_id`
- [x] **gametheory**: `bourgeois_payoff` drops its unused `_contest_cost` parameter

**Met by the port's design:**
- [x] Bit-identical results on every platform (the "force `libm`" opt-in): correctly rounded primitives in both tiers
  (ADR 003), checked on three targets
- Benchmarking the `no_std` path: not applicable, since Cyrius has no `std` / `no_std` split

**In 2.3** (model changes, after the f64 tier; planned as 2.2 until 2.2.0 went to the move to cyrius 6.7.24; no new
physics in 2.0 to 2.2). bhava's Cyrius port is a consumer
(`state.md`), and its reference is bhava 2.1.0 over jantu 1.2.0's models. A model change that alters a value bhava
reads ships opt-in (a new function or parameter, the old behaviour kept) or is announced to bhava before its tag:
- [ ] **habituation**: sensitization accumulates linearly with no ceiling between `decay()` calls — a saturating form.
  It changes `response_multiplier`, which bhava's `reactivity_from_habituation` reads, so bhava's value would no longer
  be 2.1.0's reference: opt-in, or announced to bhava
- [ ] **bridge**: `temperature_to_activity_scale` drops from ~0.17 to 0.0 at the −10 °C / 50 °C cut-offs — taper to
  zero. No bhava bridge calls jantu's `bridge` module (bhava 2.1.0's `compat.rs`); the rule above holds for whoever
  does
- [ ] A benchmark regression gate against the Cyrius record

## v2.0 Criteria (met by the port's 2.0.0)

- Range-documented structs enforce their invariants — validating constructors and readers (ADR 002 row 11)
- Consistent entity-id type across `territory` and `integration::soorat` (row 8)
- Unused parameters removed (row 9); the deprecated `personality` feature is not carried
- A migration guide for every breaking change (`docs/guides/migration-2.0.md`, M7)

## After the port

- **2.0.1** (done 2026-12-04): the P(-1) audit's repairs ([`audit-2.0.1.md`](audit-2.0.1.md)) and bit-identical performance work.
- **2.0.2** (done 2026-12-09): kimiya 2.0.2 and pramana 2.0.2 re-vendored (kimiya's tables as `const` string
  literals, a signaling NaN quieted), bhava 2.1.0's call shapes, and bhava's Cyrius port recorded as a consumer.
  Every non-NaN result is 2.0.1's.
- **2.1.0** (done 2026-12-11): the f64 tier (M8), generated from the f32 source; `dist/jantu-f64.cyr` and
  `dist/jantu-dual.cyr`. The f32 tier's results are 2.0.2's.
- **After 2.1.0**: replace the tooling's reads of `rust-old/` (gen.py through `rustsrc.py`, the ledgers,
  `bench_record.py`, `libm_model.py`, the probes) with a committed extract, then delete `rust-old/` (the maintainer).
  A deprecation notice for crates.io 1.2.x. (The zugot recipe installs the Cyrius bundles since its 2.1.0.)
- **2.2.0** (done 2026-12-24): the move to cyrius 6.7.24. The stand-ins the port carried for the language and its
  stdlib are gone but one: `src/ucd.cyr` waits for Grapheme_Extend in `lib/unicode` (L8). A WASM build still waits for
  a compiler target (L4). Both requests are drafts in [`issues/`](issues/), for the maintainer to file.
- **What cyrius 6.7.19 to 6.7.23 made possible, and jantu has not taken:**
  - [ ] **Typed f32 returns and `const` f32 constants** (L6). A public f32-tier function would return `: f32`, not its
    bits in an `i64`, and the f32 constants (the eight relatedness values) would be `const`s. Both change what a caller
    may write today: integer arithmetic on a result's bits (`f(x) + 1`) would give another answer with only a warning,
    and `&JNT_KIN_RELATEDNESS_CLONE` would be refused. They wait for the next major version.
  - [ ] **One generic body for both tiers** (L5), in place of `scripts/gen_f64.py`. `f32` is a type argument now, but
    the two tiers' structs and functions are public under their own names, so generic bodies would still need a second
    set of names over them. A decision for the maintainer; nothing waits on it.
- **2.4 onward**, the feature list:
  - [ ] Boids/flocking (Reynolds 1986) — vertebrate herding, schooling, flocking
  - [ ] Play behavior — locomotor/object/social play, context-dependent activation
  - [ ] Thermoregulation — ectotherm shuttling, endotherm energy costs, huddling
  - [ ] Parasite behavioral manipulation — host behavior modification by parasites
  - [ ] Ideal free distribution (Fretwell & Lucas 1970) — habitat selection model
  - [ ] Producer-scrounger dynamics — frequency-dependent equilibrium (payoff function exists in `gametheory`)
  - [ ] Sleep/torpor (Borbély two-process) — sleep pressure, hibernation, ultradian rhythms
  - [ ] Coalition formation and reciprocal altruism (Trivers 1971)
  - [ ] Behavioral inertia / hysteresis in instinct switching
  - [ ] Batched creature updates on Cyrius's `f32v4` / `f32v8` SIMD types, benchmark-driven
  - [ ] Integration guides for kiran and joshua

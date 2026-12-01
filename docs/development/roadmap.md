# Roadmap

## Completed

### 1.2.0 — P(-1) audit & hardening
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

## Backlog

Findings from the 1.2.0 audit deferred because they change model behavior or public API:

- [ ] **habituation**: sensitization accumulates linearly with no ceiling between `decay()` calls — consider a saturating form (behavior change)
- [ ] **bridge**: `temperature_to_activity_scale` drops from ~0.17 to 0.0 at the −10 °C / 50 °C cut-offs — consider tapering to zero (behavior change)
- [ ] **instinct**: `dominant_instinct` ordering is input-order-dependent if a custom `PriorityWeights` contains NaN — consider `total_cmp` with NaN demotion
- [ ] **range-documented structs** (`Susceptibility`, `TraitMatchup`, `HeritableTrait`, `Signal`, `MemoryTrace`): public fields bypass constructor clamping, and derived `Deserialize` accepts out-of-range values — consider private fields + accessors (breaking, 2.0)
- [ ] **soorat**: `TerritoryRegion::owner_id` is `u32` while `TerritoryMark::owner_id` is `u64` (breaking, 2.0)
- [ ] **gametheory**: `bourgeois_payoff` takes an unused `_contest_cost` parameter (breaking, 2.0)
- [ ] Benchmark regression gate in CI (compare against `bench-history.csv`)
- [ ] Opt-in feature to force `libm` under `std` for cross-platform bit-identical results (lockstep networking in kiran, reproducible joshua runs)
- [ ] Benchmark the `no_std` (libm) path in `bench-history.sh` alongside `--all-features`

## Future

- [ ] Boids/flocking (Reynolds 1986) — vertebrate herding, schooling, flocking
- [ ] Play behavior — locomotor/object/social play, context-dependent activation
- [ ] Thermoregulation — ectotherm shuttling, endotherm energy costs, huddling
- [ ] Parasite behavioral manipulation — host behavior modification by parasites
- [ ] Ideal free distribution (Fretwell & Lucas 1970) — habitat selection model
- [ ] Producer-scrounger dynamics — frequency-dependent equilibrium (payoff function exists in `gametheory`)
- [ ] Sleep/torpor (Borbély two-process) — sleep pressure, hibernation, ultradian rhythms
- [ ] Coalition formation and reciprocal altruism (Trivers 1971)
- [ ] Behavioral inertia / hysteresis in instinct switching
- [ ] Benchmark-driven SIMD optimizations for batch creature updates
- [ ] Integration guides for kiran and joshua

## v2.0 Criteria

A 2.0 release is warranted once the breaking backlog items above are batched:

- Range-documented structs enforce their invariants (private fields, validating `Deserialize`)
- Consistent entity-id type across `territory` and `integration::soorat`
- Unused parameters removed; deprecated `personality` feature removed
- Migration guide in CHANGELOG for every breaking change

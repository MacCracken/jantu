# scripts/oracle — jantu's reference: golden rows, generated data, and their checks

The reference is **accuracy** (ADR 001), at each precision tier's own precision (D1, ADR 005): each golden value is its
function evaluated with every operation and every transcendental correctly rounded (MPFR), in binary32 for the f32
tier (`g:` tokens) and binary64 for the f64 tier (`f:` tokens), in the operation order of jantu 1.2.0's source.
`rust-old/` is the **functional spec**: these tools read it as text and run no Rust. The parity harness
(`tests/parity.tcyr`) replays every row against the Cyrius port, the second implementation. Python 3 (stdlib only) and
MPFR (`libmpfr.so.6`, through ctypes).

```sh
python3 -I -B scripts/oracle/gen.py --write .        # write tests/golden/ (never committed) and the generated files
python3 -I -B scripts/oracle/gen.py --check .        # regenerate in memory: golden digests and generated files agree
python3 -I -B scripts/oracle/gen.py --digests .      # rewrite digests.txt, after a reviewed change only
python3 -I -B scripts/oracle/mpfr_ref.py             # the MPFR binding's self-checks
python3 -I -B scripts/oracle/mpfr_ref.py --check .   # every class-C row against MPFR, at its precision
python3 -I -B scripts/vendor_crmath.py . --check     # src/crmath*.cyr against kimiya's and pramana's 2.0.1 tags
python3 -I -B scripts/gen_f64.py . --check           # src/f64/ is the transform of the f32 tier
python3 -I -B scripts/gen_f64.py . --self-test       # the transform on its sample module
python3 -I -B scripts/oracle/cr_verify.py --quick --targets elf,aarch64,pe   # the vendored primitives against MPFR
python3 -I -B scripts/probes/p3_midpoints.py --check # f32_midpoints.tsv against MPFR (--scan rewrites it: minutes)
python3 -I -B scripts/oracle/logging_xcheck.py .     # the logging rows against Rust's filter, through rasayan's rows
python3 -I -B scripts/oracle/json_xcheck.py .        # the JSON models against serde_json's recorded text and verdicts
python3 -I -B scripts/oracle/debug_xcheck.py .       # the Debug models against rustc's recorded text
```

| File | What it is |
|---|---|
| `golden.py` | Format 1: the token codec and the file writer. mastishk's (rasayan 2.0.1's), with the binary32 `g:` token and Rust's f32 Debug text for its notes |
| `mpfr_ref.py` | The MPFR binding: correctly rounded `exp`, `log`, `log1p`, `sin`, `cos` and `pow` in binary64 and binary32; the self-checks; `--check` |
| `ucd/` | Committed Unicode extracts (its README): Grapheme_Extend 17.0.0, for the text model and `src/ucd.cyr` |
| `rustsrc.py` | The spec's readers, from mastishk's: `const` items evaluated per tier (D9: rustc's literal rounding, through `mpfr_set_str`), the module paths (including `integration/`), and every float literal for D9's double-rounding check |
| `gen.py` | The generator: each module's input vectors, accurate outputs in both tiers, and generated files |
| `digests.txt` | One sha256 per golden file (D2): `--check` requires the corpus to match it, on any host |
| `cr_verify.py` | mastishk's verifier: the vendored binary64 primitives (and their accurate paths) against MPFR, on up to three targets, with a tamper self-test |
| `f32_midpoints.tsv` | Every binary32 argument at which `crf32`'s narrowing needs its tie-break (P3's exhaustive scan; committed, written by `scripts/probes/p3_midpoints.py --scan`): the `midpoints` module's input |
| `logging_xcheck.py` | The `logging` rows against the level Rust's `EnvFilter` gave the same forms, from rasayan's recorded rows (port-parity §5) |
| `debug_xcheck.py` | rustsrc.py's Debug models (`debug_float`, `debug_render`) against rustc's text, recorded by pravash (9,436 floats, 49 structs in both forms) and selah (12,030 Display values): 0 differences (port-parity §7) |
| `json_xcheck.py` | gen.py's JSON models (serde_json's text, its float, integer and String readers, serde's struct and unit-variant rules) against what serde_json 1.0.154 wrote and decided for selah, rasayan and pravash: 31,972 rows, 0 differences, 5 of bayan's gaps mapped (port-parity §6) |

## Format 1

One row per call: `fn <TAB> class <TAB> inputs <TAB> outputs <TAB> note`.
- **Inputs and outputs** are space-separated typed tokens, or `-` when empty:
  - `g:<8 hex>` is an f32's bits (the f32 tier);
  - `f:<16 hex>` is an f64's bits (the f64 tier);
  - `i:<decimal>` is an integer;
  - `s:<pct>` is percent-encoded text;
  - `e:<Enum>.<Variant>` is an enum value;
  - `n:` is None;
  - `E:<Variant>` is an error;
  - `v:<len>` is a sequence.
- **The note** is for people; the harness ignores it.
- **Classes** follow port plan §6.1, in the ulps of the output's own precision:
  - A: exact;
  - B: arithmetic, ≤ 2 ulp, expected 0;
  - C: transcendental, 0 ulp;
  - D: iterative;
  - T: trajectory;
  - F: functional, measured, never gated.

## What's generated (M0 parts 2c and 3, M1)

| Output | Rows / lines | What it is |
|---|---|---|
| `tests/golden/constants.tsv` | 17 | Every scalar const of the spec's library code, class A: the 8 relatedness values once per tier (`const`: binary32, `const64`: binary64) and `SwarmField::MAX_CELLS` once (an integer). `gen.py` proves the coverage of all 9 `const` / `static` items |
| `tests/golden/math.tsv` | 13,430 | Each Rust float method the library calls (port plan §8.1), in both tiers (`f32::…`, `f64::…`): `abs`, `neg`, `is_finite`, `is_nan`, `min`, `max`, `clamp` (every literal bound pair of the spec's `.clamp` calls), `clamp01`, `ceil`, `as_usize`, `from_int`, `rem` (A); `sqrt` (B); `exp`, `ln_1p`, `sin`, `cos`, `powf` (C, MPFR). Special values, jantu's ranges and seeded draws (xorshift64*) |
| `tests/golden/midpoints.tsv` | 32 | P3's list (`f32_midpoints.tsv`), class C: `exp`, `ln_1p`, `sin`, `cos` and `powf` at every binary32 argument whose correctly rounded binary64 result is a binary32 midpoint, each re-checked against MPFR as it is written |
| `tests/golden/error.tsv` | 1,101 | `error.rs` (M1 parts 1 and 3), class A: each JantuError variant's message, read from its `#[error]` text; thiserror's Display and the derived Debug (`{:?}`, `{:#?}`) of every variant over texts that take every branch of a String's text (escapes, grapheme-extended and unprintable chars, ill-formed UTF-8 read as `from_utf8_lossy`); a str's Debug on its own; and the serde codec both ways (externally tagged), with refused shapes |
| `tests/golden/logging.tsv` | 140 | `logging.rs` (M1 part 2), class A: the level `try_init` gives the host's events for the variable unset and 139 `JANTU_LOG` forms |
| `tests/golden/json.tsv` | 42,177 | `src/json.cyr`'s helpers (M1 part 3), class A: serde_json's text of 10,212 binary32 and 15,046 binary64 values; the value each float reader gives for 9,071 and 7,453 documents (the nearest at the tier's precision, binary32 midpoints included, or refused); u32, u64, bool and String both ways (port-parity §6) |
| `tests/golden/debug.tsv` | 25,342 | Debug's primitives (M1 part 4), class A: `{:?}` of 10,212 binary32 and 15,046 binary64 values, and the derived layout, `{:?}` and `{:#?}`, of 1.2.0's Instinct, the `DriveLevel` newtype, arrays, Vecs nested three deep and a struct of soorat's field kinds (port-parity §7) |
| `tests/golden/stress.tsv` | 5,791 | stress.rs (M2 part 1), the f32 tier: `new` and `default` (A); `apply_stressor` (B) and `recover` (C, against MPFR's `expf`) one step at a time over the edges; the predicates (A), `behavioral_impact`, `stress_drive_modifier` and `immune_function` (B); 64 sessions in 604 frames of 20 steps (T); the serde codecs and Debug of StressState and StressorType (A); the allostatic load scenario, 59 frames (T) |
| `tests/golden/instinct.tsv` | 1,319 | instinct.rs (M2 part 2), the f32 tier: DriveLevel's constructor, predicates, updates and comparisons; PriorityWeights' default and `for_type` (its map read from the spec's `match`); Instinct's `new` and priority updates (B); `dominant_instinct` with a NaN at each position (ADR 002 row 10); the four types' serde codecs and Debug (A) |
| `tests/golden/survival.tsv` | 4,781 | survival.rs (M2 part 3), the f32 tier, class A: `select_threat_response` over a grid of quarters (74 ties at the top score), an edge grid with NaN and ±inf, and draws; the two enums' codecs and Debug |
| `tests/golden/habituation.tsv` | 9,585 | habituation.rs (M2 part 4), the f32 tier: `new`, `default` and the default parameters (A); `expose` (B) and `decay` (C, against MPFR's `expf`) one step at a time over each field's edges and 11 parameter sets (a negative and a NaN `habituation_max`, ADR 002 row 18); the response and its two thresholds (B, A); `dishabituation_boost` and `generalized_habituation` (B); 68 sessions in 577 frames of 20 steps (T); both structs' serde codecs and Debug (A); the dual-process scenario, 17 frames (T) |
| `tests/golden/memory.tsv` | 8,881 | memory.rs (M2 part 5), the f32 tier: MemoryTrace's `new` (A); `reinforce` (B) and `forget` (C, against MPFR's `expf`) one step at a time over each field's edges, the count at 27,958 among them; the three predicates (A); `neophobia_modifier` and `spatial_reliability` (B); `social_recognition` (C); 65 sessions in 572 frames of 20 steps (T); MemoryType's and MemoryTrace's serde codecs and Debug, the reader clamping as `new` does (A, ADR 002 row 11) |
| `tests/golden/social.tsv` | 6,207 | social.rs (M3 part 1), the f32 tier: HierarchyPosition's `new` and predicates at the 0.3, 0.7 and [0, 1] edges (A); `contest` over a position and aggression grid, draws and near ties (B); `eq` and `cmp` (A); `group_cohesion` over empty, single, tied and long slices, NaN, ±inf, ±0 and negative distances, sums whose order shows, maxima at their edges (B); SocialRole's and HierarchyPosition's serde codecs and Debug, the reader clamping (A) |
| `tests/golden/contagion.tsv` | 5,064 | contagion.rs (M3 part 2), the f32 tier: Susceptibility's `new` (A) and `effective` (B) over each field's edges; `emotional_influence` (B) over intensities, ranks, distances and ranges at their edges and beside the range; `aggregate_pressure` (B: presence, state, total) over empty, single, tied, NaN, ±inf, cancelling and absorbing slices and the bench's 20; `contagion_transfer` (B); EmotionalState's and Susceptibility's serde codecs and Debug, the reader clamping (A, ADR 002 row 11); the M3 exit's emotional contagion scenario, 260 one-tick frames (T) |
| `tests/golden/kin.tsv` | 3,845 | kin.rs (M3 part 3), the f32 tier: `hamiltons_rule` (B) over relatedness, benefit and cost at their edges and the eight coefficients, and near ties where the product rounds onto, below or above the cost; `inclusive_fitness` (B); `should_alarm_call` (B) over group sizes 0 to u32's maximum and past it, the clamped inputs' edges and near ties; Relatedness's codec and Debug, a unit struct's `null` (A); the M3 exit's Hamilton's rule scenario: Haldane's thresholds and the alarm calls' smallest groups (B) |
| `tests/golden/pack.tsv` | 2,600 | pack.rs (M3 part 4), the f32 tier: `hunt_success_probability` (C, against MPFR's `expf`) over pack sizes 0 to u32's maximum and past it and difficulties at their edges; `food_share` (B) over ranks at their edges and the same sizes, and every pack of 1 to 500 at three ranks; HuntPhase's serde codec and Debug (A) |
| `tests/golden/swarm.tsv` | 2,957 | swarm.rs (M3 part 5), the f32 tier: Pheromone's `evaporate` (B) over strengths and rates at their edges, and 18 sessions of repeated evaporation in frames of 20 steps (T); `is_detectable` (A) at 0.01 and its neighbours; `path_selection_probability` (B) over empty, single, tied, cancelling, absorbing, NaN and ±inf slices; `quorum_reached` (B) over counts to u32's maximum and past it and thresholds at their edges, with near ties at the rounded share; the serde codecs and Debug of SwarmBehavior, PheromoneType and Pheromone (A); the M3 exit's double bridge (T, 120 frames of ten ticks) and quorum decision ticks (B) |
| `tests/golden/territory.tsv` | 1,582 | territory.rs (M3 part 6), the f32 tier: TerritoryMark's `decay` (B) over strengths and rates at their edges, and 16 sessions of repeated decay in frames of 20 steps (T); `is_active` (A) at 0.05 and its neighbours; `territorial_response` (B) over the three inputs' edges and draws; TerritoryMark's codec and Debug, its owner over u64's whole range (A) |
| `tests/golden/signals.tsv` | 4,270 | signals.rs (M3 part 7), the f32 tier: Signal's `new` (A) over every modality and function; `signal_range`, `signal_cost` and `receiver_response` (B) over their inputs' edges; `detection_probability` (C, against MPFR's `expf`) over distances and ranges at their edges, intensity and noise pairs, the sigmoid's middle and draws; the serde codecs and Debug of SignalModality, SignalFunction and Signal, the reader clamping (A, ADR 002 row 11) |
| `tests/golden/foraging.tsv` | 3,734 | foraging.rs (M4 part 1), the f32 tier: PreyItem's `profitability` (B) over energies and handling times at their edges; `should_pursue` (B) with near ties at the profitability; `should_leave_patch` (A); `giving_up_density` (B); `vigilance_fraction` (B, the correctly rounded square root) over group sizes 0 to u32's maximum and past it; PreyItem's codec and Debug (A). The M4 exit's optimal diet and marginal value theorem scenarios, appended (B) |
| `tests/golden/landscape.tsv` | 2,241 | landscape.rs (M4 part 2), the f32 tier: `perceived_risk` (C, against MPFR's `log1pf`) over densities, covers and refuge distances at their edges; `fear_foraging_efficiency` and `net_habitat_value` (B); `group_dilution` (B, the correctly rounded square root) over group sizes 0 to u32's maximum and past it; HabitatType's codec and Debug (A). The M4 exit's landscape-of-fear scenario, appended (C) |
| `tests/golden/gametheory.tsv` | 3,573 | gametheory.rs (M4 part 3), the f32 tier: `hawk_dove_ess` (B) over values and costs at their edges, the value at, below and above the cost; `hawk_dove_payoff` (B) for the four strategy pairs; `bourgeois_payoff` (A, D11's two parameters); `war_of_attrition_duration` and `producer_payoff` (B), the latter over group sizes 0 to u32's maximum and past it; ContestStrategy's codec and Debug (A). The M4 exit's scenarios, appended: the hawk–dove replicator (T), the bourgeois ESS, the war of attrition's asymmetry and the producer–scrounger equilibrium (B) |
| `tests/golden/coevolution.tsv` | 4,003 | coevolution.rs (M4 part 4), the f32 tier: TraitMatchup's `new` (A) and its two advantages (B, on raw states) over traits at their edges; `trait_pressure`, `red_queen_balance`, `encounter_rate` and `functional_response_type2` (B) over their inputs' edges and draws, Holling's curve up to saturation; EcologicalRole's, ArmsRaceTrait's and TraitMatchup's codecs and Debug (A), the reader clamping (ADR 002 row 11). The M4 exit's Holling scenario, appended (B) |
| `tests/golden/mating.tsv` | 2,487 | mating.rs (M4 part 5), the f32 tier: FitnessTraits' `attractiveness` (B) with each field at its edges; `mate_acceptance` (C, `ln_1p`) over candidates, thresholds and competitions 0 to u32's maximum and past it, the threshold one step below, at and above the attractiveness; `display_cost` (B); `selection_pressure` (C, `ln_1p`) through both of the log1p's paths; MatingSystem's, CourtshipPhase's and FitnessTraits' codecs and Debug (A). The M4 exit's handicap scenario, appended (B) |
| `tests/golden/genetics.tsv` | 3,532 | genetics.rs (M4 part 6), the f32 tier: HeritableTrait's `new` (A) and `phenotype` (B, on raw states) over their inputs' edges; `inherit_trait` (B); BehavioralGenome's `default_genome` and `Default` (A, the generated literals); `crossover` (B) over default, drawn and edge parents with mutation sets; `genome_fitness` (B) over genomes, weights and environments, the sums' −0.0 seed among them; HeritableTrait's and BehavioralGenome's codecs and Debug (A), the readers clamping (ADR 002 row 11) |
| `tests/golden/lifecycle.tsv` | 3,002 | lifecycle.rs (M4 part 7), the f32 tier: `allometric_scale` (C, `powf`) over masses, constants and exponents at their edges and draws; `basal_metabolic_rate`, `estimated_lifespan_years` and `heart_rate_bpm` (C) over masses at their edges, a sweep of masses from 2⁻²⁰ to 2³⁰ at the tests' constants, and draws; LifeStage's codec and Debug (A). The M4 exit's Kleiber scenario, appended (C) |
| `tests/golden/circadian.tsv` | 5,586 | circadian.rs (M5 part 1), the f32 tier: CircadianClock's `new` (A); `activity_level` and `drive_modifier` (C, `cos`) over the patterns, raw clocks at their edges and hours through the day and past it; `zeitgeber_correction` (B) over in-range and cumulative phases, leads at and around ±half a period, and the period's and rate's edges; ActivityPattern's and CircadianClock's codecs and Debug (A); the M5 exit's scenarios (appended): the daily waveform a sample a minute (C), entrainment to a light cycle ten days a row (T), single days and the range of entrainment (B) |
| `tests/golden/migration.tsv` | 2,979 | migration.rs (M5 part 2), the f32 tier: `migratory_urge` (C, `sin`) for every strategy over the year, days past it and outside `u16`'s range (saturated), and the food and temperature at their edges; `migration_energy_cost` (C, `powf`) over masses, flight and headwinds at their edges; `season_from_day` (A) over every day and past the year; the four enums' codecs and Debug (A); the M5 exit's scenario (appended): the two-peak year, each strategy's peaks, troughs and seasonal means (C) |
| `tests/golden/bridge.tsv` | 3,488 | bridge.rs (M5 part 3), the f32 tier: the eight conversions over their inputs' edges (each cut-off and the binary32 values beside it), sweeps through their working ranges and draws; `target_to_direction`'s components over edge pairs; the arrival radius's group size saturated into u32's range; `temperature_to_activity_scale` (C, `exp`) from −12 to 52 °C by eighths; the footstep pair as two outputs (B) |
| `tests/golden/soorat.tsv` | 969 | integration::soorat (M6 parts 1 to 3), the f32 tier: `SwarmField::from_agents` (B) over cell sizes and bounds at their edges, the `MAX_CELLS` cap and one past it on either axis and on the product, agents inside, on and past every edge and non-finite, unequal list lengths, crowded cells, the Rust tests' and doc example's inputs, and draws; each row's outputs the dimensions, cell size, `max_density`, the occupied cells and a flag that every other cell is +0; then (appended) the derived `PartialEq` of the eight other types (A) over every ordered pair of a few values: NaN and ±0 fields, texts in and out of UTF-8, other lengths and orders, ids past u32 (saturated) and a u64 owner's word; then (appended) every type's serde_json text, Debug in both forms and serde read (A): the values above and texts over every escaping branch, non-finite floats, SwarmFields built raw, each finite value's own text and hand-written documents |
| `tests/golden/bhava.tsv` | 2,454 | bhava 2.0.0's call shapes, the f32 tier, hand-transcribed from its `src/compat.rs`. Over the M2 types (the M2 exit): `load_from_stress`, `mood_shift_from_instinct`, `instinct_layer_score`, `energy_drain_from_drives`, `reactivity_from_habituation` (B) and `actr_seed_from_memory` (A) over their inputs' edges; bhava's sessions frame by frame (T). Over social's (M3 part 1, appended): `dominance_from_rank` (B). Over contagion's and social's output (M3 part 2, appended): `mood_from_contagion` and `trust_from_cohesion` (B), and the `bhava::flow::` rows feeding them `aggregate_pressure`'s and `group_cohesion`'s answers (B). Over territory's (M3 part 6, appended): `mood_from_territorial` (B), alone and fed `territorial_response`'s answer. Over signals' (M3 part 7, appended): `mood_from_signal` (B). Over landscape's (M4 part 2, appended): `stress_from_landscape` (B), alone and fed `perceived_risk`'s answer. Over genetics' (M4 part 6, appended): `trait_seeds_from_genome` (B), alone and fed `crossover`'s offspring. Over circadian's (M5 part 1, appended): `alertness_from_activity` (B), alone and fed a clock's `activity_level` (C) |
| `tests/golden/modules.txt` | 13 | The module list the harness reads |
| `src/<module>_data.cyr` | — | Each reached module's `Default`, `new` and other constructor literals (`MODULE_DATA`; genetics' `default_genome`, its nested `HeritableTrait::new(g, h)` as `<FIELD>_GENOTYPE` and `<FIELD>_HERITABILITY`), both tiers: `JNT_<TYPE>_<CTOR>_<FIELD>` and its `JNT64_` twin |
| `src/ucd.cyr` | 49 ranges | Unicode 17.0.0's Grapheme_Extend ranges outside Mn and Me, from `ucd/GraphemeExtend-17.0.0.txt` (`UPSTREAM(L8)`), which Rust's str Debug needs |
| `src/constants.cyr` | 9 items | Every scalar const: a float one as a typed f32 global `JNT_<MODULE>_<SCOPE>_<NAME>` and an f64 global `JNT64_…`, an integer one as a shared `const JNT_…`, under its Rust doc comment |
| `tests/parity_const.cyr` | — | The harness's `const` / `const64` dispatcher, one comparison per constant |

**D9's literal check:** before writing, `gen.py` checks every float literal of the spec's library code (509, of 37
distinct values): none rounds differently through binary64 (Cyrius's `f32_from(<literal>)`) than rustc's direct
binary32 rounding, so none needs a bit pattern.

Rust 1.100's semantics for `min`, `max`, `clamp`, `ceil` and the casts are rasayan's recorded ones (its probe 0 and
port-parity §0), which jantu's probe 0 reproduces on this toolchain byte for byte (`docs/development/port-parity.md`
§0), at both precisions.

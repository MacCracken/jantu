# Jantu

**Jantu** (Sanskrit: जन्तु — creature, living being) — ethology and creature behavior engine for the AGNOS ecosystem.

> **Cyrius 2.2.0.** The Cyrius library in `src/` is the port of the Rust crate **1.2.0**, frozen in
> [`rust-old/`](rust-old/) as its functional spec and kept on [crates.io](https://crates.io/crates/jantu) for Rust
> consumers. Every Rust module, test, benchmark and example has a Cyrius counterpart, in two precisions: the f32 tier
> (1.2.0's types) and, from 2.1.0, the f64 tier generated from it. The
> [migration guide](docs/guides/migration-2.0.md) maps the API; the [state](docs/development/state.md) and the
> [port plan](docs/development/jantu-port-plan.md) record how it was verified.

Instincts and survival drives, stress and memory, social hierarchy, emotional contagion, swarm intelligence, pack
hunting, foraging and game theory, mating and genetics, circadian rhythms and migration, with creature lifecycle
scaling. The biological foundation layer that [bhava](https://github.com/MacCracken/bhava)'s human personality builds
upon.

## Modules

| Module | Description |
|--------|-------------|
| `instinct` | Drive levels, instinct types (Tinbergen), priority-based dominant instinct selection |
| `survival` | Survival states, threat response classification (fight/flight/freeze/fawn) |
| `territory` | Territory marking with decay, territorial aggression response |
| `social` | Social roles, dominance hierarchy, contests, group cohesion |
| `swarm` | Swarm behaviors, pheromone trails, path selection, quorum sensing |
| `pack` | Pack hunting phases, success probability (sigmoid), rank-based food sharing |
| `lifecycle` | Life stages, Kleiber's law metabolic scaling (BMR, lifespan, heart rate) |
| `habituation` | Dual-process learning: habituation, sensitization, dishabituation, stimulus generalization |
| `circadian` | Circadian rhythms: diurnal/nocturnal/crepuscular activity patterns, zeitgeber entrainment |
| `contagion` | Emotional contagion: fear/aggression spreading through groups, susceptibility profiles |
| `migration` | Seasonal migration: obligate/facultative/nomadic strategies, energy costs, navigation |
| `mating` | Mate selection: fitness evaluation, courtship displays, sexual selection pressure |
| `coevolution` | Predator-prey arms race: trait pressure, Red Queen dynamics, Holling Type II functional response |
| `stress` | Stress accumulation: acute/chronic model, allostatic load, immune suppression |
| `memory` | Spatial and social memory: reinforcement-protected forgetting, neophobia, recognition |
| `signals` | Communication signals: modality-specific range, detection probability, honest signaling costs |
| `genetics` | Heritable behavior: polygenic traits, phenotype expression, crossover, genome fitness |
| `foraging` | Optimal foraging: diet choice, marginal value theorem, giving-up density, vigilance |
| `gametheory` | Evolutionary game theory: hawk-dove ESS, bourgeois, war of attrition, producer-scrounger |
| `kin` | Kin selection: Hamilton's rule, relatedness coefficients, inclusive fitness, alarm calling |
| `landscape` | Landscape of fear: perceived risk, fear-foraging tradeoff, group dilution, habitat value |
| `bridge` | Primitive-value bridges to raasta, vanaspati, badal, and garjan |
| `soorat` | Visualization data for soorat: agents, territories, migration paths, social graph, swarm field |

Each module is `src/<module>.cyr`. Every type has JSON (serde_json's text, byte for byte) and Rust's Debug text.
Nothing allocates except soorat's structures, which you build into your own storage and drop; an allocation that
fails is an error, never an abort. Logging is `jnt_log_init()`, reading `JANTU_LOG`.

## Bundle

| Profile | Bundle | Holds | Rust 1.2.0 features |
|---------|--------|-------|--------------------|
| `[lib]` | `dist/jantu.cyr` | every module above, f32 throughout, with JSON, Debug and logging | default, `std`, `logging`, `soorat-compat` |
| `[lib.f64]` | `dist/jantu-f64.cyr` | the f64 tier alone: every module's `jnt64_*` twin, with the shared files once (2.1.0) | — |
| `[lib.dual]` | `dist/jantu-dual.cyr` | both tiers in one program, the shared files once (2.1.0) | — |

The compiler drops what a program never calls, so a consumer that never builds a soorat structure carries none of
that code (`scripts/dce_check.py`). The f64 tier (`jnt64_*`, `Jnt64*`, `JNT64_*`) has the same formulas in the same
order, every operation correctly rounded at binary64, generated from the f32 source by `scripts/gen_f64.py`. Enum
members, error codes and integer constants (`JNT_*`) are shared by both tiers. `dist/jantu-f64.cyr` stands alone: a
program that wants only the f64 tier takes it instead of `dist/jantu.cyr`, and one that wants both takes
`dist/jantu-dual.cyr` (never two bundles, which would define the shared files twice).
[docs/guides/precision.md](docs/guides/precision.md) says which tier to choose.

Names carry jantu's prefix: `kin::hamiltons_rule` is `jnt_hamiltons_rule`, `StressState` is `JntStressState`,
`InstinctType::Hunger` is `JNT_INSTINCT_TYPE_HUNGER` (port plan D4).
[ADR 002](docs/adr/002-port-api-divergences.md) lists every deliberate difference from the Rust API.

## Quick start

Declare jantu in your `cyrius.cyml` (`cyrius deps` fetches the stdlib modules it needs). jantu 2.2.0 needs cyrius
6.7.23 or newer:

```toml
[deps.jantu]
git = "https://github.com/MacCracken/jantu"
tag = "2.2.0"
modules = ["dist/jantu.cyr"]
```

```cyrius
include "dist/jantu.cyr"

fn main(): i64 {
    # A creature's instincts: fear's 2.0 multiplier outranks hunger's 1.5 at a lower drive (0.8 against 0.75).
    var instincts: JntInstinct[2];
    var hunger: *JntInstinct = &instincts;
    var fear: *JntInstinct = hunger + 1;
    var drive: JntDriveLevel;
    jnt_instinct_new(hunger, JNT_INSTINCT_TYPE_HUNGER);
    jnt_drive_level_new(&drive, f32_from(0.5));
    hunger.drive = drive;
    jnt_instinct_update_priority(hunger);
    jnt_instinct_new(fear, JNT_INSTINCT_TYPE_FEAR);
    jnt_drive_level_new(&drive, f32_from(0.4));
    fear.drive = drive;
    jnt_instinct_update_priority(fear);
    var k = jnt_dominant_instinct(hunger, 2);            # 1: fear

    # Threat response from a creature's traits: aggression, speed, relative size (> 1 is bigger), social rank.
    var response = jnt_select_threat_response(f32_from(0.8), f32_from(0.6), f32_from(1.3), f32_from(0.9));

    # A function that returns an f32 returns its bits in an i64: bind the result to a typed f32.
    var pack: f32 = jnt_hunt_success_probability(6, f32_from(1.0));
    return 0;
}

var rc = main();
sys_exit_group(rc);
```

[`docs/examples/`](docs/examples/) holds the Rust crate's four examples in Cyrius, each with the output it prints,
and [getting started](docs/guides/getting-started.md) walks through the API's shapes. Rust 1.2.0: `jantu = "1"` in
`Cargo.toml`; its README is at tag `1.2.0`.

## Accuracy

Every result is the source's formula in binary32, in 1.2.0's operation order, with `exp`, `ln_1p`, `sin`, `cos` and
`powf` correctly rounded, so it is the same on every target. The golden corpus (`tests/golden/`, 177,611 rows) holds
each function's accurate value, written by Python models on MPFR (`scripts/oracle/`); no Rust runs anywhere (ADR
001). Every row passes at 0 ulp on x86_64 ELF, x86_64 PE and aarch64. 1.2.0 called the platform's libm, so the two
differ in the last bit wherever that libm misrounds: against a model of 1.2.0 on glibc 2.44, 33 of the 177,611 rows,
by 1 or 2 ulp, with no discrete result changed (ADRs 003, 005).

## Platforms

x86_64 ELF, x86_64 PE and aarch64, each tested. A bare-metal program can use every function that neither allocates,
logs nor reads or writes JSON; it includes the stdlib's `lib/ganita.cyr` by name, which brings `lib/math.cyr`. Cyrius
has no WASM target: a WASM consumer stays on Rust 1.2.x (ADR 002 row 15).

## Consumers

| Project | Usage |
|---------|-------|
| [kiran](https://github.com/MacCracken/kiran) | Game engine — creature AI behaviors, NPC instincts |
| [joshua](https://github.com/MacCracken/joshua) | Simulation — population dynamics, predator-prey modeling |
| [bhava](https://github.com/MacCracken/bhava) | Human personality — builds on jantu's animal instinct layer. Its Cyrius port (3.x) calls this library under its `instinct` feature |
| AGNOS science stack | Ethology research, behavioral modeling |

bhava's Cyrius port is the first consumer of the Cyrius library; the others, and bhava's Rust 2.x, use the Rust crate
1.x. [`state.md`](docs/development/state.md) tracks who has moved and what each pins.

## Design principles

- **Accuracy is the reference**: correctly rounded results, the same bits on every target, two implementations (the
  Python models and the port) agreeing on every golden row.
- **No allocation outside soorat**, and no aborts in library code: a failure is a value-form `Result` with a
  `JNT_ERR_*` code.
- **Results through out-pointers** and text into buffers you own (`jnt_sb_on`).
- **Enums are append-only**, with explicit values that are never renumbered.
- **Every public type has JSON codecs and Debug**, byte-identical to 1.2.0's serde_json and derived Debug.
- **Every public function documented** (`cyrius doc --check`), and `#must_use` on every pure one.

## Development

```sh
cyrius deps                                   # resolve dependencies (vendors lib/)
cyrius build src/main.cyr build/jantu         # compile
cyrius test                                   # tests/*.tcyr, the golden parity corpus among them
cyrius bench                                  # benchmarks (docs/benchmarks-rust-v-cyrius.md)
cyrius distlib --all                          # dist/jantu.cyr, dist/jantu-f64.cyr, dist/jantu-dual.cyr
bash scripts/gates.sh                         # every gate, on x86_64 ELF, PE and aarch64
```

The golden corpus is written by `python3 -I -B scripts/oracle/gen.py --write .` before `cyrius test` (it is not
committed; its digests are). See [CONTRIBUTING.md](CONTRIBUTING.md) for the cleanliness check and
[CLAUDE.md](CLAUDE.md) for the work loop.

## License

GPL-3.0-only. See [LICENSE](LICENSE).

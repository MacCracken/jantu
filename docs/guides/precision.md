# Choosing a precision: the f32 tier or the f64 tier

jantu ships every module twice since 2.1.0, from one source (ADR 005; port plan D1):

| | f32 tier (`dist/jantu.cyr`) | f64 tier (`dist/jantu-f64.cyr`) |
|---|---|---|
| Names | `jnt_*`, `Jnt*`, float constants `JNT_*` | `jnt64_*`, `Jnt64*`, float constants `JNT64_*` |
| Floats | f32, 1.2.0's types; a function returns its f32 as bits in an `i64`, bound with `var r: f32 = …` | f64; a function returns a typed `f64` |
| Results | every operation and transcendental correctly rounded to binary32 | the same formulas in the same order, correctly rounded to binary64 |
| JSON | f32 text, byte-compatible with 1.x both ways | f64 text; 1.x documents still read |
| Memory | as 1.2.0 (a full `SwarmField` grid about 50 MB) | doubled (about 100 MB) |
| 1.2.0's stalls (below) | kept, as 1.2.0 has them | gone |

Enum members, error codes and integer constants (`JNT_*`) are the same in both tiers. Both tiers give the same bits on
every target (x86_64 ELF, PE, aarch64). Each is replayed against its own golden rows, the formula evaluated with every
operation correctly rounded at its precision (`tests/golden/`, and `tests/golden/f64/` for the f64 tier's 92,768
rows, every one at 0 ulp).

## Which to take

- **The f32 tier** when you exchange data with jantu 1.x or with a consumer of 1.2.0's types (bhava's `instinct`
  bridge, kiran, joshua), when you need 1.x's JSON byte for byte, or when memory matters (soorat's grids). It matches
  1.2.0's behaviour, its stalls included.
- **The f64 tier** for long simulations, small rates or small steps, and anything near the stalls below; and to sit
  beside the f64 science stack (mastishk, rasayan, pramana).
- **Both** (`dist/jantu-dual.cyr`) when one program needs both, for example to compare them. Never include
  `dist/jantu.cyr` and `dist/jantu-f64.cyr` together: each holds the shared files, which would then be defined twice.

## The f32 tier's stalls

Binary32 has 24 bits. Below a threshold, one step of a stateful update rounds back to the state it started from, so
the update stops, and well before that it runs at the wrong rate. 1.2.0 has these, and the f32 tier keeps them; the f64
tier's thresholds are about 2²⁹ lower, past any realistic parameter. Probe P6 measured each on a model (ADR 005's
appendix holds the full tables and the rate errors); `tests/precision.tcyr` runs the port one step past each one, in
both tiers, and checks that the f32 tier stalls and the f64 tier moves.

| Update | Stops in the f32 tier (dt = 1/60 where it applies) |
|---|---|
| memory `forget` | reinforcement count ≥ 27,958 (and 28% slow already at 10,000) |
| stress `recover`, chronic decay | safety · resilience ≤ 3.6e-4 |
| stress `recover`, resilience gain | safety · (1 − acute) ≤ 1.8e-4 (7% fast already at 0.001) |
| stress `apply_stressor`, chronic gain | intensity ≤ 6e-7 |
| `DriveLevel::increase` / `decrease`, `TerritoryMark::decay` | an amount ≤ 3e-8 near 0.5–0.75 |
| `Pheromone::evaporate(r)` | r ≤ 3e-8 (1 − r rounds to 1) |
| habituation `expose`, sensitization | intensity ≤ 1.3e-5 at sensitization 100 (it has no ceiling) |
| any `x *= exp(−k·dt)` decay | k ≤ 1.8e-6 |

None changes a discrete outcome (a threat response, a dominant instinct) at 1.2.0's defaults: each needs a rate, an
amount or a step far below them, or a count in the tens of thousands.

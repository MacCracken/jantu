# Migrating from jantu 1.2.0 (Rust) to 2.0.0 (Cyrius)

jantu 2.0.0 is the Cyrius port of the Rust crate 1.2.0. It has the same models, defaults, clamps and types (f32
throughout), and it reads and writes the same JSON. Every public Rust item has a Cyrius name, and every Rust test is
ported: [`rust-test-ledger.md`](../development/rust-test-ledger.md) counts 363 of 363. Results are correctly rounded
(below), so 2.0.0 can differ from 1.2.0 in the last bit where 1.2.0's libm misrounded.

This guide maps the Rust API onto the Cyrius one. [ADR 002](../adr/002-port-api-divergences.md) lists every
deliberate difference, row by row; the row numbers below are its rows. The Rust crate stays on crates.io at 1.2.x for
Rust consumers and gets no further releases.

## Getting the library

Declare jantu in your `cyrius.cyml`; `cyrius deps` reads the stdlib modules the bundle needs from `dist/jantu.deps`:

```toml
[deps.jantu]
git = "https://github.com/MacCracken/jantu"
tag = "2.2.0"
modules = ["dist/jantu.cyr"]
```

Then include the bundle:

```cyrius
include "dist/jantu.cyr"

fn main(): i64 {
    alloc_init();
    var r: f32 = f32_from(0.5);
    var b: f32 = f32_from(3.0);
    var c: f32 = f32_from(1.0);
    var helps = jnt_hamiltons_rule(r, b, c);           # 1: rB = 1.5 > C
    var cost: f32 = jnt_display_cost(f32_from(0.9), f32_from(0.3));
    return 0;
}

var rc = main();
sys_exit_group(rc);
```

1.2.0's four examples are [`docs/examples/`](../examples/), each with the output it prints.

| Rust 1.2.0 feature | 2.0.0 |
|---|---|
| default (`no_std` + `alloc`) | `[lib]`, `dist/jantu.cyr`. Cyrius has no `std` / `no_std` split |
| `std` | nothing to enable |
| `logging` | in `[lib]`: `jnt_log_init()` (below) |
| `soorat-compat` | in `[lib]`. The compiler drops every soorat function a program never calls (`scripts/dce_check.py` proves it) |
| `personality` (a no-op since 1.2.0) | gone |

## Names (port plan D4)

Cyrius has one global namespace, so every public name carries jantu's prefix:

| Rust | Cyrius |
|---|---|
| a function, `kin::hamiltons_rule(r, b, c)` | `jnt_hamiltons_rule(r, b, c)` |
| a type, `StressState` | `JntStressState`, the same fields in the same order |
| a method, `state.apply_stressor(0.6)` | `jnt_stress_state_apply_stressor(&state, f32_from(0.6))` |
| `T::new(…)`, `T::default()` | `jnt_<type>_new(&out, …)`, `jnt_<type>_default(&out)` |
| an enum variant, `InstinctType::Hunger` | `JNT_INSTINCT_TYPE_HUNGER` |
| a constant, `kin::relatedness::FULL_SIBLING` | `JNT_KIN_RELATEDNESS_FULL_SIBLING` |

Private helpers are `_jnt_*`. The f64 tier (from 2.1.0) uses `jnt64_`, `Jnt64` and `JNT64_` for its floats, and shares
the enum members, error codes and integer constants. `scripts/surface_parity.py` maps every Rust item to its Cyrius
name.

## f32 results (row 1)

Cyrius refused `: f32` as a return type when this API was made (it takes one since 6.7.23), so a function that returns
an f32 in Rust returns its bits in an `i64`. That stays until the next major version.
**Bind every such result to a typed `f32`:**

```cyrius
var chronic: f32 = f32_from(0.3);
var fear: f32 = jnt_stress_drive_modifier(chronic, 1);    # 1.15
```

An untyped or `f64` variable keeps the bits and reads them as the wrong number, and nothing warns. A few more f32
habits:
- **Literals** are `f32_from(<decimal>)`, as above: the decimal rounded to binary64, then to binary32. That is
  rustc's `0.7_f32` for every literal jantu itself uses (gen.py checks them, D9); only a rare decimal, with more
  digits than binary32 holds, can round differently that way.
- **The right operand of an f32 operator must be an f32:** `x * f32_from(2.0)`, never `x * 2`, which reads the
  integer as the bits of an f32 and only warns. (A decimal literal, `x * 2.0`, is read in binary32 since cyrius 6.7.23;
  before, it was misread the same way.)
- **Widening** to f64 is `f32_to(x)`, or an f32 variable assigned to an f64 one (since cyrius 6.7.23; before, that
  copied the bits). A function's result is not an f32 until you bind it to one: assigned to an f64, its bits are
  copied.

Every function that takes an `f32` takes a typed f32 local or an `f32_from(…)`.

## Types, methods and constructors (rows 3, 16, 17)

A struct is a plain record with Rust's field names; a method takes it by pointer. A plain record is copied by
assignment, which is Rust's `Clone` for it. soorat's types that own memory are the exception (below): they clone with
`jnt_<type>_clone`.

```cyrius
var stress: JntStressState;
jnt_stress_state_new(&stress);
jnt_stress_state_apply_stressor(&stress, f32_from(0.6));
var calm: JntStressState = stress;                        # stress.clone()
jnt_stress_state_recover(&calm, f32_from(10.0), f32_from(0.9));
var acute: f32 = calm.acute;
```

- **Newtypes** keep their value in a field (`JntDriveLevel { value }`), and their constructors clamp as Rust's do.
- **`PartialEq`**, where Rust derives it (the two newtypes, `JantuError` and soorat's types), is
  `jnt_<type>_eq(&a, &b)`, 1 or 0. **`PartialOrd`** (`DriveLevel`, `HierarchyPosition`) is
  `jnt_<type>_cmp(&a, &b)`: −1, 0, 1, or `JNT_CMP_UNORDERED` (2) for Rust's `None`.
- **f32 constants**, the eight relatedness values, are typed globals (`JNT_KIN_RELATEDNESS_FULL_SIBLING`): Cyrius
  refused `const K: f32` until 6.7.23. Integer constants are `const` (`JNT_SOORAT_SWARM_FIELD_MAX_CELLS`).
- **A struct field cannot have its address taken**, so a struct-valued field is set by assignment:

```cyrius
var hunger: JntInstinct;
jnt_instinct_new(&hunger, JNT_INSTINCT_TYPE_HUNGER);
var drive: JntDriveLevel;
jnt_drive_level_new(&drive, f32_from(0.7));
hunger.drive = drive;                                     # hunger.drive = DriveLevel::new(0.7)
jnt_instinct_update_priority(&hunger);
```

## Slices, tuples and `Option` (rows 4, 5)

| Rust | Cyrius |
|---|---|
| `&[f32]` | a pointer and a count: `jnt_group_cohesion(&distances, 4, max)` over `var distances: f32[4]` |
| `&[f32; 5]`, `[f32; 3]` | a pointer to the values in order; a returned `[f32; 3]` fills a caller's `f32[3]` |
| `&[Instinct]` | a pointer to `JntInstinct` records and a count |
| `&[(f32, EmotionalState)]` | `JntInfluence { state; magnitude }` records and a count |
| a returned tuple, `(f32, f32)` | a record filled through an out-pointer (`JntFootstepParams`) |
| `dominant_instinct -> Option<&Instinct>` | the index of the dominant one, or −1 for an empty slice |
| `aggregate_pressure -> Option<(EmotionalState, f32)>` | 1 with a `JntPressure { state; total }` filled, 0 for `None`, −1 for a state that is no variant |

Where the out-pointer goes: first for a constructor (`_new`, `_default`), `_clone` and `jnt_crossover`, which makes a
genome; last for a function standing for a returned tuple, array or `Option` (`jnt_target_to_direction`,
`jnt_locomotion_to_footstep_params`, `jnt_aggregate_pressure`) and for the JSON readers.

An array of records is stepped with a typed pointer, since `a[i].f` is refused:

```cyrius
var instincts: JntInstinct[2];
var base: *JntInstinct = &instincts;
var fear: *JntInstinct = base + 1;                        # steps one record
jnt_instinct_new(base, JNT_INSTINCT_TYPE_HUNGER);
base.priority = f32_from(0.8);
jnt_instinct_new(fear, JNT_INSTINCT_TYPE_FEAR);
fear.priority = f32_from(0.3);
var k = jnt_dominant_instinct(base, 2);                   # 0
```

## Enums and integers (rows 7, 8, 14)

- **A unit enum** is a set of integer members, `JNT_<ENUM>_<VARIANT>`, with explicit values that are never
  renumbered (Rust's `#[non_exhaustive]`), and `JNT_<ENUM>_COUNT`. A function returning one returns an `i64`.
- **`u32`, `u64` and `usize` parameters** are `i64`. A value outside the Rust type's range saturates into it: a
  negative count is 0, and a day of the year past 65,535 is 65,535.
- **`TerritoryRegion::owner_id`** is a u64, as `TerritoryMark::owner_id` is. 1.2.0 had a u32 there.

## Behaviour that changed on purpose (rows 9, 10, 11, 18)

These are the 1.2.0 audit's deferred items (port plan D11). Each is checked by the golden corpus like any other row.
- **`bourgeois_payoff`** drops its unused cost parameter: `jnt_bourgeois_payoff(is_owner, resource_value)`.
- **`dominant_instinct`** ranks a NaN priority below every number. In 1.2.0 a NaN could win or lose by its position.
  Among numbers, the last of equal maxima still wins, as `max_by` does.
- **The JSON readers clamp** `Susceptibility`, `TraitMatchup`, `HeritableTrait`, `Signal` and `MemoryTrace` to their
  documented ranges, as their constructors do. 1.2.0 read out-of-range values as written.
- **`StimulusResponse::expose`** with `habituation_max` below 0 or NaN returns an answer where 1.2.0 panicked.

## soorat (row 6)

The visualization structures own memory, so they are built into your storage and dropped by you:

```cyrius
var lo: f32[2];
var hi: f32[2];
lo[0] = f32_from(0.0);
lo[1] = f32_from(0.0);
hi[0] = f32_from(4.0);
hi[1] = f32_from(4.0);
var field: JntSwarmField;
var t, e = jnt_swarm_field_from_agents(&field, 0, 0, 0, 0, &lo, &hi, f32_from(2.0));
if (is_err_result(t) == 0) {
    var cells = jnt_swarm_field_cells(&field);            # 4: a 2 × 2 grid
    jnt_swarm_field_drop(&field);
}
```

- **`Clone` is `jnt_<type>_clone(&out, &src)`** for the eight types that own memory (all but `TerritoryRegion`): a
  deep copy with blocks of its own. Plain assignment would share the blocks, and dropping both copies would free them
  twice (2.0.0 had no `_clone`; 2.0.1 adds it).
- Each Vec is a freelist block. A failed allocation is `Err(JNT_ERR_OUT_OF_MEMORY)` with nothing kept, never an abort.
- A container starts with `_new`, grows with `_reserve` and `_push`, and is read with `_len` and `_at`. A push is a
  move, as `Vec::push` is: the pushed record keeps no text afterwards. Its argument may be the container's own element
  (`push(&f, at(&f, 0))`), and then that element is the one left with no text (fixed in 2.0.1).
- `_new`, `_clone` and the JSON readers fill `*out` without dropping what it held: drop a value before building into
  it again.
- `jnt_<type>_drop` frees what a value owns and leaves it empty.
- A read past the end gives NaN or 0 where Rust's indexing panics.
- `JntSwarmField` has `density_len` and `velocity_len`. 1.2.0's derive never tied the two lists to `dimensions`, so a
  field read from JSON holds what its document holds.

## JSON and Debug (rows 2, 12, 16; ADR 004)

`serde_json::to_string(&x)` is `jnt_<type>_to_json(sb, &x)`, and `serde_json::from_slice::<T>(buf)` is
`jnt_<type>_from_json(buf, n, &out)`. Text goes into a buffer you own:

```cyrius
var hdr[24];
var buf[256];
var sb = jnt_sb_on(&hdr, &buf, 256);
var s: JntStressState;
jnt_stress_state_new(&s);
var n = jnt_stress_state_to_json(sb, &s);     # {"acute":0.0,"chronic":0.0,"resilience":1.0}
var back: JntStressState;
var t, e = jnt_stress_state_from_json(&buf, n, &back);
var resilience: f32 = back.resilience;        # 1.0
```

- **Writers** append as far as the buffer allows and return the length the whole text takes, so a result above the
  capacity means the text was cut. They never allocate.
- **The documents** are serde_json's, byte for byte both ways, so files written by 1.x load unchanged. A reader
  follows serde's rules: unknown fields are skipped, a missing or repeated field is refused, and the array form is
  accepted. (An unknown field may not hold a lone surrogate escape or nest past 128 levels, which serde_json would
  skip; ADR 002 row 12.) A refusal is `Err(JNT_ERR_DESERIALIZE)` with `*out` untouched.
- **Enums** have `jnt_<enum>_to_json(sb, k)`, `jnt_<enum>_from_json(text, n)` (the variant in the `Ok`) and
  `jnt_<enum>_debug(sb, k)`.
- **`{:?}` and `{:#?}`** are `jnt_<type>_debug(sb, &x, 0, 0)` and `jnt_<type>_debug(sb, &x, 1, 0)`, Rust's text byte
  for byte.

## Errors (row 2)

`JantuError` is a code: `JNT_ERR_INVALID_BEHAVIOR`, `JNT_ERR_INVALID_DRIVE`, `JNT_ERR_INVALID_SOCIAL_STATE` and
`JNT_ERR_COMPUTATION_ERROR` in Rust's variant order, then 2.0.0's `JNT_ERR_OUT_OF_MEMORY`, `JNT_ERR_DESERIALIZE`,
`JNT_ERR_BUFFER_TOO_SMALL` and `JNT_ERR_ALREADY_INITIALIZED`. A fallible function returns a `Result` whose `Err`
carries the code; `jnt_error_name(code)` is Rust's variant name and `jnt_error_message(code)` its message. The value
with its text is `JntError`, with Display (`jnt_error_display`), Debug and the JSON codec.

## Logging (row 13)

`logging::init()` and `try_init()` are `jnt_log_init()` and `jnt_log_try_init()`. They read `JANTU_LOG` once: a level
name (any case, or 0–5), or `jantu` / `jantu=<level>` items, falling back to `warn`. Other `EnvFilter` syntax is
refused with one warning. A later `try_init` is `Err(JNT_ERR_ALREADY_INITIALIZED)`. As in 1.2.0, jantu itself emits
no events, so the level governs your program's events.

## Accuracy (ADRs 003, 005)

2.0.0 computes `exp`, `ln_1p`, `sin`, `cos` and `powf` correctly rounded at binary32, and gives the same bits on
every target. Every other operation is the same binary32 arithmetic in Rust's order, so a stateful update takes
the same steps. 1.2.0 called the platform's libm with `std` (glibc on Linux) and the `libm` crate without it; the two
releases differ in the last bit wherever those misround, and are identical everywhere else. The golden corpus
(177,611 rows for the f32 tier, checked on x86_64 ELF, PE and aarch64) holds the correctly rounded values.

How much that is was measured on a model of 1.2.0's `std` build on glibc 2.44: 33 of the 177,611 rows differ, by 1 or
2 ulp. 22 of them are the math functions' own rows, and 11 are behaviour rows (`migratory_urge`, `migration_energy_cost`,
`allometric_scale`, `detection_probability`, `activity_level`). No discrete result changes (a threat response, a
dominant instinct, a threshold test, a count, a JSON document), no session diverges, and the four examples print the
same text ([ADR 005](../adr/005-two-precision-tiers-f32-first.md), class F (1)).

## Platforms (row 15)

2.0.0 is built and tested on x86_64 ELF, x86_64 PE and aarch64. A bare-metal program can use every function that
neither allocates, logs nor reads or writes JSON. Cyrius has no WASM target, so a WASM consumer stays on 1.2.x.

## Next: the f64 tier (2.1.0)

2.1.0 adds every function, type and codec that depends on the precision again in binary64 (`jnt64_*`, `Jnt64*`),
generated from the f32 source, with `[lib.f64]` and `[lib.dual]` bundles. The precision-free items in the
`src/*_shared.cyr` files keep their one name in both tiers: the unit enums and their members, their JSON codecs and
Debug (75 functions) and `jnt_season_from_day`, as do the error codes and integer constants. 2.0.0 code keeps working
unchanged.

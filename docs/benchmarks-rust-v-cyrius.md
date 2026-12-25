# Benchmarks — Rust 1.2.0 vs the Cyrius port

Each row times one benchmark body:
- **Rust:** jantu 1.2.0's own criterion record, `rust-old/bench-history.csv` (the run of 2026-12-01T21:09:23Z on this
  host, 56 benches, defined in `rust-old/benches/benchmarks.rs`). It is not re-run: no Rust runs anywhere (ADR 001);
- **Cyrius:** a `tests/*.bcyr` body run by `cyrius bench`, doing the same work, in the f32 tier (and, from 2.1.0, its
  generated f64 twin in a third column).

Milestones append rows as their modules land; M7 sets all 56 criterion benches against the port (port plan §9).
Numbers are host-specific, so compare within a column set, never across hosts. Speed is measured, not gated
(CLAUDE.md). A slow row is a finding to file, with its numbers, not a reason to change a value. The dev box is shared,
so rows come from runs pinned to one core (`taskset -c 5`), three rounds.

## Before the modules: what M0's probes measured

Port-parity §4.5 and §4.7 hold M0's numbers, at a load average of about 7:
- the correctly rounded binary32 functions cost 65–159 ns a call against 30–86 ns for the stdlib's builtins narrowed;
- a transcription of `stress/recover` takes 147 ns against Rust's 20 ns;
- `stress/apply_stressor` takes 28 ns against Rust's 3 ns.

Both stress rows come back here with the module at M2.

## M1 part 1: error (2026-12-02)

`error.rs` has no Rust bench. These rows measure the Cyrius forms on their own (`tests/jantu.bcyr`), each writing
into a 256-byte caller buffer through `jnt_sb_on`. Three rounds, pinned to core 5, at a load average of 3.6–4.5.

| Row | Rust | Cyrius |
|---|---|---|
| `error/display`: `invalid drive: negative hunger` (30 bytes) | — | 292–298 ns |
| `error/debug`: `InvalidDrive("negative hunger")` | — | 382–388 ns |
| `error/str_debug`: a str's `{:?}` of 11 chars, 4 of them past ASCII | — | 3.86–3.91 µs |

**Findings.**
- The str Debug writer spends about 0.9 µs on each char past ASCII, in the stdlib's `unicode_category` lookup. One
  lookup is made per char (mastishk's form). The cost is the stdlib's: its binary search decodes the hex text of its
  range records at every probe. mastishk measured it at 1.03 µs and put it in its upstream draft. jantu writes such
  text only for `JantuError`'s Debug and soorat's four String fields.
- The ASCII writers run at about 10 ns a byte: a call per byte into the never-growing builder. Neither is a hot path.

## M1 part 2: logging (2026-12-02)

`logging.rs` has no Rust bench. Three rounds, pinned to core 5, at a load average of about 4.

| Row | Rust | Cyrius |
|---|---|---|
| `logging/level_of`: the level `info,jantu=debug` gives | — | 142–144 ns |
| `logging/init`, once installed (the flag test) | — | 5–6 ns |

The reader runs once, at `jnt_log_init`. In the same rounds the error rows read 321–323 ns (display), 401–403 ns
(debug) and 4.15–4.18 µs (str_debug): 4–10% above part 1's, with the writers unchanged. That is the shared box's
load between the two sessions, not the code.

## M1 part 3: json (2026-12-02)

1.2.0 has no JSON bench. Three rounds, pinned to core 5, at a load average of 6.5. Each row writes into a 256-byte
caller buffer or reads a whole document: open (the pre-pass, bayan's tree in the inline arena), read, close.

| Row | Rust | Cyrius |
|---|---|---|
| `json/f32 write (0.1)` | — | 340–359 ns |
| `json/f32 write (0.12345679)` | — | 1.42–1.51 µs |
| `json/f32 read ("0.1")` | — | 483–512 ns |
| `json/f32 read, a midpoint ("1.0000000596046448")` | — | 1.57–1.67 µs |
| `json/struct read (an Instinct, 3 fields)` | — | 2.83–2.97 µs |
| `json/JantuError to_json` | — | 367–385 ns |
| `json/JantuError from_json` | — | 1.40–1.44 µs |

**Findings.**
- **Writes are the printer's cost.** A float's text is selah's Burger–Dybvig printer on a small exact bignum
  (`src/fmtf.cyr`), about 150 ns a digit. A stdlib shortest printer (cyrius issue
  2026-11-13-derive-debug-and-shortest-float-digits, which fmtf's header names) would take it.
- **A binary32 midpoint costs about 1.1 µs more to read.** The reader finds the number's text by its place in the
  document and compares it exactly with the midpoint (`UPSTREAM(L10)`). No text a 1.x writer produces is a midpoint,
  so saved documents never pay it.
- **A small document's read is mostly fixed cost.** The pre-pass copies the text into a freelist block, and bayan
  builds the tree in the document's inline arena: about 0.5 µs for one number, and 2.8 µs for a three-field struct.
  No global heap is touched (`tests/json.tcyr`'s soak).
- In the same rounds the error rows read 325–331 ns (display), 396–413 ns (debug) and 4.13–4.31 µs (str_debug). Those
  are within part 2's spread at a higher load: the writers are unchanged.

## M1 part 4: debug (2026-12-02)

1.2.0 has no Debug bench. Three rounds, pinned to core 5, at a load average of 4.7, each into a 256-byte caller
buffer.

| Row | Rust | Cyrius |
|---|---|---|
| `debug/f32 (0.1)` | — | 308–309 ns |
| `debug/f64 (0.1)` | — | 376–378 ns |
| `debug/Instinct {:#?}` (a unit variant, the `DriveLevel` newtype, an f32: 84 bytes) | — | 1.53 µs |

**Findings.**
- **A float's Debug costs what its JSON text costs**: one digit generation in the vendored printer. In the same rounds
  `json/f32 write (0.1)` read 319–320 ns. The f64 form's extra 70 ns is the larger bignum binary64's digits need.
- **An Instinct's `{:#?}` is two floats and 84 bytes**: about 0.6 µs of digits and 0.9 µs of text at about 10 ns a
  byte. That is the ASCII writers' rate from part 1: a call per byte into the builder, which never grows.
- Part 3's rows, rerun here at a lower load: `json/f32 write (0.12345679)` 1.33 µs, `error/display` 302–304 ns.

## M2 part 1: stress (2026-12-02)

1.2.0's criterion group `stress`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 4.7.

| Row | Rust | Cyrius |
|---|---|---|
| `stress/apply_stressor` (0.5) | 3 ns | 28 ns |
| `stress/recover` (1.0, 0.8) | 20 ns | 147–149 ns |
| `stress/stress_drive_modifier` (0.6, true) | 2 ns | 11 ns |

**Findings.** As P9 measured at M0 (`recover` 147 ns, `apply_stressor` 28 ns), the cost is the accuracy layer's, not
the module's:
- **`recover` is two correctly rounded `expf` calls** at about 65 ns each (P9). Rust's 20 ns is glibc's `expf`, which
  isn't correctly rounded everywhere. A faster correctly rounded `expf` would serve stress, habituation, memory and
  every other module that decays: a binary64 polynomial with a rounding test, exhaustively checked over every binary32
  argument as P3 scanned them. It is a math-layer task, not stress's.
- **`apply_stressor` is four calls to `_jnt_clamp`**, the NaN-semantic clamp, at 3–8 ns each. The compiler refuses to
  inline them (the open cyrius issue, ledger addendum at M0); Rust inlines them to two instructions.

### The binary32 exp's fast path (M2, 2026-12-02)

`_jnt_cr_expf` takes a binary64 evaluation to 2⁻⁴⁵ and a rounding test before the exact path, which it falls back to
(port-parity.md §4.8; ADR 003 as built). All 2³² binary32 arguments give the same bits as before. Three rounds, pinned
to core 5, at a load average of 8:

| Row | Rust | Before | After |
|---|---|---|---|
| `math/expf (-0.075)` | — | 52 ns (the exact path alone, in the same rounds) | 26 ns |
| `stress/recover` (1.0, 0.8) | 20 ns | 147–149 ns | 92 ns (105 in the third round, the load rising) |
| `stress/apply_stressor` (0.5), no exp | 3 ns | 28 ns | 27–28 ns |

What is left in `recover` is two 26 ns calls, and the clamp and arithmetic of the transcription, about 40 ns. The fast
path is 13 float operations at Cyrius's about 1.4 ns each.

## M2 part 2: instinct (2026-12-02)

1.2.0's criterion group `instinct`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 5.

| Row | Rust | Cyrius |
|---|---|---|
| `instinct/drive_level_new` (0.75) | 0 ns | 12 ns |
| `instinct/update_priority` (fear, drive 0.8) | 1 ns | 20 ns |
| `instinct/dominant_instinct_9` | 4 ns | 46 ns |

**Findings.** No transcendental here, so the cost is the call shape. `drive_level_new` is `_jnt_clamp01`, which the
compiler won't inline (19 ns as P9 measured it, 8 over the floor), plus the store. `update_priority` builds the
default weights, then calls `for_type` and `_jnt_clamp`. `dominant_instinct` walks nine instincts at about 5 ns each.
Rust inlines all of it into a few instructions. The `#inline` gap is the cyrius issue the M0 addendum covers.

## M2 part 3: survival (2026-12-02)

1.2.0's `select_threat_response` bench, the same arguments (0.7, 0.5, 1.2, 0.6), a million calls in batches of 1,000.
Three rounds, pinned to core 5, at a load average of 5.

| Row | Rust | Cyrius |
|---|---|---|
| `select_threat_response` | 2 ns | 24–25 ns |

**Findings.** It is 15 float operations, the `_jnt_max` call and three comparisons, at Cyrius's about 1.4 ns an
operation (port-parity §4.8); Rust inlines it to a handful of instructions.

## M2 part 4: habituation (2026-12-02)

1.2.0's criterion group `habituation`, the same bodies under the default parameters, a million calls each in batches
of 1,000. Three rounds, pinned to core 5, re-run at M2 part 5 at a load average of 9, where stress's rows came within
15% of their record. The first rounds, at a load of 21, ran at about twice these times, stress's rows too.

| Row | Rust | Cyrius |
|---|---|---|
| `habituation/expose` (0.5) | 5 ns | 29–32 ns |
| `habituation/decay` (1.0), two `expf` | 5 ns | 74–88 ns |
| `habituation/response_multiplier` | 0 ns | 6 ns |

**Findings.** `expose` costs what `apply_stressor` does (31–32 ns in the same rounds): about ten float operations and
four calls the compiler won't inline (two `_jnt_clamp`, two `_jnt_sat_u32`). `decay` is two correctly rounded `expf`
calls and four operations, below `recover` (107–108 ns in the same rounds), which has more around its two calls.
`response_multiplier` is three operations and the call; Rust inlines all three bodies.

## M2 part 5: memory (2026-12-02)

1.2.0's criterion group `memory`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 9 (stress's rows within 15% of their record in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `memory/reinforce` (0.4) | 5 ns | 24–25 ns |
| `memory/forget` (1.0), one `expf` | 3 ns | 58 ns |
| `memory/social_recognition` (8, 50.0), two `expf` | 5 ns | 86–87 ns |

**Findings.** `reinforce` is about eight float operations and three calls (`_jnt_clamp` twice, `_jnt_sat_u32`
twice). `forget` adds to one correctly rounded `expf` (about 26 ns, port-parity §4.8) a count's conversion, a
division and the floor test. `social_recognition` is two `expf` calls, one conversion and Rust's max. As in stress and
habituation, the gap to Rust is the correctly rounded exponential and calls Rust inlines.

## M3 part 1: social (2026-12-03)

1.2.0's criterion group `social`, the same bodies, a million calls each in batches of 1,000. Three rounds each, pinned
to core 5, at a load average of 5 (memory's rows at or under their record in the same rounds: `reinforce` 21–23 ns,
`social_recognition` 77–78 ns). An earlier set at a load of 8 to 16 showed the same ratio, at about twice the times.

| Row | Rust | Cyrius |
|---|---|---|
| `social/hierarchy_contest` (0.9 against 0.6, 0.8 and 0.7) | 1 ns | 7 ns |
| `social/group_cohesion_100` (0, 0.5, … 49.5 within 100), `_jnt_at` a call | 40 ns | 461–474 ns |
| `social/group_cohesion_100`, `_jnt_at` inlined | 40 ns | 278–284 ns |

**Findings.** `contest` is two multiplications and a comparison behind a call with four arguments, which Rust inlines
to a single instruction sequence. `group_cohesion` is a hundred dependent additions; Rust's loop keeps the sum in a
register, while the port's took a call per element until `_jnt_at` was inlined, which made it 1.65 times faster. The
rest, about 2.8 ns a step, is the binary32 arithmetic's cost on this toolchain: a load and an add.

## M3 part 2: contagion (2026-12-03)

1.2.0's criterion group `contagion`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned
to core 5, at a load average of 5 (memory's rows at their record in the same rounds: `reinforce` 22–24 ns,
`social_recognition` 86–88 ns).

| Row | Rust | Cyrius |
|---|---|---|
| `contagion/emotional_influence` (0.8, 0.7, 15, 100) | 2 ns | 26–29 ns |
| `contagion/aggregate_pressure_20` (20 influences, fear every third, calm otherwise) | 26 ns | 115–168 ns |

**Findings.** `emotional_influence` is two comparisons, two clamps (calls Rust inlines), a division and six
multiplications and additions. `aggregate_pressure` steps a struct pointer, checks each state and adds into a typed
`f32[4]` 20 times, then ranks four totals: about 6–8 ns an influence against Rust's 1.3. The spread between rounds is
the box's load; the other rows held.

## M3 part 3: kin (2026-12-03)

1.2.0's criterion group `kin`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to core
5, at a load average of 4 (memory's `reinforce` at 21–22 ns in the same rounds, under its record).

| Row | Rust | Cyrius |
|---|---|---|
| `kin/hamiltons_rule` (0.5, 3, 1) | 0 ns | 6 ns |
| `kin/should_alarm_call` (0.5, 8, 0.3, 0.6) | 1 ns | 26 ns |

**Findings.** `hamiltons_rule` is one multiplication and a comparison behind a call. `should_alarm_call` adds two
clamps, three multiplications, the saturation and the conversion of the group size, each a call Rust inlines, and the
call to the rule. Marking the rule `#inline` left both rows where they were (6–7 and 26–27 ns over three rounds), so it
stays a call.

## M3 part 4: pack (2026-12-03)

1.2.0's criterion group `pack`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 6 (`math/expf` at 27–28 ns and memory's `reinforce` at 22–24 ns in the same rounds, at
their record).

| Row | Rust | Cyrius |
|---|---|---|
| `pack/hunt_success_probability` (8, 1.5) | 5 ns | 52–57 ns |
| `pack/food_share` (0.8, 10) | 1 ns | 15–17 ns |
| `pack/food_share_10000` (0.8, 10,000) | 1 ns | 15–16 ns |

**Findings.** `hunt_success_probability` is one correctly rounded `expf` (27–28 ns) and the clamp, max, saturation
and conversion calls Rust inlines. `food_share` is constant time in the port as in 1.2.0: 10 and 10,000 members cost
the same, five operations and the saturation and conversion behind a call.

## M3 part 5: swarm (2026-12-03)

1.2.0's criterion group `swarm`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 5 (memory's `reinforce` at 22–25 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `swarm/path_selection_probability` (3, [1, 2, 3, 4, 5]) | 3 ns | 19–21 ns |
| `swarm/quorum_reached` (7, 10, 0.6) | 1 ns | 17–19 ns |

**Findings.** `path_selection_probability` is five dependent additions through the inlined `_jnt_at`, a comparison
and a division: about 3 ns an element, as `group_cohesion`'s. `quorum_reached` is two saturations and two conversions
(calls Rust inlines), a division and a comparison.

## M3 part 6: territory (2026-12-03)

1.2.0's criterion bench `territorial_response` (ungrouped in 1.2.0), the same body, a million calls in batches of
1,000. Three rounds, pinned to core 5, at a load average of 4 (memory's `reinforce` at 21–22 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `territorial_response` (0.8, 0.5, 0.7) | 1 ns | 15 ns |

**Findings.** Two NaN-dropping max calls, an addition, a division and a multiplication behind a call; Rust inlines
all of it.

## M3 part 7: signals (2026-12-03)

1.2.0's criterion group `signals`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 3 to 5 (`math/expf` at 25 ns and memory's `reinforce` at 21 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `signals/signal_range` (Acoustic, 0.8) | 1 ns | 9 ns |
| `signals/detection_probability` (0.7, 30, 100, 0.2) | 6 ns | 72–73 ns |

**Findings.** `signal_range` is a clamp, a branch on the modality and a multiplication. `detection_probability` is
one correctly rounded `expf` (25 ns), two clamps and a third on the result, two divisions and seven other operations,
the calls Rust inlines.

## M4 part 1: foraging (2026-12-03)

1.2.0's criterion group `foraging`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 3 (memory's `reinforce` at 21 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `foraging/should_pursue` (PreyItem { 120, 4 }, 25) | 0 ns | 8 ns |
| `foraging/giving_up_density` (0.4, 0.2, 1) | 1 ns | 16 ns |
| `foraging/vigilance_fraction` (0.6, 0.3, 12) | 2 ns | 37 ns |

**Findings.** `should_pursue` is the profitability's division and a comparison behind two calls. `giving_up_density`
is two clamps and four operations. `vigilance_fraction` adds to two clamps and six operations the group size's
saturation, its conversion and a correctly rounded square root (a binary64 `sqrt`, narrowed), each a call Rust
inlines.

## M4 part 2: landscape (2026-12-03)

1.2.0's criterion group `landscape`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 4 to 5 (memory's `reinforce` at 22–25 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `landscape/perceived_risk` (0.8, 0.4, 25) | 6 ns | 139–147 ns |
| `landscape/fear_foraging_efficiency` (0.6, 0.7) | 1 ns | 24 ns |
| `landscape/group_dilution` (16, 0.5) | 4 ns | 24 ns |

**Findings.** `perceived_risk` is one correctly rounded `log1pf` (about 100 ns by P9: pramana's binary64 `log1p`,
narrowed with the midpoint tie-break) and twelve other operations and calls. `expf` was in the same position until it
gained a binary64 fast path with an exhaustive proof (P12, 52 → 26 ns); `log1pf` has none yet, and mating's
competition terms take it too. `group_dilution` is a saturation, a conversion, a correctly rounded square root and a
division.

### The binary32 log1p's fast path (M4, 2026-12-03)

`_jnt_cr_log1pf` gained the exp's method (port-parity.md §4.9): a binary64 value within 2⁻⁴⁸ of ln(1 + x) and a
rounding test before the exact path. Three rounds, pinned to core 5 (`math/expf` at its recorded 26 ns and memory's
`reinforce` at 21–22 ns in the same rounds).

| Row | Before | After |
|---|---|---|
| `math/log1pf (25)`, the table reduction | 98–99 ns (the exact path alone) | 35–37 ns |
| `math/log1pf (0.003)`, the series | — | 23–24 ns |
| `landscape/perceived_risk` (0.8, 0.4, 25) (Rust 6 ns) | 139–147 ns | 67–68 ns |

**Findings.** The fast value is about twenty binary64 operations, a table load and the rounding test; the exact path
it replaces evaluated pramana's binary64 log1p to its own correct rounding (double-double arithmetic), then the
binary32 midpoint test. What is left of `perceived_risk` beyond the logarithm is its three floors and clamps and
eight operations, the calls Rust inlines.

## M4 part 3: gametheory (2026-12-03)

1.2.0's criterion group `gametheory`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned
to core 5, at a load average of 3 (memory's `reinforce` at 21–22 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `gametheory/hawk_dove_ess` (2, 5) | 1 ns | 11 ns |
| `gametheory/war_of_attrition_duration` (10, 0.7, 0.4) | 1 ns | 18 ns |
| `gametheory/producer_payoff` (0.6, 20, 0.4) | 2 ns | 31 ns |

**Findings.** `hawk_dove_ess` is two comparisons, a division and a clamp. `war_of_attrition_duration` is two clamps,
a NaN-dropping min and a multiplication. `producer_payoff` adds to two clamps and a max the group size's saturation and
conversion and seven operations, each call one Rust inlines.

## M4 part 4: coevolution (2026-12-03)

1.2.0's criterion group `coevolution`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned
to core 5, at a load average of 4 (memory's `reinforce` at 21 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `coevolution/trait_pressure` (0.5, 0.8, 0.7) | 1 ns | 24–26 ns |
| `coevolution/functional_response_type2` (50, 0.5, 0.2) | 1 ns | 14–15 ns |

**Findings.** `trait_pressure` is three clamps and a NaN-dropping max, each a call, and five operations;
`functional_response_type2` is two comparisons, one max and five operations. Rust inlines all of them. `_jnt_clamp` and
`_jnt_max` are not `#inline`. Whether inlining them pays is a cross-module question for `src/mathx.cyr`, to be measured
over every module's benches at once, not decided for one module.

## M4 part 5: mating (2026-12-03)

1.2.0's criterion group `mating`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 2–4 (memory's `reinforce` at 21 ns and `math/log1pf (25)` at 35 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `mating/attractiveness` (0.8, 0.7, 0.6, 0.7, 0.8) | 1 ns | 15 ns |
| `mating/mate_acceptance` (those traits, 0.4, 5) | 9 ns | 79 ns |
| `mating/display_cost` (0.7, 0.8) | 1 ns | 20 ns |
| `mating/selection_pressure` (3) | 4 ns | 41 ns |

**Findings.** Both `ln_1p` terms take the table path of the binary32 log1p's fast path (35 ns alone). Rust's is
glibc's `log1pf`, not correctly rounded, which with two operations is its 4 ns `selection_pressure`; the port's is that
logarithm and the same two operations. `mate_acceptance` adds
to it the attractiveness (15 ns: five products and four sums through a struct pointer, and a clamp), the count's
saturation and conversion, three clamps and five operations. `display_cost` is three clamps, the calls Rust inlines,
and six operations.

## M4 part 6: genetics (2026-12-03)

1.2.0's criterion group `genetics`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5, at a load average of 5–6 (memory's `reinforce` at 23–26 ns in the same rounds, against its 21 ns at rest).

| Row | Rust | Cyrius |
|---|---|---|
| `genetics/crossover` (default, default, [0.01; 5]) | 4 ns | 160–173 ns |
| `genetics/genome_fitness` (default, [1; 5], [0.5; 5]) | 5 ns | 124–146 ns |

**Findings.** `crossover` is five traits, each an `inherit_trait` (a clamp), a `HeritableTrait::new` (two clamps), a
slice read and five operations: fifteen calls to `_jnt_clamp` among twenty-five. `genome_fitness` reads ten slice
values and makes five `phenotype` calls (two clamps each) and a last clamp. Rust inlines all of them. This is the
question part 4 recorded for `src/mathx.cyr`'s `_jnt_clamp`, `_jnt_max` and `_jnt_min` (not `#inline`), now the
largest share of these two rows; it is to be measured over every module's benches at once.

## `#inline` and the clamp helpers (2026-12-03, between M4's parts)

Parts 4 to 6 found most of several rows' cost in calls to `src/mathx.cyr`'s NaN-semantic helpers (`_jnt_clamp`,
`_jnt_max`, `_jnt_min`, `_jnt_clamp01` and their `_jnt64_` twins), which Rust inlines. This measured what `#inline`
can do for them at the pin (cyrius 6.7.18). Nothing was kept: `src/` is unchanged.

**What `#inline` takes.** A probe of the four as written, each marked `#inline`, compiles with four refusals, each a
warning (so the suites would no longer be warning-free):

| Helper | 6.7.18's refusal |
|---|---|
| `_jnt_max`, `_jnt_min` | `body has control flow or a var declaration` |
| `_jnt_clamp` | `fn takes more than 2 parameters` |
| `_jnt_clamp01` | `body exceeds 32 tokens` |

This is the open cyrius issue `2026-11-11-inline-refuses-small-numeric-helpers` (jantu's addendum is in
`docs/development/issues/`). max and min have two parameters, so they can take a branch-free form that `#inline`
accepts: `b ^ ((a ^ b) & (0 - ((b != b) | (a > b))))`, a selected on the bit patterns when b is NaN or a > b. It
gives the same bits as the `if` form on every pair of 10 special binary32 values and 12 special binary64 values (NaN
payloads, ±0, ±inf, subnormals, the largest finite), and every suite, the parity corpus included, passed with it.

**max and min inlined: no net gain.** Three rounds of each variant, interleaved (the committed `src/mathx.cyr`, then
the branch-free one, three times), pinned to core 5 at a load average of 4–6. Rows that moved beyond the spread:

| Row | Calls | `#inline` branch-free |
|---|---|---|
| `gametheory/war_of_attrition_duration` (calls min) | 18 ns | 15 ns |
| `instinct/drive_level_new` (clamp01, so max and min) | 12 ns | 10 ns |
| `genetics/crossover` | 145–149 ns | 142–144 ns |
| `gametheory/producer_payoff` (calls max) | 30–31 ns | 33–34 ns |
| `contagion/aggregate_pressure_20` | 107–109 ns | 111–112 ns |
| `genetics/genome_fitness` | 116–117 ns | 118 ns |
| `landscape/group_dilution` (calls neither) | 20–21 ns | 26–27 ns |

Every other row stayed within its spread. max and min are 21 of 118 call sites; the gains are a few nanoseconds where
they are called, matched by losses elsewhere (some, like `group_dilution`'s, from code placement alone). Not kept.

**What inlining the clamps would buy.** A probe copy of two library functions with every clamp (and max, and in
crossover `inherit_trait` and `HeritableTrait::new`) written in place as Rust's two `if`s, against the library's
calls, in one binary, two rounds each; the same bits on the bench inputs:

| Row | Calls (the library) | Written in place |
|---|---|---|
| `coevolution/trait_pressure` (0.5, 0.8, 0.7) | 25 ns | 14–15 ns |
| `genetics/crossover` (default, default, [0.01; 5]) | 145–147 ns | 64–65 ns |

**Findings.** The saving is in `_jnt_clamp` (97 of 118 sites) and in the small functions built on it, none of which
6.7.18's `#inline` takes: three parameters, a pointer parameter, an `if` or a local each refuses. Writing them out by
hand at each site would duplicate Rust's clamp rule a hundred times, which the port keeps in one helper; it is not
done. jantu's addendum to the cyrius issue now carries these numbers. When `#inline` accepts a three-parameter body
with two `if`s, marking `_jnt_clamp` (and `_jnt_clamp01`) is the change to measure again.

## M4 part 7: lifecycle (2026-12-03)

1.2.0's criterion group `lifecycle`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned
to core 5, at a load average of 3–5 (memory's `reinforce` at 21–22 ns and `math/expf` at 26–27 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `lifecycle/basal_metabolic_rate` (70, 70) | 5 ns | 158–165 ns |
| `lifecycle/estimated_lifespan` (70, 10) | 5 ns | 159–164 ns |
| `lifecycle/heart_rate_bpm` (70, 200) | 5 ns | 157–164 ns |

**Findings.** Each is one correctly rounded `powf` (159 ns by P9: kimiya's binary64 `pow` to its own correct rounding,
then the binary32 midpoint test) and a multiplication. Rust's is glibc's or libm's `powf`, not correctly rounded.
`expf` and `log1pf` gained a binary64 fast path with an exhaustive proof (P12, P13); `powf` has none, and it is the
whole of these rows.

### The binary32 pow's fast path (M4, 2026-12-03)

`_jnt_cr_powf` gained the exp's method (port-parity.md §4.10): a binary64 value within 2⁻⁵⁰ of x^y and a rounding test
before the exact path, proven by probe P14 on every binary32 x at jantu's exponents and on 2³⁰ pairs. Three rounds,
pinned to core 5 (`math/expf` at 25 ns and memory's `reinforce` at 20–21 ns in the same rounds).

| Row | Before | After |
|---|---|---|
| `math/powf (70, 0.75)` | 145 ns (the exact path alone) | 88–89 ns |
| `lifecycle/basal_metabolic_rate` (70, 70) (Rust 5 ns) | 158–165 ns | 96 ns |
| `lifecycle/estimated_lifespan` (70, 10) (Rust 5 ns) | 159–164 ns | 96 ns |
| `lifecycle/heart_rate_bpm` (70, 200) (Rust 5 ns) | 157–164 ns | 97 ns |

**Findings.** The fast value is about 55 binary64 operations and three table loads. The exact path it replaces was
kimiya's binary64 pow to its own correct rounding (to about 2⁻⁶³, with a degree-8 ln and Dekker's product), then the
binary32 midpoint test. A binary32 answer needs far less: here 2⁻⁵⁰. What is left of each lifecycle law beyond the
`powf` is its guard, a call and a multiplication.

## M5 part 1: circadian (2026-12-03)

1.2.0's criterion group `circadian`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned
to core 5, at a load average of 5 (memory's `reinforce` at 21–22 ns and `math/expf` at 26–27 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `circadian/activity_level` (diurnal, 14.5) | 2 ns | 123–128 ns |
| `circadian/drive_modifier` (diurnal, 14.5, active) | 5 ns | 126–132 ns |
| `circadian/zeitgeber_correction` (2, 0, 24, 0.2) | 2 ns | 18–19 ns |

**Findings.** `activity_level` is one correctly rounded `cosf` (109 ns by P9: kimiya's binary64 cos to its own
correct rounding, then the binary32 midpoint test) and nine operations; `drive_modifier` is that and a call. `cosf`
and `sinf` have no binary64 fast path yet; `expf`, `log1pf` and `powf` have one each, proven by P12, P13 and P14, and
the same method with an exhaustive scan would serve them. `zeitgeber_correction` takes the fast path's one wrap at
the bench's phases: a clamp and seven operations.

### The binary32 sin's and cos's fast path (M5, 2026-12-03)

`_jnt_cr_sinf` and `_jnt_cr_cosf` gained the method (port-parity.md §4.11): a binary64 value within 2⁻⁴⁹ of f(|x|) and
a rounding test before the exact path, proven by probe P15 over all 2³² arguments of each. Three rounds, pinned to
core 5 (`math/expf` at 25 ns and memory's `reinforce` at 21 ns in the same rounds).

| Row | Before | After |
|---|---|---|
| `math/sinf` (0.75; 100) | 96 ns (the exact path alone, at 100) | 45–46 ns; 45–46 ns |
| `math/cosf` (0.75; 100) | 94–95 ns (the exact path alone, at 100) | 46 ns; 44 ns |
| `circadian/activity_level` (diurnal, 14.5) (Rust 2 ns) | 123–128 ns | 70–71 ns |
| `circadian/drive_modifier` (diurnal, 14.5, active) (Rust 5 ns) | 126–132 ns | 72 ns |

**Findings.** The fast value is the reduction (six operations), the table split and two loads, the two short
polynomials and the combination: about thirty binary64 operations. The exact path it replaces was kimiya's binary64
sin or cos to its own correct rounding (a double-double reduction and evaluation, then its rounding test), then the
binary32 midpoint test. What remains of `activity_level` beyond the cosine is its two guards, the phase and the
mapping onto [1 − amplitude, 1]: about a dozen operations and the calls.

## M5 part 2: migration (2026-12-03)

1.2.0's criterion group `migration`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned
to core 5 (memory's `reinforce` at 21 ns and `math/expf` at 26 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `migration/migratory_urge_obligate` (270, 0.5, 0.3, Obligate) | 6 ns | 72 ns |
| `migration/migration_energy_cost` (5, flying, 0.3) | 6 ns | 107–108 ns |

**Findings.** The obligate urge is one correctly rounded `sinf` on its fast path (45–46 ns, `math/sinf`) at
TAU·270/365, a saturation, the phase's three operations and the pulse's two. It measured 83–84 ns as transcribed; the
food and temperature clamps, which only the condition strategies read, now run after the sedentary and obligate arms,
and that took it to 72 ns with the same bits (every row still at 0 ulp). The cost is one correctly rounded `powf` at
−0.3 on its fast path (92 ns at `math/powf (70, 0.75)` in the same rounds; P14 scanned the exponent), a clamp and four
operations. Rust's are glibc's or libm's `sinf` and `powf`, not correctly rounded.

## M5 part 3: bridge (2026-12-03)

1.2.0's criterion group `bridge`, the same bodies, a million calls each in batches of 1,000. Three rounds, pinned to
core 5 (memory's `reinforce` at 21–22 ns and `math/expf` at 25–27 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `bridge/temperature_to_activity_scale` (18) | 3 ns | 46 ns |
| `bridge/precipitation_to_shelter_urgency` (7.5) | 0 ns | 9 ns |
| `bridge/locomotion_to_footstep_params` (3, 1.2) | 1 ns | 13 ns |

**Findings.** The activity scale is one correctly rounded `expf` on its fast path (25–27 ns) and the range test and
six operations around it. The urgency is a comparison, a division and the clamp call. The footsteps write a record on
the caller's stack through an out-pointer: a comparison, two multiplications or divisions, a division and the clamp.
Rust's numbers come with its inlining and constant folding (0 ns for the urgency means the call was folded into the
loop, and 2·15·15 is one constant there); Cyrius makes each call and computes each step.

## M6 part 1: soorat's SwarmField (2026-12-03)

1.2.0's criterion bench `soorat/swarm_field_1000_agents_64x64`, the same body: 1,000 agents at ((t·7.31) % 128,
(t·3.17) % 128) with velocities (sin(t/10), cos(t/10)), binned on a 64 × 64 grid of 2 m cells. Each call builds the
field and drops it, ten calls a batch and 1,000 batches. Three rounds, pinned to core 5 (memory's `reinforce` at
21 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `soorat/swarm_field_1000_agents_64x64` | 7.07 µs | 143 µs as transcribed; 126 µs after the fold's reordering |

**Findings.** A scratch profile split the 143 µs:
- **Buffers, about 28 µs:** allocating the two zeroed buffers (16 KB and 32 KB) and touching their pages. Each is
  over the freelist's 4,096-byte classes, so it is a mapping of its own, made at the build and unmapped at the drop.
  Rust's allocator reuses its memory across iterations.
- **The cell pass, about 11 µs:** over 4,096 cells, most of it the `max_density` fold's call on every cell. Folding
  at occupied cells alone gives the same bits, since an empty cell's +0 leaves a +0-seeded maximum unchanged. An
  empty build fell from 39 to 24 µs, and the bench from 143 to 126 µs.
- **The agents, about 100 ns each:** the `as usize` casts and the slice writes are calls (`_jnt_put` takes three
  parameters, past `#inline`'s limit).

Putting both buffers in one block would save one map and unmap pair (about 4%) at the cost of a less obvious
ownership rule, so it was not done.

## M6 part 2: soorat's structures (2026-12-03)

1.2.0 has no bench for AgentField, TerritoryMap, MigrationPath or SocialGraph; this one measures the Cyrius form on its
own. An AgentField of 1,000 agents is built, each agent's 8-byte state copied into a block of its own and the record
moved in, then the field dropped. Ten builds a batch, 100 batches; three rounds, pinned to core 5 (memory's
`reinforce` at 21 ns in the same rounds).

| Row | Rust | Cyrius |
|---|---|---|
| `soorat/agent_field_1000_build_drop` | — | 153–154 µs |

**Findings.** That is about 153 ns an agent:
- its text's freelist block (a 16-byte size class, reused across builds);
- the 48-byte record's move, a word at a time;
- the field's growth, doubling from 4 to 1,024 records: nine regrowths, each copying the records so far;
- at the drop, a free per text and one for the block.

## M6 part 3: soorat's JSON (2026-12-03)

1.2.0 has no bench for its JSON; this one measures the Cyrius form on its own. An AgentField of 100 agents is written
as serde_json writes it (about 9 KiB) and read back into a new field, which is then dropped. 100 round trips a batch,
100 batches; three rounds, pinned to core 5 (memory's `reinforce` at 21–22 ns in the last two rounds, 47 ns in the
first, which ran under load).

| Row | Rust | Cyrius |
|---|---|---|
| `soorat/agent_field_100_json_roundtrip` | — | 0.996–1.01 ms (1.12 ms in the loaded round) |

**Findings.** About 10 µs an agent for its 136 bytes of text:
- the pre-pass over the text;
- bayan's tree, in a freelist arena that the read releases;
- eight floats, each read as the binary32 nearest its decimal text;
- the state's block, the record's move into the field, and the field's growth.

## M7: all 56 twins, for 2.0.0 (2026-12-03)

Every criterion bench of 1.2.0 against its Cyrius twin, in one table. `scripts/bench_record.py --check` (in the gates)
proves each of the 56 benches in 1.2.0's last recorded run has a twin of the same name in `tests/jantu.bcyr`, and no
name twice. The Cyrius column is the median of three `cyrius bench` rounds, pinned to core 5 at a load average of 2
to 3.5, with the rounds within 1% of each other (`swarm_field_1000_agents_64x64` 125.0–125.6 µs, `crossover` 147 ns in
all three). Nothing in `src/` changed for it.

| Bench | Rust 1.2.0 | Cyrius 2.0.0 | Cyrius / Rust |
|---|---:|---:|---:|
| `instinct/drive_level_new` | 0 ns | 12 ns | — |
| `instinct/update_priority` | 1 ns | 20 ns | 20.0× |
| `instinct/dominant_instinct_9` | 4 ns | 44 ns | 11.0× |
| `select_threat_response` | 2 ns | 23 ns | 11.5× |
| `lifecycle/basal_metabolic_rate` | 5 ns | 97 ns | 19.4× |
| `lifecycle/estimated_lifespan` | 5 ns | 97 ns | 19.4× |
| `lifecycle/heart_rate_bpm` | 5 ns | 97 ns | 19.4× |
| `pack/hunt_success_probability` | 5 ns | 49 ns | 9.8× |
| `pack/food_share` | 1 ns | 20 ns | 20.0× |
| `pack/food_share_10000` | 1 ns | 20 ns | 20.0× |
| `social/hierarchy_contest` | 1 ns | 6 ns | 6.0× |
| `social/group_cohesion_100` | 40 ns | 272 ns | 6.8× |
| `swarm/path_selection_probability` | 3 ns | 17 ns | 5.7× |
| `swarm/quorum_reached` | 1 ns | 17 ns | 17.0× |
| `territorial_response` | 1 ns | 14 ns | 14.0× |
| `habituation/expose` | 5 ns | 25 ns | 5.0× |
| `habituation/decay` | 5 ns | 63 ns | 12.6× |
| `habituation/response_multiplier` | 0 ns | 5 ns | — |
| `circadian/activity_level` | 2 ns | 70 ns | 35.0× |
| `circadian/drive_modifier` | 5 ns | 72 ns | 14.4× |
| `circadian/zeitgeber_correction` | 2 ns | 17 ns | 8.5× |
| `contagion/emotional_influence` | 2 ns | 25 ns | 12.5× |
| `contagion/aggregate_pressure_20` | 26 ns | 111 ns | 4.3× |
| `migration/migratory_urge_obligate` | 6 ns | 70 ns | 11.7× |
| `migration/migration_energy_cost` | 6 ns | 106 ns | 17.7× |
| `mating/attractiveness` | 1 ns | 15 ns | 15.0× |
| `mating/mate_acceptance` | 9 ns | 80 ns | 8.9× |
| `mating/display_cost` | 1 ns | 19 ns | 19.0× |
| `mating/selection_pressure` | 4 ns | 41 ns | 10.2× |
| `coevolution/trait_pressure` | 1 ns | 24 ns | 24.0× |
| `coevolution/functional_response_type2` | 1 ns | 14 ns | 14.0× |
| `stress/apply_stressor` | 3 ns | 26 ns | 8.7× |
| `stress/recover` | 20 ns | 90 ns | 4.5× |
| `stress/stress_drive_modifier` | 2 ns | 10 ns | 5.0× |
| `memory/reinforce` | 5 ns | 21 ns | 4.2× |
| `memory/forget` | 3 ns | 50 ns | 16.7× |
| `memory/social_recognition` | 5 ns | 75 ns | 15.0× |
| `signals/signal_range` | 1 ns | 9 ns | 9.0× |
| `signals/detection_probability` | 6 ns | 72 ns | 12.0× |
| `genetics/crossover` | 4 ns | 147 ns | 36.8× |
| `genetics/genome_fitness` | 5 ns | 116 ns | 23.2× |
| `foraging/should_pursue` | 0 ns | 8 ns | — |
| `foraging/giving_up_density` | 1 ns | 16 ns | 16.0× |
| `foraging/vigilance_fraction` | 2 ns | 37 ns | 18.5× |
| `gametheory/hawk_dove_ess` | 1 ns | 11 ns | 11.0× |
| `gametheory/war_of_attrition_duration` | 1 ns | 16 ns | 16.0× |
| `gametheory/producer_payoff` | 2 ns | 30 ns | 15.0× |
| `kin/hamiltons_rule` | 0 ns | 6 ns | — |
| `kin/should_alarm_call` | 1 ns | 25 ns | 25.0× |
| `landscape/perceived_risk` | 6 ns | 66 ns | 11.0× |
| `landscape/fear_foraging_efficiency` | 1 ns | 20 ns | 20.0× |
| `landscape/group_dilution` | 4 ns | 27 ns | 6.8× |
| `bridge/temperature_to_activity_scale` | 3 ns | 46 ns | 15.3× |
| `bridge/precipitation_to_shelter_urgency` | 0 ns | 9 ns | — |
| `bridge/locomotion_to_footstep_params` | 1 ns | 13 ns | 13.0× |
| `soorat/swarm_field_1000_agents_64x64` | 7066 ns | 125.60 µs | 17.8× |

**Findings.**
- **Cyrius / Rust** over the 51 rows where Rust's time is not 0: geometric mean 12.7×, median 14×, from 4.2×
  (`memory/reinforce`) to 36.8× (`genetics/crossover`). Rust's five 0 ns rows are calls the compiler folded into
  criterion's loop; their twins stand on their own (5–12 ns).
- **Where it goes**, from the sections above:
  - **The NaN-semantic clamps.** `_jnt_clamp` and its siblings are calls at 118 sites, since 6.7.18's `#inline`
    refuses them; written in place, `crossover` drops from 146 to 64 ns. It is filed with the cyrius inline issue and
    not done by hand.
  - **The correctly rounded transcendentals.** Each has a fast path with an accurate fallback (the exp, log1p, pow, and
    sin and cos sections). The rows with one are 41–106 ns, against port plan §9's expected 40–70 ns. The two `powf`
    rows run above it: Kleiber scaling at 97 ns and `migration_energy_cost` at 106 ns.
  - **Arithmetic rows over one value** are 5–44 ns, `dominant_instinct_9` (nine priorities compared) the highest.
    Those over a slice or a genome are 111–272 ns: `aggregate_pressure_20`, `genome_fitness` and `crossover` (five
    traits, each clamped) and `group_cohesion_100`.
- **SwarmField** at 1,000 agents on a 64 × 64 grid is 126 µs against Rust's 7.07 µs. M6 part 1's profile puts about
  100 ns of it on each agent (the `as usize` casts and slice writes are calls, past `#inline`'s limit) and about 28 µs
  on the two zeroed buffers, each a mapping of its own.

Speed is measured, not gated. Every row returns the reference's bits, which Rust's do not always (ADR 005's class F
(1) report).

## 2.0.1: the P(-1) audit's speed changes (2026-12-04)

The host was loaded through 2.0.1's work (load averages of 3 to 48), so each change was measured as an interleaved,
pinned comparison of 2.0.0's code against 2.0.1's in one process. 2.0.0's code was taken from the `2.0.0` tag or the
commit before the change. Both forms see the same load, so their ratio holds where absolute numbers drift.

| Change | 2.0.0 | 2.0.1 | Bits |
|---|---:|---:|---|
| `_jnt_cr_expf` at −120, early-out (audit X2) | 131.6 ns a probe call | 19.1 ns | the exact path agreed on all 2,038,340,661 saturating patterns |
| `instinct/update_priority`, one weight read (M1) | 49.6 ns a probe call | 23.6 ns | 13,013 cases in the audit's probe |
| `soorat/swarm_field_1000_agents_64x64`, inlined stores (S7) | 125.2 µs | 109.0 µs | buffers byte-identical |
| f32 JSON read of 16,000 midpoints, the number index (J1) | 15,222 ms | 25 ms | no row changed |
| `json/f32 read, a midpoint`, a 1-number document | 1.438 µs | 1.451 µs | a short text keeps the scan |
| AgentField of 1,000 built and dropped (S1, S3, S4's guards) | 151.1–151.7 µs | 155.2–155.8 µs | — |

A pinned `cyrius bench` round at load 4–5 agrees: `instinct/update_priority` 10 ns (20 at M7), the new
`math/expf, saturating to +0` row 7 ns, and SwarmField 119.6 µs (125.0 at M7) though untouched rows ran 5–10% slow.
The build-and-drop's 2.7% is the price of the three guards that close audit S1, S3 and S4: the reserve's 2⁶² check,
the text's, and the push's range test, about 4 ns an agent.

## 2.0.2: kimiya 2.0.2's tables as `const` literals (2026-12-09)

The change moves the six vendored tables from writable globals to read-only string literals: a table's address is
now a literal's, and the four binary32 fast paths read `load64(T + off)` where they read `load64(&T + off)`. pramana
2.0.2's `log1p` adds a NaN branch's few instructions. Measured against 2.0.1's code on a shared host (load average
5–15). `cyrius bench` compiles and runs unpinned, and under that load its rounds disagreed by up to 30% on rows whose
code is untouched, so the bench binaries were built once (`tests/jantu.bcyr` with the test stdlib) and run
alternately pinned to one core, three rounds each in rotating order, with a third build as a control: 2.0.1's tree
with only pramana 2.0.2's NaN branch added.

| Row (ns, median of 3 pinned rounds) | 2.0.1 | 2.0.1 + the NaN branch | 2.0.2 |
|---|---:|---:|---:|
| `math/expf (-0.075)` | 26 | 26 | 26 |
| `math/log1pf (25)` | 36 | 35 | 36 |
| `math/powf (70, 0.75)` | 92 | 90 | 91 |
| `math/sinf (0.75)` | 46 | 47 | 46 |
| `math/cosf (100)` | 45 | 47 | 45 |
| `stress/recover` | 93 | 92 | 95 |
| `memory/forget` | 56 | 55 | 56 |
| `circadian/activity_level` | 73 | 71 | 73 |
| `lifecycle/basal_metabolic_rate` | 105 | 100 | 102 |
| all 88 rows, the sum of medians | 1,300,990 | 1,290,557 | 1,310,189 |

No change in the code the release touches. Two short rows whose code it does not touch moved in a second pinned
series of four alternations: `landscape/group_dilution` 24 → 27–28 ns and `bridge/precipitation_to_shelter_urgency`
8–9 → 10 ns. Neither reads a table or calls a vendored function, and the control build, whose only change is in a NaN
branch they never run, moved `group_dilution` past 10% as well: it is code placement. The unpinned `cyrius bench`
rounds showed `memory/forget` at 57 → 69 ns and `pack/food_share` at 16 → 21; pinned, both are 2.0.1's (55–56 and 16).
Every result is 2.0.1's but a signaling NaN in the binary64 primitives (port-parity.md §43). On aarch64 a program on
the bundle has 936 B more `.text` (1,206,624 B against 1,205,688); not timed, since qemu's timings say nothing about
hardware.

## 2.1.0: the f64 tier (M8, 2026-12-11)

The 56 twins in both tiers: `tests/jantu.bcyr` and its generated twin `tests/f64/jantu.bcyr` (each name ending in
" (f64)"), the same bodies at binary64. Three rounds, pinned to core 5, at a load average of 1.8–2.0; each cell is the
median of the rounds' averages (`scripts/bench_record.py`). The f32 tier's code is 2.0.2's, so its column moves only
within the host's noise. The f64 tier costs about the same where a body is scalar arithmetic and clamps; the two
slice bodies (`social/group_cohesion_100`, `swarm/path_selection_probability`) take 1.6–1.7 times as long; and a body
that calls a transcendental costs more: the binary32 primitives have fast paths of their own (P12–P15), while the f64 tier calls the
vendored binary64 primitives (kimiya, pramana) directly, so `lifecycle` (`pow`), `circadian` (`cos`), `migration`,
`mating` and `landscape` (`ln_1p`) run 1.3–2.4 times the f32 tier's time. soorat's grid holds twice the bytes.

| Bench | Rust 1.2.0 | Cyrius, f32 tier | Cyrius / Rust | Cyrius, f64 tier |
|---|---:|---:|---:|---:|
| `instinct/drive_level_new` | 0 ns | 12 ns | — | 12 ns |
| `instinct/update_priority` | 1 ns | 9 ns | 9.0× | 9 ns |
| `instinct/dominant_instinct_9` | 4 ns | 43 ns | 10.8× | 44 ns |
| `select_threat_response` | 2 ns | 23 ns | 11.5× | 21 ns |
| `lifecycle/basal_metabolic_rate` | 5 ns | 96 ns | 19.2× | 151 ns |
| `lifecycle/estimated_lifespan` | 5 ns | 95 ns | 19.0× | 152 ns |
| `lifecycle/heart_rate_bpm` | 5 ns | 95 ns | 19.0× | 152 ns |
| `pack/hunt_success_probability` | 5 ns | 67 ns | 13.4× | 72 ns |
| `pack/food_share` | 1 ns | 20 ns | 20.0× | 15 ns |
| `pack/food_share_10000` | 1 ns | 20 ns | 20.0× | 15 ns |
| `social/hierarchy_contest` | 1 ns | 6 ns | 6.0× | 6 ns |
| `social/group_cohesion_100` | 40 ns | 269 ns | 6.7× | 469 ns |
| `swarm/path_selection_probability` | 3 ns | 17 ns | 5.7× | 27 ns |
| `swarm/quorum_reached` | 1 ns | 20 ns | 20.0× | 18 ns |
| `territorial_response` | 1 ns | 14 ns | 14.0× | 14 ns |
| `habituation/expose` | 5 ns | 25 ns | 5.0× | 25 ns |
| `habituation/decay` | 5 ns | 63 ns | 12.6× | 101 ns |
| `habituation/response_multiplier` | 0 ns | 5 ns | — | 5 ns |
| `circadian/activity_level` | 2 ns | 68 ns | 34.0× | 100 ns |
| `circadian/drive_modifier` | 5 ns | 71 ns | 14.2× | 107 ns |
| `circadian/zeitgeber_correction` | 2 ns | 17 ns | 8.5× | 17 ns |
| `contagion/emotional_influence` | 2 ns | 25 ns | 12.5× | 25 ns |
| `contagion/aggregate_pressure_20` | 26 ns | 110 ns | 4.2× | 107 ns |
| `migration/migratory_urge_obligate` | 6 ns | 71 ns | 11.8× | 114 ns |
| `migration/migration_energy_cost` | 6 ns | 107 ns | 17.8× | 154 ns |
| `mating/attractiveness` | 1 ns | 15 ns | 15.0× | 14 ns |
| `mating/mate_acceptance` | 9 ns | 84 ns | 9.3× | 138 ns |
| `mating/display_cost` | 1 ns | 20 ns | 20.0× | 19 ns |
| `mating/selection_pressure` | 4 ns | 41 ns | 10.2× | 97 ns |
| `coevolution/trait_pressure` | 1 ns | 23 ns | 23.0× | 24 ns |
| `coevolution/functional_response_type2` | 1 ns | 14 ns | 14.0× | 15 ns |
| `stress/apply_stressor` | 3 ns | 27 ns | 9.0× | 26 ns |
| `stress/recover` | 20 ns | 89 ns | 4.5× | 127 ns |
| `stress/stress_drive_modifier` | 2 ns | 10 ns | 5.0× | 11 ns |
| `memory/reinforce` | 5 ns | 20 ns | 4.0× | 20 ns |
| `memory/forget` | 3 ns | 67 ns | 22.3× | 76 ns |
| `memory/social_recognition` | 5 ns | 90 ns | 18.0× | 114 ns |
| `signals/signal_range` | 1 ns | 9 ns | 9.0× | 8 ns |
| `signals/detection_probability` | 6 ns | 71 ns | 11.8× | 91 ns |
| `genetics/crossover` | 4 ns | 146 ns | 36.5× | 159 ns |
| `genetics/genome_fitness` | 5 ns | 115 ns | 23.0× | 149 ns |
| `foraging/should_pursue` | 0 ns | 7 ns | — | 7 ns |
| `foraging/giving_up_density` | 1 ns | 15 ns | 15.0× | 15 ns |
| `foraging/vigilance_fraction` | 2 ns | 38 ns | 19.0× | 32 ns |
| `gametheory/hawk_dove_ess` | 1 ns | 11 ns | 11.0× | 11 ns |
| `gametheory/war_of_attrition_duration` | 1 ns | 18 ns | 18.0× | 18 ns |
| `gametheory/producer_payoff` | 2 ns | 32 ns | 16.0× | 32 ns |
| `kin/hamiltons_rule` | 0 ns | 6 ns | — | 6 ns |
| `kin/should_alarm_call` | 1 ns | 25 ns | 25.0× | 25 ns |
| `landscape/perceived_risk` | 6 ns | 65 ns | 10.8× | 123 ns |
| `landscape/fear_foraging_efficiency` | 1 ns | 21 ns | 21.0× | 21 ns |
| `landscape/group_dilution` | 4 ns | 28 ns | 7.0× | 24 ns |
| `bridge/temperature_to_activity_scale` | 3 ns | 45 ns | 15.0× | 58 ns |
| `bridge/precipitation_to_shelter_urgency` | 0 ns | 8 ns | — | 9 ns |
| `bridge/locomotion_to_footstep_params` | 1 ns | 13 ns | 13.0× | 13 ns |
| `soorat/swarm_field_1000_agents_64x64` | 7066 ns | 108.83 µs | 15.4× | 166.50 µs |

The binary32 primitives' own benches (`math/expf` … `math/cosf`, with their exact paths alone) moved to
`tests/crf32.bcyr` at 2.1.0, unchanged: the exact paths have no f64 counterpart.

## 2.2.0: cyrius 6.7.24 and the stdlib's own functions (2026-12-24)

2.1.0 built by cyrius 6.7.18 against 2.2.0 built by 6.7.24: each side's bench programs built once and run alternately,
pinned to core 5. Each cell is the median of the rounds' averages (nine rounds of `tests/crf32.bcyr`, seven of the other
two). The host was busy, at a load average of about 30, so the times are not comparable with the tables above; the two
columns are, since each round ran both. Both the compiler and the library changed. A good part of the gain is the
compiler's: 6.7.23 keeps scalar float code in registers, and the binary32 fast paths, whose arithmetic did not change,
gain as much as the rest.

**The binary32 primitives** (`tests/crf32.bcyr`). "Alone" is the correctly rounded function the fast path falls back to:
the vendored one in 2.1.0, ganita's in 2.2.0.

| Row | 2.1.0 | 2.2.0 | ganita's, alone (2.2.0) | alone / fast path |
|---|---:|---:|---:|---:|
| `math/expf (-0.075)` | 55 ns | 29 ns | 72 ns | 2.5× |
| `math/expf, saturating to +0 (-120)` | 17 ns | 9 ns | — | — |
| `math/log1pf (25)` | 70 ns | 50 ns | 125 ns | 2.5× |
| `math/log1pf (0.003)` | 56 ns | 33 ns | — | — |
| `math/powf (70, 0.75)` | 170 ns | 101 ns | 177 ns | 1.8× |
| `math/sinf (0.75)` | 92 ns | 48 ns | — | — |
| `math/sinf (100)` | 89 ns | 48 ns | 120 ns | 2.5× |
| `math/cosf (0.75)` | 89 ns | 50 ns | — | — |
| `math/cosf (100)` | 85 ns | 50 ns | 129 ns | 2.6× |

So the fast paths stay: without them these functions would take 1.8 to 2.6 times as long.

**Text and JSON**, where the library's own code changed most (`lib/float_text.cyr` for the vendored printer, one parse
for the pre-pass and its second look at the text, the stdlib's faster category lookup). The f64 tier's rows are named
`f64` where these say `f32`:

| Row | f32 tier, 2.1.0 | 2.2.0 | f64 tier, 2.1.0 | 2.2.0 |
|---|---:|---:|---:|---:|
| `error/str_debug (11 chars, 4 non-ASCII)` | 8.38 µs | 1.00 µs | 8.52 µs | 1.02 µs |
| `json/f32 write (0.12345679)` | 3.42 µs | 1.38 µs | 4.28 µs | 1.51 µs |
| `json/f32 read ("0.1")` | 1.09 µs | 518 ns | 1.00 µs | 389 ns |
| `json/f32 read, a midpoint ("1.0000000596046448")` | 3.63 µs | 2.38 µs | 2.27 µs | 818 ns |
| `json/struct read (an Instinct, 3 fields)` | 6.29 µs | 2.78 µs | 6.25 µs | 2.62 µs |
| `json/JantuError from_json` | 3.11 µs | 1.11 µs | 3.21 µs | 1.09 µs |
| `debug/f32 (0.1)` | 735 ns | 470 ns | 893 ns | 444 ns |
| `soorat/agent_field_100_json_roundtrip` | 2.47 ms | 1.20 ms | 2.60 ms | 1.11 ms |

**The modules**, some of the 56 twins:

| Row | f32 tier, 2.1.0 | 2.2.0 | f64 tier, 2.1.0 | 2.2.0 |
|---|---:|---:|---:|---:|
| `instinct/drive_level_new` | 31 ns | 16 ns | 30 ns | 15 ns |
| `stress/apply_stressor` | 60 ns | 32 ns | 64 ns | 33 ns |
| `stress/recover` | 166 ns | 97 ns | 250 ns | 164 ns |
| `habituation/expose` | 58 ns | 29 ns | 63 ns | 28 ns |
| `social/group_cohesion_100` | 556 ns | 362 ns | 979 ns | 465 ns |
| `lifecycle/basal_metabolic_rate` | 181 ns | 109 ns | 299 ns | 178 ns |
| `circadian/activity_level` | 122 ns | 76 ns | 213 ns | 141 ns |
| `migration/migration_energy_cost` | 188 ns | 114 ns | 311 ns | 171 ns |
| `genetics/crossover` | 324 ns | 205 ns | 356 ns | 201 ns |
| `landscape/perceived_risk` | 125 ns | 78 ns | 242 ns | 157 ns |
| `soorat/swarm_field_1000_agents_64x64` | 226 µs | 103 µs | 332 µs | 153 µs |

Over the 72 rows of the f32 tier's file and the 72 of the f64 tier's, 2.2.0 takes 0.57 and 0.56 of 2.1.0's time
(geometric means). No row is slower.

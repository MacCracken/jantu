# P(-1) audit for 2.0.1

The hardening pass on 2.0.0 (CLAUDE.md's P(-1) process), released as 2.0.1. M8, the f64 tier, follows as 2.1.0. This
file is the audit's ledger: what was checked, every finding with its evidence, the repair plan by part, and each
finding's outcome as the parts land.

## Method (part 1, 2026-12-03)

- **Intent read first:** the roadmap, the port plan, the CHANGELOG and the issues folder.
- **Sweep and baseline:** nothing changed after the 2.0.0 commit (`d6fb1c1`, tag `2.0.0`). Its gate run (exit 0, 654
  s: the corpus of 177,169 rows on four targets, coverage 596 of 599) is the sweep. Its three pinned `cyrius bench`
  rounds (`docs/benchmarks-rust-v-cyrius.md`, M7) are the baseline.
- **Deep review:** four independent reads of `src/`, each against the Rust spec and CLAUDE.md's rules, each confirming
  what it could with a probe program:
  - the text layer: `json`, `error`, `debug`, `logging`;
  - the math layer: `crf32`, `mathx`;
  - soorat, the only code that allocates;
  - the 22 behaviour modules.

  The tooling, CI and docs were reviewed by hand. The probes are kept outside the repo; each finding below quotes its
  output.
- **Extra fuzzing:**
  - a copy of the harness, run once over 1,000,000 inputs with a new seed under `--poison --bounds`;
  - the harness as committed, under `--poison=ab` (two poison fills, and both runs must agree).

  Both passed.
- **Upstream:** Cyrius is still at 6.7.18, and every upstream request (L1–L13) is still open, so no stand-in can be
  retired. kimiya and pramana are at their vendored tags. selah 1.0.2 leaves `src/fmtf.cyr` unchanged.

## Findings

Categories:
- **bug**: wrong behaviour reachable through the public API;
- **hardening**: robustness against hostile or extreme input, or a latent defect;
- **divergence**: differs from what the spec or the ADRs say;
- **perf**: bit-identical speed;
- **doc**, **rule**, **tooling**.

| ID | Where | Category | Finding | Evidence | Part |
|---|---|---|---|---|---|
| S1 | `src/soorat.cyr` every `_push` | **bug** (memory safety) | A push reserves before it reads its argument. If the argument is an element of the same container and the push grows the block, it reads freed memory. Two elements then own one text block, which is freed twice; with a block over 4 KiB the read faults | probes: `push(&f, at(&f, 0))` at len = cap gives "two elements own one state block" and the freelist hands a live block out again; 128 agents exit 139; graph and map the same | 2 |
| S2 | soorat's 8 owning types | **bug** (a Rust item not ported) | 1.2.0 derives `Clone` on all nine soorat types, and the port has no `_clone`. Plain assignment aliases the blocks, and dropping both copies is a double free. The migration guide says assignment is Rust's `Clone`, which holds only for plain records. `surface_parity.py` does not count derives, so this passed "everything ports" | probe: `var q: JntMigrationPath = p;` then two drops: one label block, handed out again | 2 |
| S3 | `src/soorat.cyr` `_reserve` (4 places) | hardening | `len + n` wraps for n near 2⁶³, and the reserve answers Ok without making room (Rust panics "capacity overflow") | probe: `reserve(i64::MAX)` Ok with cap 4; `reserve(2⁶²)` correctly OOM | 2 |
| S4 | `src/soorat_shared.cyr` `_jnt_soorat_text` | hardening | Texts have no length cap; under poison mode the stdlib's `fl_alloc` wraps `size + overhead` and writes a redzone at a wild address | probe: `fl_alloc(2⁶³−16)` is 0 plain, exits 139 poisoned | 2 |
| S5 | soorat readers (6 sites) | hardening (latent) | Push results are dropped unread. Safe today, since each reader reserves first, but a future failure would leak a text and answer success | reading | 2 |
| S6 | soorat docs | doc | `_new` and the readers overwrite `*out` without freeing it (documented only for `from_agents`); the header says every structure uses `fl_calloc`; reserve and push need their preconditions | reading | 2 |
| S7 | `jnt_swarm_field_from_agents` | perf | `_jnt_put` takes three parameters, past `#inline`'s limit, so five writes per agent are calls. A two-parameter inlined store takes the bench from 126.4 to 112.5 µs, bit-identical | probe, 3 pinned rounds; buffers byte-identical | 4 |
| J1 | `src/json.cyr` `_jnt_jr_num_text` | hardening (time) | An f64 that is exactly a binary32 midpoint sends the f32 reader back to the number's text, found by walking the tree and rescanning the text from byte 0, so a document of such numbers reads in quadratic time. Documents 1.x writes never contain one; a hostile one can | probe: 8,000 × `16777217.0` read in 2.4 s against 4 ms for `16777216.0`; 16,000 × `1.0000000596046448` in 15.2 s | 3 |
| J2 | `_jnt_jr_nums`, `_jnt64_jr_nums` | hardening (latent) | A count of −1 matches a non-array (`_jnt_jr_len` answers −1) and reads nothing; every caller passes a literal today | reading | 3 |
| J3 | `jnt_log_try_init` | hardening (threads) | The installed flag is a plain load and store: two first calls on two threads can both answer Ok. Rust's `set_global_default` is a compare-and-swap | reading | 3 |
| J4 | `jnt_error_eq`, soorat's text `_eq` | divergence | Texts compare byte for byte, while every writer reads them as `String::from_utf8_lossy` does (ADR 002 rows 2 and 6). Three texts that all write `"x�"` compare unequal | probe: identical JSON, `eq` 0 | 3 |
| J5 | `jnt_log_try_init` through the stdlib's `getenv` | doc | The first read of `JANTU_LOG` reads `/proc/self/environ` and keeps a 16 KiB environment cache on the heap for the process's life. SECURITY.md says no file I/O, and CLAUDE.md no allocation outside soorat | probe: `alloc_used()` +16,392 bytes | 3 |
| J6, J7 | `src/json.cyr` arena comment; `_jnt_log_install` comment | doc | The arena's last attempt is 192× the text plus 32 KiB, not "up to 128×"; "so OFF or ERROR hides it" can never happen | reading | 3 |
| X1 | `src/mathx.cyr` `_jnt_of_int` | hardening (latent) | `f32_from(f64_from(n))` rounds twice for \|n\| ≥ 2⁵³; Rust's `as f32` rounds once, and the f64 twin does. Every call site passes a value below 2⁵³ today | probe: 2⁵⁴ + 2³⁰ + 1 gives 0x5a800000; one rounding gives 0x5a800001 | 4 |
| X2 | `src/crf32.cyr` `_jnt_cr_expf` | perf | x ≤ −103.97208 always gives +0 and x ≥ 88.72284 always +inf, yet runs the full binary64 exp (72 and 57 ns). Two early-outs take them to 6–7 ns. Strong signals and long decays reach these ranges | probe: all 2,038,340,661 patterns in the two ranges compared, 0 differ | 4 |
| X3, X4 | `src/crf32.cyr` comments | doc | The fallback rate is about 1 in 10⁶ (P12 measured 9.1·10⁻⁷), not 4; `_jnt_f32_pick` gives ±inf past ±f32::MAX | probe P12; reading | 4 |
| X5 | `src/mathx.cyr` max/min; port-parity §0 | doc, ADR | Rust leaves `max`/`min` of equal zeros of different sign unspecified (and its lowerings differ by target); the port fixes the second operand. The comment says that is what rustc does | reading; cannot be run (ADR 001) | 4 |
| M1 | `jnt_instinct_update_priority` | perf | It fills all nine default weights on the stack to read one. A `match` on the type reading the generated global is 11.3 ns against 19.7, bit-identical | probe: 13,013 cases (types −1 to 10 × drives in 0.001 steps), 3 pinned rounds | 4 |
| M2 | `jnt_crossover` vs the tuple-returning functions | api, doc | `out` comes first in `crossover` (as in the constructors) and last in `target_to_direction`, `locomotion_to_footstep_params` and `aggregate_pressure`. Reordering would break 2.0.0; the convention is documented instead | reading | 4 |
| M3 | `jnt_aggregate_pressure` | rule | No `#must_use`, though Rust's is and an ignored answer leaves `*out` unfilled | probe: the attribute warns on a discarded result | 4 |
| M4 | `src/circadian.cyr`, `src/migration.cyr`; ADR 002 row 17 | doc, ADR | TAU and π are `f32_from(<decimal>)` inline, where row 17 says typed globals. The values are Rust's bits | probe: 0x40c90fdb, 0x40490fdb | 4 |
| M5 | comments in the f32 sources | rule (P11) | About 20 comments name `f32` (Rust type quotes, "the f32 tier", "returns the bits"), which gen_f64.py rewrites into falsehoods in `src/f64/` | reading | 4 |
| M6 | `for_type`, `signal_range`, `migratory_urge` | hardening | A variant out of range gives `0/0`, whose NaN sign differs by target (x86_64 0xffc00000, aarch64 0x7fc00000) | probe on both targets | 4 |
| T1 | `.github/workflows/ci.yml` | tooling | CI omits `bench_record.py --check`, `gen_f64.py --build`, the fuzz harness and the cleanliness check (fmt, lint, doc, vet), and does not count warnings | reading | 5 |
| T2 | `scripts/gates.sh` | tooling | Scaffolding `if [ -f … ]` branches SKIP a missing tool, where it should now fail; the fuzz step uses `--poison`, and `--poison=ab` (passing, 2× the time) also catches overreads | reading; `--poison=ab` run | 5 |
| D1 | `docs/development/roadmap.md` | doc | 2.0.0's D11 items are unchecked though shipped; no 2.0.1 entry | reading | 1 |
| D2 | `src/main.cyr` | doc | "The port's modules join the [lib] bundle as they land" | reading | 5 |
| D3 | `rust-old/` deletion (roadmap's 2.0.x) | decision | gen.py (76 reads through `rustsrc.py`), both ledgers, `bench_record.py`, `libm_model.py`, the probes and `tests/integration.tcyr` read `rust-old/`. Deleting it breaks the gates, and M8's f64 rows need the same models | grep | decision |

**No finding** in the 22 behaviour modules' transcriptions (operation order, clamps, comparisons, constants, NaN and
±0, sums, saturation), in the correctly rounded functions (9.8 million inputs against MPFR, 0 differ), in the JSON
writers and readers on hostile documents (nesting, truncation, NUL, huge exponents, every reader's refusals), or in
soorat's ownership on its documented paths. Every refusal frees what it took (10,000 rounds, plain and poisoned), and
the out-of-memory paths keep `*out` and leak no mapping. The suites and the parity corpus also pass in poison mode.

## Decisions

- **J4:** compare texts as the Strings they stand for. A lossy-decoding comparison in one shared helper serves
  `jnt_error_eq` and soorat's `_eq`. It changes an answer only for ill-formed text, which Rust cannot hold. This is the
  recommendation. The alternative is to keep byte equality and record it as an ADR 002 row.
- **D3:** keep `rust-old/` through 2.1.0. Then replace the tooling's reads with a committed extract (the constants,
  literals, enum and struct shapes, test and bench names it uses) before the maintainer deletes it. This is the
  recommendation; it is the maintainer's call.
- **M2:** document the out-pointer convention now and revisit it at the next major release.

## Repair plan

| Part | Scope | Proof |
|---|---|---|
| 1 | this audit; the roadmap's 2.0.1 and 2.1.0 entries (D1) | — |
| 2 | soorat: S1 (a push copies its argument first and moves out by index), S2 (`jnt_<type>_clone` for the eight owning types, the guide corrected, Clone counted by `surface_parity.py`), S3, S4, S5, S6 | probes as suites; clone rows; fuzz; poison runs |
| 3 | the text layer: J1 (a number-to-text index built once per document), J2, J3 (compare-and-swap), J4, J5, J6, J7 | the midpoint document in linear time; rows unchanged |
| 4 | math and modules: X1, X2, X3–X5, M1, M3–M6, S7, and M2's note | rows unchanged; post-review benchmarks |
| 5 | tooling, docs and the release: T1, T2, D2; CHANGELOG, `VERSION` 2.0.1, the final gate run | gates; CI |

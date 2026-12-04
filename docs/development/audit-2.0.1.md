# P(-1) audit for 2.0.1

The hardening pass on 2.0.0 (CLAUDE.md's P(-1) process), released as 2.0.1. Every finding is in jantu's own code;
"soorat" below always means jantu's `soorat` module, never the soorat repository. M8, the f64 tier, follows as 2.1.0. This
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
  - jantu's `soorat` module (`src/soorat.cyr`, the port of 1.2.0's `integration::soorat`: the data jantu hands the
    soorat renderer), the only code that allocates;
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
| 2 | jantu's `soorat` module (`src/soorat.cyr`): S1 (a push copies its argument first and moves out by index), S2 (`jnt_<type>_clone` for the eight owning types, the guide corrected, Clone counted by `surface_parity.py`), S3, S4, S5, S6 | probes as suites; clone rows; fuzz; poison runs |
| 3 | the text layer: J1 (a number-to-text index built once per document), J2, J3 (compare-and-swap), J4, J5, J6, J7 | the midpoint document in linear time; rows unchanged |
| 4 | math and modules: X1, X2, X3–X5, M1, M3–M6, S7, and M2's note | rows unchanged; post-review benchmarks |
| 5 | tooling, docs and the release: T1, T2, D2; CHANGELOG, `VERSION` 2.0.1, the final gate run | gates; CI |

## Outcomes

**Part 2 (2026-12-03), jantu's `soorat` module: S1–S6 fixed.**
- **S1:** a push whose argument lies inside the container copies that record before the container grows, and clears
  the text of the element at the argument's index (`_jnt_soorat_index`). This applies to AgentField, SocialGraph's
  nodes and edges, TerritoryMap and a path's waypoints. Any other argument takes 2.0.0's path, and the range test
  is written inline. Part 2 measured the cost at about 2% of a 1,000-agent build, on a loaded host. Part 3, on a quiet
  one, measured that form at 3% (4.7 ns a push). The aliased case therefore moved to a helper of its own, so an
  ordinary push is 2.0.0's code behind one range test: 152.7 µs against 152.0–152.6, within the noise.
- **S2:** `jnt_<type>_clone` is added for the eight owning types. The guides and ADR 002 row 6 say a record that owns
  blocks is never copied by assignment. `surface_parity.py` counts the eight `Clone` derives: soorat is 55 of 55, and
  2.0.0 would have shown 8 missing.
- **S3:** each reserve refuses a count past 2⁶² before it adds.
- **S4:** `_jnt_soorat_text` refuses a length past 2⁶².
- **S5:** the six readers check each push and release what they built.
- **S6:** the module header and the readers' docs say `*out` is overwritten without being dropped.

**Evidence:**
- **Tests:** `tests/soorat.tcyr` reaches 172 assertions in both tiers (from 123):
  - an aliased push into each container at full capacity, including a 128-agent field in a block of its own mapping;
  - the reserve and text limits;
  - each clone equal to its source, holding its own blocks, and outliving the source's drop;
  - 10,000 clone cycles with no arena growth.
- **Golden rows:** 65 `clone` rows (class A) over the codec rows' values, read after the source's drop: 65 ok. The 969
  earlier rows are an exact prefix of the new file, and the corpus is 177,234 rows.
- **Fuzz:** the harness clones every value it reads and pushes a clone's own first element. It passes under
  `--poison=ab`.
- **Probes:** the audit's probes now show one owner per text, and the large-block push survives.
- **Gates:** exit 0 in 683 s; coverage 612 of 615 functions. The first run failed `cyrius audit` on a generated f64
  line past 120 columns, which the gates' lint loop did not read; it now lints `src/f64/` and `tests/f64/` (part of T2, done early).

**Part 3 (2026-12-04), the text layer: J1–J7 fixed.**
- **J1:** for a rewritten text past 512 bytes, the first binary32-midpoint read builds a number index. It holds one
  entry per number node, the node's address and its token's, and is sorted by node: a heapsort guards the order
  bayan's arena already gives. Each lookup is then a binary search, and the index is freed at close. A short text
  keeps 2.0.0's scan, at most 57 midpoints in 512 bytes, which costs less than the index's block. So does a document
  whose index block can't be had, so the answer never changes.
- **J2:** both float-array readers refuse a negative count.
- **J3:** `jnt_log_try_init` takes its flag by `atomic_cas`.
- **J4:** `_jnt_lossy_eq` (src/error.cyr) compares texts as the Strings `from_utf8_lossy` makes of them, for
  `jnt_error_eq` and soorat's `_eq`. The model compares the same way.
- **J5:** SECURITY.md, ADR 002 row 13 and `jnt_log_try_init`'s doc record the environment read and its 16 KiB cache.
- **J6, J7:** the comments are corrected.

**Evidence:**
- **J1 timing:** the audit's probe reads 16,000 midpoints (304 KB) in 25 ms, against 15,222 ms. 8,000 `-16777217`
  read in 7 ms, against 2,616.
- **J1 tests:** `tests/json.tcyr` gains a group checking that the index and the scan find the same token for each of
  500 numbers among strings full of digits and escapes. It also checks the midpoints' rounding, the fallback's equal
  values, the heapsort on shuffled entries, a negative count's refusal, and 1,000 reads with no heap or arena growth.
  It has 151 assertions.
- **J3:** a scratch race released eight threads at once on the first `try_init`, over 300 rounds. 2.0.0's flag let
  more than one through in all 300; the compare-and-swap, in none. The race needs the stdlib's `thread`, which jantu
  does not depend on, so it stays a probe.
- **J4:** `tests/error.tcyr` reaches 115 assertions. 196 appended soorat rows compare four types over seven texts:
  `x\xff`, `x\xfe`, U+FFFD's bytes, `x\xff\xff`, `x`, and two cut sequences. 108 of the pairs are equal, and all 196
  rows pass. The earlier rows are an exact prefix, and the corpus is 177,430 rows.
- **Speed:** the bench's single-midpoint read is 1.451 µs against 2.0.0's 1.438. A short text keeps the scan; building
  an index for every text had cost 11%. The other JSON rows are unchanged.
- **Gates:** exit 0 in 671 s.
  - The first run failed on a comment past 120 columns in soorat's header, caught by part 2's lint loop.
  - Part 2's push was re-timed on a quiet host at 3%, and its aliased case moved into a helper: it is now within noise
    of 2.0.0 (S1 above).

**Part 4 (2026-12-04), math and modules: X1–X5, M1–M6 and S7 fixed.**
- **X1:** `_jnt_of_int` rounds once for any i64. Past 2⁵³ the magnitude keeps its top 32 bits with a sticky bit,
  which binary64 holds exactly, and narrows once; the shift is bounded at 32. A first version looped forever on
  i64::MIN, since a shift by 64 is taken as one by 0; the probe caught it.
- **X2:** `_jnt_cr_expf` returns +0 for x ≤ −103.97208 and +inf for x ≥ 88.72284 without the exact path. Correctly
  rounded exp is monotone, and MPFR gives 0 and +inf at the bounds and 2⁻¹⁴⁹ and 0x7F7FFF84 just inside them.
- **X3, X4:** crf32's fallback rate (about 1 in 10⁶, P12's count) and `_jnt_f32_pick`'s ±inf are corrected.
- **X5:** the max/min comments say Rust leaves (±0, ∓0) unspecified, and the port fixes the second operand. ADR 002
  row 19 records it, and port-parity §0 is amended.
- **M1:** `update_priority` reads its type's generated default weight in a `match`, no longer building all nine.
- **M2:** the out-pointer convention is recorded in ADR 002 row 3 and the migration guide: first for constructors,
  `_clone` and `jnt_crossover`, last for a returned tuple, array or `Option`.
- **M3:** `jnt_aggregate_pressure` is `#must_use`. The five suite call sites now bind or assert its answer.
- **M4:** ADR 002 row 17 describes π and τ as written in place: binary64 constants narrowed once to Rust's bits.
- **M5:** the 23 transformed sources' comments name no precision except "the f32 tier" and Cyrius code. Each header
  now says "scripts/gen_f64.py generates src/f64/X.cyr from src/X.cyr", true in both tiers, and the Rust type quotes
  read without a width.
- **M6:** the library's six `0/0` NaNs and `for_type`'s `w / w` are `_jnt_nan()`, Rust's `f32::NAN`, the same bits
  on every target, with `_jnt64_nan()` its twin.
- **S7:** `from_agents`' five stores go through `_jnt_put_at`, a two-parameter store that `#inline` takes.

**Evidence:**
- **X1:** a probe compared `_jnt_of_int` with an exact single rounding on 8,014 integers, i64's ends and exact ties
  included: 0 differ. 170 appended math rows (`f32::from_int` and `f64::from_int` past 2⁵³, MPFR's one rounding of
  each integer's decimal text) pass. The corpus is 177,600 rows, the earlier math rows an exact prefix.
- **M6:** the instinct, migration, signals and soorat suites check `_jnt_nan()`'s bits in both tiers.
- **Speed:** an interleaved, pinned probe of 2.0.0's code against 2.0.1's, on a host at load 6–7, gave these ratios:
  `update_priority` 2.1× faster; `expf(−120)` 6.9× faster (131.6 → 19.1 ns a probe call). A new bench row,
  `math/expf, saturating to +0`, tracks the early-out. `from_agents` against 2.0.0's (the last commit's, renamed)
  took 109.0 µs against 125.2 (−13%), its buffers byte-identical. The whole AgentField build-and-drop against
  2.0.0's (the tag's) took 155.2–155.8 µs against 151.1–151.7 (+2.7%), the cost of S1, S3 and S4's guards.
  `docs/benchmarks-rust-v-cyrius.md` has the table.
- **Gates:** exit 0 in 829 s; the corpus is 177,600 rows on four targets.

**Part 5 (2026-12-04), tooling and the release: T1, T2 and D2 fixed, D1 and D3 settled. Every finding is closed.**
- **T1:** CI runs the cleanliness check, through `scripts/cleanliness.sh`, which the gates also call: fmt, lint and doc
  on every file, the generated f64 tier included. It also runs `cyrius vet`, `gen_f64.py --build`,
  `bench_record.py --check` and the fuzz harness under `--poison=ab`, and counts warnings on both `cyrius test` runs.
  The test step was checked locally under `bash -e`, as GitHub runs it.
- **T2:** the gates run every step unconditionally, so a missing tool now fails its step where 2.0.0 reported SKIP.
  They fuzz under `--poison=ab`, and since part 2 they lint the generated tier.
- **D1:** the roadmap's 2.0.0 items are checked, and its 2.0.1 and 2.1.0 entries are written (part 1).
- **D2:** `src/main.cyr`'s comment is fixed.
- **D3:** `rust-old/` stays through 2.1.0. The roadmap's "after 2.1.0" item moves the tooling's reads to a committed
  extract before the maintainer deletes it.
- **Not taken:**
  - **T3:** selah 1.0.2 leaves `src/fmtf.cyr` byte for byte as 1.0.1, so the vendored pin stays where it is.
  - **"Returns the bits."** This phrase in f32 doc comments survives into the f64 tier, where a typed f64 is
    returned. It is still true there, since a float value is its bits, so it was left.
- **Final gates:** exit 0 in 660 s at 2.0.1, no step skipped. The corpus is 177,600 rows on ELF, `--bounds`, PE and
  aarch64, coverage is 612 of 615 functions, and the fuzz runs under `--poison=ab`.

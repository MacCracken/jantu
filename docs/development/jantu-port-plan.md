# jantu Rust → Cyrius port plan

> **Plan of record** for porting jantu to Cyrius. The maintainer decided D1 and accepted D2–D14 (§0.2) on
> 2026-12-02, and [ADR 001](../adr/001-cyrius-port-rust-spec-accuracy-reference.md) records them. Rust **1.2.0** (tag `1.2.0`, `035b1d6`) is the final Rust release. **Everything ports**:
> every module, feature, test, doc example, benchmark and example.
>
> **Two references, two jobs.**
> - **Functionality** comes from Rust 1.2.0 in `rust-old/`, read as text: which functions, types, constants,
>   defaults, guards, check orders and tests exist. It is the functional spec.
> - **Correct values** come from accuracy: each golden value is the spec's formula evaluated with correctly rounded
>   primitives, from MPFR through Python. No golden value is "what Rust printed".
>
> **Two precisions, f32 first** (the maintainer, 2026-12-02: "support both but lean into matching rust for time
> being"). **2.0.0 is the f32 tier**: the same types as 1.2.0, with every operation and every transcendental correctly
> rounded to binary32. **2.1.0 adds the f64 tier** (`jnt64_*`), generated from the same source, for consumers that
> want binary64 (§0.3).
>
> **No Rust anywhere in the tooling, from day one.** Nothing compiles, runs or links the Rust crate, and no oracle is
> written in Rust. Every generator, model, ledger and probe reference is Python (stdlib plus MPFR through ctypes).
> rasayan ([ADR 0005](../../../rasayan/docs/adr/0005-accuracy-is-the-reference.md)) and pramana
> ([ADR 010](../../../pramana/docs/decisions/010-python-proof-rust-tooling-removed.md)) reached this end state partway
> through their ports, after building and then retiring a Rust oracle. mastishk
> ([plan](../../../mastishk/docs/development/mastishk-port-plan.md), accepted 2026-12-02) starts there, and so does
> jantu.
>
> **Status:** planned and accepted 2026-12-02 (D1–D14, ADR 001). The first draft chose f64 alone on mistaken claims
> about Cyrius's `f32`; §0.3 records the corrected facts. The plan is done: M0 to M7 shipped as 2.0.0 and M8 as 2.1.0
> (§13). Its text describes Cyrius as it was at 6.7.18. Since 2.2.0 (cyrius 6.7.24) most of what it calls a gap is
> closed, and the stand-ins it plans are gone: §10's table says which, and [`CLAUDE.md`](../../CLAUDE.md) has the rules
> that hold now.

| Thing | Value | Source |
|---|---|---|
| Rust source (spec) | jantu **1.2.0** (`035b1d6`, tagged): **1,722** library code lines (no tests, comments or blanks) in 28 files; **118** public functions and methods; 28 public structs and 25 public enums (24 unit-only; `JantuError` carries a `String`); **53** serde types, which is every public type; 9 public constants. Features: `std`, `logging`, `soorat-compat`, and `personality` (a deprecated no-op) | `Cargo.toml`, `src/`, counts in §4.1 |
| Rust health, 2026-12-01 (rustc 1.100) | 252 unit, 6 integration and **105 doc tests** with all features (236 + 6 + 103 without); `fmt --check`, clippy `-D warnings` (both feature sets), rustdoc `-D warnings`, `cargo audit` (90 crates) and `cargo deny` clean; builds for `thumbv7em-none-eabihf` and `wasm32-unknown-unknown` | the 1.2.0 release run |
| Correctness baseline | **1.2.0** P(-1) audit: a genuine `no_std` build, bounded `SwarmField` allocation, `migratory_urge`'s two peaks a year, `zeitgeber_correction`'s full wrap, NaN-total clamped newtypes with validating deserialization, the O(1) `food_share`, NaN and negative-input guards in six functions | `CHANGELOG.md` 1.2.0 |
| Rust's math | **f32 throughout.** Every transcendental goes through the private `src/math.rs`: platform intrinsics (glibc's `expf`, `log1pf`, `sinf`, `cosf`, `powf`) with `std`, the `libm` crate without, so 1.2.0's bits depend on the feature set and the host. `exp` at **10** sites (memory 3, stress 2, habituation 2, pack, signals, bridge), `ln_1p` 3 (mating 2, landscape), `cos` 3 (circadian), `sin` 1 (migration), `powf` 2 (lifecycle, migration), `sqrt` 3 (bridge, foraging, landscape), `ceil` 1 (soorat). Also `clamp` / `max` / `min` at **116** sites (97 / 17 / 2) plus 4 NaN-sanitising `clamp01`, `is_finite` 4, `is_nan` 2, one float `%` (circadian), `as f32` 14, `as usize` 2, `TAU` and `PI` 2 each, float `.sum()` 4, `max_by` + `partial_cmp` 3. No `mul_add`, `powi`, `exp_m1` or `f32::EPSILON` | `grep` of non-test `src/` |
| Rust benchmark record | 56 criterion benches, recorded 2026-12-01T21:09:23Z on the 1.2.0 code (`bench-history.csv`). Most run 0–9 ns; `stress/recover` 20 ns, `contagion/aggregate_pressure_20` 26 ns, `social/group_cohesion_100` 40 ns, `soorat/swarm_field_1000_agents_64x64` 7.07 µs | `bench-history.csv` |
| Cyrius toolchain | **6.7.18** (installed; `~/.cyrius/current`) | `cyrius/VERSION` |
| Cyrius libraries | stdlib: math, alloc, freelist, vec, result, tagged, str, fmt, io, **bayan** (JSON), **sakshi** + log. Vendored: correctly rounded `exp` / `pow` / `sin` / `cos` (kimiya 2.0.1's, as pramana and soorat vendor them; 2.0.2's from jantu 2.0.2) and `log1p` (pramana 2.0.1's `crmath_ext.cyr`), narrowed to binary32 by soorat's `crf32.cyr` method; NaN-semantic `min` / `max` / `clamp` (rasayan's `mathx.cyr`, and soorat's f32 helpers); the shortest-digit f32 and f64 printer (`fmtf.cyr`, pravash's and selah's) | sibling `cyrius.cyml` files |
| Dependents | **bhava 2.0.0** (Rust): optional `instinct` feature → `jantu = "1"`, `default-features = false`. `src/compat.rs` uses `ThreatResponse`, `StressState`, `Instinct` / `InstinctType` / `DriveLevel` / `dominant_instinct`, `HierarchyPosition`, `Signal` and its two enums, `MemoryTrace` / `MemoryType`, `StimulusResponse` / `HabituationParams`, `BehavioralGenome` / `HeritableTrait`, `CircadianClock` / `ActivityPattern`, `EmotionalState` and `territorial_response`. crates.io lists **bhava and kiran** as reverse dependencies (checked 2026-12-02); kiran and joshua have no local repo. soorat (Cyrius port in progress) takes no jantu type: jantu's `soorat-compat` structures stand alone. The zugot recipe (`marketplace/jantu.cyml`) still names 1.1.0. **No Cyrius consumer yet** (2026-12-02). Since 2026-12-08 bhava's Cyrius port (3.x, a port of bhava 2.1.0) pins jantu 2.0.1 under its `instinct` feature (`state.md`, Consumers) | `~/Repos/*/Cargo.toml`, `cyrius.cyml` |
| Upstream it depends on | **None.** 1.2.0 removed the unused `bhava`, `hisab` and `tracing`. `bridge` converts plain values from raasta, vanaspati, badal and garjan (garjan is already Cyrius) without depending on them | `Cargo.toml` |
| Target | jantu **2.0.0** (f32 tier), then **2.1.0** (f64 tier), Cyrius | this document |

---

## 0. Decisions

### 0.1 Already decided (maintainer, 2026-12-02), or carried from the sibling ports

- **jantu ports to Cyrius like the other AGNOS libraries.** Rust 1.2.0 is the last Rust release.
- **Rust is the functional spec, and accuracy is the reference** (the maintainer: "rust is the functionality parity
  while we want accuracy"). `rust-old/` is read as text and never compiled, run, linked or edited; the maintainer
  deletes it after 2.0. Golden values come from correctly rounded evaluation (MPFR), never from Rust output.
- **No Rust in the tooling** (the maintainer: the oracles are "not in rust … we do not want to make it an additional
  dependency"). The tooling is Python: stdlib plus MPFR (`libmpfr.so.6`) through ctypes, as rasayan's and mastishk's
  `scripts/oracle/`. No Python packages, no `Cargo.lock` to track and no Rust toolchain to pin.
- **Both precisions, f32 first** (D1, §0.3).
- **Everything ports.** A Rust feature leaves the 2.0 scope only for a reason written against the language review
  (§1.2): a capability 6.7.18 lacks, a measured cost, or nothing to test against.
- **The spec is frozen.** Where 1.2.0 is wrong, the port does it right and an ADR 002 row records the divergence
  (rasayan P2). No Rust 2.0; API changes land in the Cyrius API only.
- **Correctly rounded primitives** at each tier's precision, the same bits on x86_64 ELF, x86_64 PE and aarch64.
- **The range-edge sweep happens inside each milestone**, not as a library-wide audit afterwards (rasayan P3).
- **Upstream requests never block the port.** Each gap gets a local stand-in marked `UPSTREAM(Ln)`, a row in the
  conversion ledger (§10) and a drafted issue in `docs/development/issues/`.
- **Performance is measured, not gated.** Every criterion bench gets a Cyrius twin. The Rust column is 1.2.0's
  recorded run, because nothing re-runs Rust.
- **Three targets at every milestone**, one at a time: x86_64 ELF, x86_64 PE (wine) and aarch64 (qemu).
- **The maintainer does all git.** Each verified milestone part ends with a summary and a request to commit.

### 0.2 Accepted 2026-12-02 (D1 by the maintainer's decision, D2–D14: "Accept D2–D14"; ADR 001)

| # | Question | Decision | Not chosen |
|---|---|---|---|
| D1 | **Precision.** 1.2.0 is f32 everywhere, and Cyrius 6.7.18 supports both f32 and f64 (§0.3) | **Decided (maintainer, 2026-12-02): both, f32 first.** 2.0.0 ships the f32 tier, with the same types as 1.2.0 and every operation and transcendental correctly rounded to binary32. 2.1.0 adds the f64 tier, generated from the f32 source by `scripts/gen_f64.py` (§0.3) | f32 only: keeps 1.2.0's stalls (§3.2) with no way out. f64 only (mastishk's D1): changes every type |
| D2 | **The golden corpus in git** | **Generated, not committed** (pramana ADR 010). CI and local runs write `tests/golden/` (both tiers) with `gen.py` before `cyrius test`; `scripts/oracle/digests.txt` (one sha256 per file) is committed. With MPFR as the only reference, no host libm enters a value, so the digests are the same on every host | Commit the corpus (rasayan: 44 MB in git, plus a copy per regeneration) |
| D3 | **How many independent models** | **Two implementations plus the tests**: the Python model in `gen.py` (one model, a precision switch), written from the Rust text before the Cyrius module, and the Cyrius port. On top: every Rust test ported, **including the 105 doc examples**, the reference scenarios (§6.2) and `mpfr_ref.py --check`, which re-evaluates every class C and T row's primitives. A misreading both models share would pass; the ported tests are the guard, and jantu has one per public function on top of its unit tests | A third full model (`validate.py`, as rasayan's pre-M6 modules): roughly doubles the Python work |
| D4 | **Names.** Cyrius has one global namespace, and the last duplicate definition wins | f32 tier: `jnt_*` functions, `Jnt*` structs, `_jnt_*` private helpers, `JNT_*` float constants; methods are `jnt_<type>_<method>(p, …)`. f64 tier: `jnt64_*`, `Jnt64*`, `_jnt64_*`, `JNT64_*`. Precision-free names, meaning enum members, error codes and integer constants, are `JNT_*` and shared by both. **`jnt_`, `jnt64_`, `Jnt*`, `Jnt64*`, `JNT_` and `JNT64_` are unused** in every `*.cyr` under `~/Repos` (checked 2026-12-02; `jnt` appears in drishti only as a local variable) | `jt_`: used in cyrius's TypeScript frontend and the agnos kernel's `gpu.cyr`, and `Jt*` in 22 files. An `_f64` suffix on every name |
| D5 | **Bundles and features** | `[lib]` (2.0.0): the shared modules plus the f32 tier, `soorat` included, with `dce = true` so a consumer that never calls the soorat builders carries none of that code. `[lib.f64]` (2.1.0): the shared modules plus the f64 tier. `[lib.dual]` (2.1.0): the shared modules once, both tiers. `std` has no Cyrius counterpart; `personality` is not carried (§4.4) | A `[lib.soorat]` profile per tier: four profiles where DCE gives the same opt-out |
| D6 | **JSON** (53 serde types) | **Hand codecs** (rasayan P7, pramana D5, mastishk D6): readers on bayan's value tree with serde's derive semantics, writers on `str_builder` with the vendored `fmtf.cyr`. The **f32 tier writes serde_json's f32 text** (the shortest f32 digits), **byte-identical to 1.2.0 both ways**. The f64 tier writes f64 text. Readers take any number text, as the nearest binary32 or binary64. Reading through f64 and then narrowing rounds twice, but only an exact f32 midpoint can come out wrong, so every value serde_json writes reads back exactly (I/2026-11-12-no-f32-decimal-parse). Unit enums are their variant names, and `JantuError` is externally tagged (`{"InvalidDrive":"…"}`). `DriveLevel` and `HierarchyPosition` stay bare numbers and **clamp on read**, as 1.2.0's validating deserializers do | `#derive(Serialize)`: no validation hook, f32 written widened, and open High-severity decoder bugs (§1.2) |
| D7 | **Errors** | `JNT_ERR_*` codes, append-only and shared by both tiers: the four `JantuError` variants, then `JNT_ERR_OUT_OF_MEMORY` (the soorat grids), `JNT_ERR_DESERIALIZE` and `JNT_ERR_BUFFER_TOO_SMALL`. `jnt_error_name` / `jnt_error_message`. No 1.2.0 function returns `JantuError` (only the deserializers and `logging::try_init` return a `Result`), so the codes mostly serve the readers, buffers and allocation | A "last error detail" string (no sibling precedent) |
| D8 | **Memory.** Outside `integration::soorat`, jantu allocates nothing: its structs are plain data, and its collections arrive as borrowed slices (`&[f32]`, `&[Instinct]`, `&[(f32, EmotionalState)]`, `&[f32; 5]`). `soorat` owns `Vec`s and `String`s, and `SwarmField::from_agents` allocates a grid of up to `MAX_CELLS` = 2048² cells | Plain structs pass by pointer. Slices become (pointer, count) over strided arrays; tuple slices become arrays of a small `Jnt*` record. **No allocation in any non-soorat function.** The soorat structures are freelist-owned with `jnt_<type>_drop`, built into caller storage, and grid allocation is fallible (`JNT_ERR_OUT_OF_MEMORY`, never an abort). A full grid takes about 50 MB in the f32 tier, as in 1.2.0, and about 100 MB in the f64 tier (ADR 002 row at 2.1.0) | Returning `alloc`'d pointers (they leak under the bump heap) |
| D9 | **Numbers** | **f32-tier literals** are the nearest binary32 of their decimal text, as rustc rounds them. Cyrius's `f32_from(0.15)` goes through f64 and rounds twice; that differs only when the f64 is an exact f32 midpoint, so `rustsrc.py` checks every literal against MPFR at 24 bits and `gen.py` writes the bit pattern for any that would differ. **f64-tier literals** are the binary64 of the text, not the f32 value widened. **`TAU` and `PI`** are each tier's constants (f32: `0x40C90FDB`, `0x40490FDB`). Cyrius has no exponent literal, so `1e-6` is written `0.000001`. **Integer parameters** (`u32` counts, `u64` ids, `usize`) become i64; their Rust range stays their domain, and a value outside it saturates into it (a negative count is 0), so every function stays total. ADR 002 rows | Using f64 literal values in the f32 tier (breaks bit parity with 1.2.0) |
| D10 | **Platforms.** 1.2.0 is `no_std + alloc` by default and builds for bare-metal ARM and WASM | Cyrius has no `std` / `no_std` split. Its targets at 6.7.18 are x86_64 Linux ELF, Windows PE, macOS and aarch64, plus a bare-metal ELF target and AGNOS userspace; **it has no WASM target**. Both tiers are gated on the three standard targets. Probe P10 records whether `[lib]` builds for bare-metal ELF and AGNOS userspace. WASM is an ADR 002 row plus an upstream request (§10) | Holding the port for a Cyrius WASM backend |
| D11 | **The 1.2.0 backlog** (`roadmap.md`) and its "v2.0 Criteria" | 2.0.0 is a major release, so the **API fixes land in it** as ADR 002 rows: `TerritoryRegion::owner_id` becomes u64 like `TerritoryMark::owner_id`; `bourgeois_payoff` drops its unused `_contest_cost`; `dominant_instinct` demotes a NaN priority instead of depending on input order; the range-documented structs (`Susceptibility`, `TraitMatchup`, `HeritableTrait`, `Signal`, `MemoryTrace`) clamp in their constructors and **on read**, as `DriveLevel` does (Cyrius struct fields are public, so read-time validation stands in for private fields). **Model changes wait for 2.2**, after the f64 tier: habituation's sensitization ceiling and `temperature_to_activity_scale`'s taper. No new physics in 2.0 or 2.1 | Everything in a later release (two breaking releases); everything in 2.0 (mixes model changes into the parity proof) |
| D12 | **Logging.** 1.2.0's `logging` feature only installs a `tracing-subscriber` with `JANTU_LOG`; jantu emits no events (1.2.0 removed the unused `tracing`) | `jnt_log_init()` and `jnt_log_try_init(): Result`, shared by both tiers, on sakshi + `lib/log.cyr`. `JANTU_LOG` is read with `getenv` and takes level names and `jantu=<level>`; other `EnvFilter` syntax is refused with a warning (rasayan ADR 0002 row 8) | Dropping it because jantu logs nothing (a consumer calling `init` would lose it) |
| D13 | **`Debug`** (53 derives) | Carry it, as pramana D12 and mastishk D11: `jnt_<type>_debug(sb, alternate)` on `fmtf.cyr`'s Debug form (Rust's f32 Debug text in the f32 tier), written in each module's milestone beside its JSON codecs. The 11 `PartialEq` derives on structs become `jnt_<type>_eq`; the clamped newtypes' `PartialOrd` becomes `jnt_<type>_cmp` | Dropping `Debug`, leaving JSON as the only inspection format |
| D14 | **Rust users meanwhile.** bhava stays on crates.io jantu 1.2.x until it ports. With `default-features = false` it runs 1.2.0's slower `libm` path; forwarding `jantu/std` from bhava's `instinct` feature fixes that on bhava's side | The spec is frozen at 1.2.0 either way. Confirm 1.2.0 is on crates.io (M0 step 0). A deprecation notice for 1.2.x follows 2.0.0 | A Rust 1.2.x with the D11 fixes first (delays the port for a Rust release, and the API fixes break 1.x users) |

### 0.3 D1 in detail: two precisions, f32 first

**What Cyrius 6.7.18's `f32` can do.** The first draft of this plan said Cyrius's `f32` was too hazardous to port on,
and that no correctly rounded binary32 primitives existed. Both were wrong. Probed on the installed toolchain on
2026-12-02 (these probes become M0's P0):

- **f32 is a first-class scalar.** Locals, parameters, globals and struct fields (4 bytes, packed: a three-field
  struct is 12 bytes) do single-precision `+ − × ÷` and comparisons. Four test expressions (`1.5·0.1`, a product by a
  typed `0.5`, `a·b + c`, a field product) matched Python's binary32 model bit for bit, and NaN compares false.
  soorat's P2 found the same over 15,318 values against Rust.
- **`fn f(): f32` is refused**, but returning the bits in an `i64` and assigning them into `var r: f32` keeps them
  exactly.
- **`const K: f32` is refused**, but a typed global `var K: f32 = 0.99;` rounds once and works.
- **An f64 literal on the right of an f32 is misread**: `c * 0.5` reads 0.5's low 32 bits and gives 0. The compiler
  **warns** (`f32 arithmetic with a non-f32 right operand`), so the no-warnings gate catches every case. Write
  `c * f32_from(0.5)` or use a typed f32.
- **An f32 assigned or passed to an f64 copies the bits silently** (`var y: f64 = x` gave `0x3FC00000`). Widening
  needs `f32_to`. jantu does this only inside its math shims.
- **Correctly rounded binary32 exists.** soorat's `src/crf32.cyr` narrows kimiya's correctly rounded f64 cosine to
  f32. In the rare case where that f64 lands exactly on an f32 midpoint, it settles the tie with crmath's
  triple-double accurate path. soorat measured glibc's `cosf`, which Rust calls, misrounding about 1 argument in 75.
  The same method gives `expf`, `log1pf`, `sinf` and `powf`.
- **Generics cannot serve both precisions.** `fn f<T>` exists, but `f32` is refused as a type argument
  (`unknown type 'f32' as a type argument`).

**The two tiers.**

| | **f32 tier** (2.0.0) | **f64 tier** (2.1.0) |
|---|---|---|
| Names | `jnt_*`, `Jnt*` | `jnt64_*`, `Jnt64*` |
| API types | the same as 1.2.0 | every `f32` is `f64` |
| What "accurate" means | every operation and transcendental correctly rounded to binary32 | the same, at binary64 |
| Against Rust 1.2.0's own bits | identical, except where glibc or `libm` misrounds a transcendental (and the rows downstream of it) | different in nearly every row past the 7th digit |
| 1.2.0's f32 stalls (§3.2) | kept, as 1.2.0 has them, and documented in ADR 005 | gone |
| JSON | f32 text, byte-compatible with 1.x both ways | f64 text; 1.x documents still read |
| Memory | as 1.2.0; a full `SwarmField` grid is ~50 MB | doubled; ~100 MB |
| Correctly rounded primitives | soorat's `crf32` method over vendored correctly rounded f64 | the vendored correctly rounded f64 directly |
| Python reference | `gen.py --prec 32`: every operation rounded to binary32, MPFR at 24 bits | `gen.py --prec 64`: binary64, MPFR at 53 bits |
| Precedent | soorat, ranga, pravash, selah | mastishk, rasayan, pramana, kimiya |
| For | kiran, joshua and bhava, as today; anything that exchanges 1.x data | long simulations; the f64 science stack (mastishk 2.0, rasayan, pramana) |

**How one source serves both.** Generics are out, and two hand-written copies would double every review. So:

1. The **f32 modules are hand-written** and follow fixed conventions:
   - every float literal is `f32_from(<decimal>)`, a typed f32 local or global, or a generated bit pattern (D9);
   - every f32 result is returned as its bits in an `i64`, marked `# f32` on the signature line (the transform makes
     it a typed `: f64` return);
   - every transcendental goes through `_jnt_cr_<fn>f`;
   - widening goes only through `f32_to`, inside the math shims;
   - every name is `jnt_` / `Jnt` / a float `JNT_`.
2. **`scripts/gen_f64.py` writes `src/f64/<module>.cyr`** from them: `: f32` becomes `: f64`, `f32_from(x)` becomes
   `x`, `_jnt_cr_expf` becomes `_jnt64_cr_exp`, the names become `jnt64_`, and the 32-bit masks go. It transforms the
   `.tcyr` suites and `.bcyr` benches the same way. Anything the transform cannot express becomes a hand-written f64
   function, named in the script's exception list.
3. **`gen.py` is one Python model with a precision switch** (`--prec 32` / `--prec 64`), so both tiers' golden rows
   come from the same reading of the Rust text.
4. **Timing.** From M1, every gate run checks that `gen_f64.py --check` passes and the generated f64 files compile,
   so the f32 code stays transform-ready. f64 golden rows, gating and shipping wait for M8 (2.1.0). M0's probe P11
   proves the whole path on one module first.
5. If Cyrius generics come to accept `f32` (L5, §10), generic functions can replace the transform. They do since
   cyrius 6.7.21; the transform stays, since both tiers' names are public (`roadmap.md`).

---

## 1. References and the language

### 1.1 Porting models (method only; the Rust → Cyrius mapping comes from the Cyrius docs, §8)

- **mastishk** (`/home/macro/Repos/mastishk`, plan accepted 2026-12-02) is the **structural template**: an f32
  creature-behaviour library with the same consumer (bhava), Python-only from day one. This plan follows its sections
  and classes, and departs where jantu differs (§2) and on precision (mastishk chose f64 alone).
- **soorat** (in progress) is the model for the f32 tier: `src/crf32.cyr` (correctly rounded f32 from correctly rounded
  f64; its probe P13 lists the midpoint arguments), `src/mathx.cyr`'s f32 helpers (`_sr_f32_mul`, `_sr_clamp32`, …),
  D4's precision policy, and class E (Rust's f32 against an f64 reference).
- **ranga, pravash, selah**: f32 ports bit-identical to Rust, with helpers taking `: f32` parameters and returning the
  bits; pravash's and selah's `fmtf.cyr` carries the shortest f32 printer.
- **rasayan 2.0.1** is the tooling template:
  - `scripts/oracle/`: `golden.py` (TSV format 1), `gen.py`'s `stateful()` generator, `mpfr_ref.py` (MPFR over
    ctypes) and `cr_verify.py`;
  - the harness `tests/parity.tcyr`, `parity_core.cyr` and `ulp.cyr`;
  - `scripts/gates.sh`, `surface_parity.py` and `rust_test_ledger.py`;
  - `src/mathx.cyr` (`min` / `max` / `clamp` with Rust's NaN semantics, `is_finite`, `is_nan`), `src/json.cyr`,
    `src/logging.cyr`.
- **pramana 2.0.1**:
  - ADR 010 (corpus generated by Python, never committed, with committed digests);
  - `scripts/vendor_crmath.py`, which copies the dependency closure of chosen roots from kimiya's tag and renames the
    prefix;
  - `src/crmath_ext.cyr`, the correctly rounded `log1p` no other sibling has;
  - `dce = true`, `scripts/upstream_ledger.py`, the language-review format.
- **kimiya 2.0.1**: where the correctly rounded `exp`, `pow`, `sin` and `cos` come from; ADR 0006 (correct rounding as
  the target).
- **Cyrius 6.7.18** (`/home/macro/Repos/cyrius`): `docs/guides/cyrius-guide.md`, `docs/stdlib-reference.md`,
  `docs/stdlib-modules.md`, `docs/platform-status.md`, `docs/development/ecosystem-migration.md`,
  `docs/development/issues/`.
- **vidya** (`/home/macro/Repos/vidya/content/cyrius/`): `language/core.cyml` (types, including "`f32` is NOT a legal
  return type: return the bits as i64"), `features.cyml`, `tooling.cyml` (`cyrius port`, `distlib`, `deps`),
  `stdlib_modules.cyml` and `types.cyml`. `field_notes/compiler/gotchas.cyml` is about the compiler's internals and
  matters here only through the issues it cross-references.

### 1.2 Language review: Cyrius 6.7.18 against jantu's Rust surface

Reviewed and probed 2026-12-02 against the guide, the stdlib, vidya's Cyrius notes and the open issues.
Abbreviations:
- **G**: `cyrius/docs/guides/cyrius-guide.md`
- **I/**: `cyrius/docs/development/issues/`
- **L/**: `~/.cyrius/lib/` (identical to `cyrius/lib/`)

**The review found no language reason to drop any module or feature.** Every gap has a workaround a sibling port
already uses. Only the WASM target has no Cyrius counterpart (D10).

| Rust feature | jantu's use | Cyrius 6.7.18 | Verdict |
|---|---|---|---|
| `f32` scalar | everything | **A first-class scalar**: locals, parameters, globals, struct fields (4 bytes, packed), pointers and arrays, with single-precision `+ − × ÷` and comparisons, bit-identical to binary32 (§0.3's probes; soorat P2: 15,318 values identical to Rust). A write of an f64 rounds to nearest. Gaps, each with a workaround: `fn f(): f32` is refused (return the bits in an `i64`); `const K: f32` is refused (use a typed global `var`); an f64 literal right of an f32 reads its low 32 bits, **with a compile-time warning**; an f32 assigned or passed as f64 copies the bits silently (widen with `f32_to`); decimal → f32 parsing can double-round, but only at exact midpoints (G:120–154, 250–262; I/2026-11-15-f32-returns-consts-and-f16, I/2026-11-12-no-f32-decimal-parse) | **the f32 tier's type**, with soorat's and ranga's helper pattern and §0.3's conventions |
| Generics | — | `fn f<T>` exists; `f32` is refused as a type argument | the f64 tier is generated (§0.3); L5 |
| Float math | 10 `exp`, 3 `ln_1p`, 3 `cos`, 1 `sin`, 2 `powf`, 3 `sqrt`, 1 `ceil` | The f64 builtins: `exp` / `ln` are within 1 ulp but differ by target (x87 on x86, a polyfill on aarch64); `sin` / `cos` are the same bits everywhere but within 1 ulp, not correctly rounded. `sqrt` is correctly rounded and `ceil` exact. No public `log1p`, `expm1`, `fmod` / `rem_euclid`, `is_nan` or `is_finite`. ganita's `ganita_f32_*` narrow those builtins, so they are not correctly rounded either. **Correctly rounded f32**: soorat's `src/crf32.cyr` (G:4734–4777; I/2026-11-09-exp-polyfill-double-rounds-subnormal-results) | vendor correctly rounded `exp`, `pow`, `sin`, `cos` (kimiya) and `log1p` (pramana); narrow them with the `crf32` method for the f32 tier; `sqrt` and `ceil` through f64 (correctly rounded in f32 too, since 53 ≥ 2·24 + 2) |
| `min` / `max` / `clamp`; `clamp01` | 116; 4 | `f64_min(a, b)` is `a < b ? a : b`, so a NaN is ignored only as the first operand (L/math.cyr; I/2026-11-11-f64-min-max-drop-nan-only-as-first-operand). ganita's f32 versions follow it | `_jnt_min` / `_jnt_max` / `_jnt_clamp` with Rust's rules (soorat's `_sr_clamp32` pattern); `_jnt_clamp01` keeps 1.2.0's NaN → 0 |
| Float `%` | `circadian::rem_euclid` (the zeitgeber's full wrap) | no `fmod` | an exact `_jnt_fmod` on integer bit operations (`UPSTREAM(L2)`), shared by both tiers: an f32 `fmod` computed exactly in f64 narrows exactly. Python's `math.fmod` is the reference; mastishk filed the same request |
| Float casts | `as f32` 14 (from counts), `as usize` 2 (soorat bins, after `≥ 0` checks) | `f64_from` is exact below 2⁵³, so `f32_from(f64_from(n))` rounds once. `f64_to` truncates, NaN gives 0, and out-of-range values saturate to the **i64** bounds (G:4743) | those two steps; a saturating `_jnt_f32_to_usize` that transcribes Rust's cast |
| Structs | 28 public, small and plain; `BehavioralGenome` nests five `HeritableTrait`s, `Instinct` a `DriveLevel` | Fields are typed (`f32` packed at 4 bytes since 6.7.10). Nested structs are inline, assignment copies, structs over 16 bytes return through a hidden pointer (G:1676–1962). Copies run byte-loop `memcpy` (I/2026-11-02-memcpy-memset-byte-loops-dominate-frame-copies) | port; update through pointers |
| A call result stored into a field | `self.x = f(…)` in every state update | `s.f = g(t.e)` stores the argument, not the result, when `g` returns a struct. Silent, **High** (I/2026-11-09-field-store-of-struct-call-copies-a-field-argument) | bind every call to a local before storing (rasayan's `CLAUDE.md` rule) |
| Newtypes | `DriveLevel(f32)`, `HierarchyPosition(f32)` with validating `Deserialize` | a struct of 8 bytes or less is one word; as a `Result` payload it is read back as an address (I/2026-11-08-small-struct-result-payload-read-as-address) | one-field structs `JntDriveLevel { v: f32 }` for type-checked arguments; never a `Result` payload |
| Methods, `impl` | 118 public functions and methods; `impl Default` 5 | `impl T { fn m(self) }` becomes `T_m`; traits dispatch statically (G:3599–3714) | free functions `jnt_<type>_<method>(p, …)`; `jnt_<type>_default(out)` |
| `#[non_exhaustive]` unit enums | 24 | integer enums with **global** variant names. An enum cannot be a function's return type (return an i64). `match` needs a `_ =>` arm (G:6965–7460) | `JNT_*` members, append-only, shared by both tiers, a `_ =>` arm everywhere |
| Data-carrying enum | `JantuError` (`String` payloads) | no tagged unions | codes (D7) |
| Fixed-size arrays | `&[f32; 5]` (genetics), `[f32; 3]` and `[f32; 2]` elements (soorat) | `var a: f32[5]` is fine as a local or a pointer target (packed, stride 4); there are no array fields (`w: f32[5]` in a struct is a syntax error) | pointers to `f32[N]`; strided buffers for `Vec<[f32; N]>` |
| Slices and tuple slices | `&[f32]`, `&[Instinct]`, `&[(f32, EmotionalState)]` | (pointer, count) by convention; `lib/slice.cyr` exists (G:3218) | (pointer, count) over strided arrays; tuples as a small record (`JntInfluence { weight; state; }`) |
| `Option` | `aggregate_pressure` → `Option<(EmotionalState, f32)>`; `dominant_instinct` → `Option<&Instinct>` | value-form `Option` and `Result` that allocate nothing; both halves bound (L/tagged.cyr, L/result.cyr; G:7244–7290) | presence plus out-pointer; `dominant_instinct` returns the index or −1 |
| `Vec`, `String` | `soorat` only | `vec` holds 8-byte words only; `vec_push` aborts on allocation failure and keeps its outgrown buffer (I/2026-11-11-vec-keeps-outgrown-buffer-and-aborts). `Str` for strings | D8's freelist-owned buffers |
| Iterator chains | `.iter().sum()` 4, `max_by(partial_cmp…)` 3, `zip` 4, `fold(0.0, f32::max)` 1 | closures capture by value as heap handles, untyped parameters, a captured float untyped in arithmetic (I/2026-11-15-closure-captured-f64-is-untyped-in-arithmetic) | explicit loops in the source's order: the summation order, the `−0.0` seed of Rust's float `Sum` and `max_by`'s "last of equals" are part of the bits (P1) |
| serde derives | 53 types | `#derive(Serialize)` has no validation hook and writes f32 widened (`0.10000000149011612`). Its decoders have open High bugs: a zero `Str` fault, the key scan reading past NUL, a `Vec<struct>` hang; it fails in a second `private` file (G:4548–4660; I/2026-11-07-derive-serialize-…, I/2026-11-11-derive-json-…, I/2026-11-12-derive-serialize-in-a-second-private-file-fails-to-compile) | hand codecs (D6) |
| JSON text | serde_json | bayan's Grisu2 printer round-trips but is not always shortest; the stdlib has no shortest printer (I/2026-11-13-derive-debug-and-shortest-float-digits) | vendor `fmtf.cyr` with its f32 printer |
| `Debug`, `PartialEq`, `PartialOrd` | 53, 11 structs, 2 | no derives | D13 |
| `thiserror` | 4 variants | none needed | codes (D7) |
| `tracing-subscriber` | `logging::init` / `try_init` | sakshi takes `(msg, len)` and filters at run time; `#define SAKSHI_LEVEL` compiles levels out (L/sakshi.cyr) | D12 |
| Constants | 8 kin relatedness constants, `MAX_CELLS`, `TAU`, `PI`, inline literals | `const` is untyped and f64 constant arithmetic folds; `const K: f32` is refused. No exponent literals. A hex literal in a `const` is an integer, so float bit patterns go in a typed `var` (G:41–58) | typed globals per tier; `gen.py` writes positional decimals or bit patterns (D9) |
| Namespacing | 25 public modules | one global namespace, the last duplicate definition wins silently; `mod` leaks past its file; `private` works per file only (I/2026-11-11-duplicate-fn-across-bundles-last-wins, I/2026-11-11-mod-scope-runs-past-the-included-file) | the `jnt_` / `jnt64_` prefixes (D4) |
| Attributes | `#[must_use]` on every pure function, `#[inline]` | `#must_use`, `#inline` and `#pure` exist. An attribute before a `var` attaches to the next function (I/2026-11-09-an-attribute-before-a-var-attaches-to-the-next-fn). `#inline` refuses some small numeric helpers (I/2026-11-11-inline-refuses-small-numeric-helpers) | attributes only directly on functions; inlining measured at P9 |
| Tests, benches, fuzz, coverage | 363 tests, 56 benches | `.tcyr` tests (`--bounds`), `.bcyr` benches, `.fcyr` fuzz (`--poison`). `coverage` counts **functions** | port; the 80% target is function coverage |
| `no_std`, WASM, bare metal | the default build | no split; bare-metal ELF and AGNOS userspace targets exist; no WASM (`docs/platform-status.md`) | D10 |
| `cyrius port` | M0 | moves the Rust tree to `rust-old/` and scaffolds; it translates nothing. Open issue: it overwrites `CLAUDE.md`, `roadmap.md`, `state.md` and the workflows, writes version 0.1.0, leaves `bench` out of `[test] stdlib` (I/2026-11-08-cyrius-port-clobbers-project-docs-and-omits-bench) | M0 step 2 restores from git |

---

## 2. What is different about jantu

1. **Mostly pure functions.** 118 public functions, nearly all `f(inputs) -> f32` with clamps. The state that steps is
   small and flat: `StressState` (`apply_stressor`, `recover(dt, safety)`), `StimulusResponse` (`expose`,
   `decay(dt)`), `MemoryTrace` (`reinforce`, `forget(dt)`), `CircadianClock` (with `zeitgeber_correction`), and the
   in-place `DriveLevel` / `Instinct` updates. Class T needs only those, against mastishk's 41 ticks.
2. **Every module is a leaf.** No module uses another (only the private `math`), so milestones group by domain, not
   dependency order, and every module is a self-contained part.
3. **Arithmetic dominates.** 23 transcendental call sites in 1,722 lines; most rows are class B. The correctly rounded
   primitives' cost lands on few functions (§3.4).
4. **Rust's NaN semantics are load-bearing.** 116 `clamp` / `max` / `min` sites, 4 `clamp01`s, and 1.2.0's guards
   (`!(period.is_finite() && period > 0.0)`, `is_nan() || ≤ 0`). `f32::max(NaN, x)` is `x` and `clamp` propagates NaN.
   Every NaN, ±inf and negative-input test from 1.2.0 becomes golden rows.
5. **Order-sensitive reductions.** `max_by` with `partial_cmp(…).unwrap_or(Equal)` returns the **last** of equal
   maxima and treats NaN as equal, so the result depends on input order (`dominant_instinct`, `aggregate_pressure`,
   `select_threat_response`). Float `.sum()` fixes a summation order and a seed. All are transcribed, with rows for
   ties, NaNs and empty inputs; D11 changes only `dominant_instinct`'s NaN case.
6. **Branch points.** The `1e-6` underflow-to-zero in stress and memory; `is_distressed` at 0.7 and
   `is_chronically_stressed` at 0.6; the zeitgeber's single-wrap fast path and its `fmod` fallback;
   `migratory_urge`'s `day_of_year % 365` ranges; `axis_cells`' cap and `checked_mul`; out-of-grid and non-finite
   agents; `quorum_reached` at `total = 0`.
7. **One allocating module.** `integration::soorat` owns `Vec`s and `String`s, and `SwarmField::from_agents` allocates
   up to `MAX_CELLS` cells (D8).
8. **105 doc tests**, one or more per public function. The ledger counts each, which makes the shared-misreading guard
   (D3) stronger than in any sibling.
9. **Serde compatibility.** A 1.x save must load in 2.0, and the f32 tier's saves must load in 1.x (D6), including the
   validating reads of `DriveLevel` and `HierarchyPosition` (`"5.0"` reads as 1.0, also nested in `Instinct`).
10. **bhava's call shapes.** `bhava/src/compat.rs` maps jantu's threat responses, stress, instincts, hierarchy,
    memory traces, habituation, circadian activity, signals, genomes and emotional states into bhava's mood model.
    Those calls get dedicated golden rows and trajectory sessions, as rasayan pinned sharira's.
11. **Determinism is a feature here.** 1.2.0's roadmap asked for an opt-in to force `libm` under `std`, so kiran's
    lockstep networking and joshua's reproducible runs get the same bits everywhere. Correctly rounded primitives
    satisfy it by construction in both tiers (§3.3).
12. **Two precisions from one source** (§0.3). Every f32 module is written to transform cleanly; the f64 tier is
    generated, never edited by hand.

---

## 3. Accuracy: what Cyrius can do better than Rust

### 3.1 Method

- **The f32 tier's reference value** of a row is 1.2.0's formula, in the source's operation order, with:
  - every `+ − × ÷ √` rounded to binary32. This is what both Rust and Cyrius f32 code do; neither contracts to FMA,
    and P8 confirms it for Cyrius;
  - every `exp`, `ln_1p`, `sin`, `cos` and `pow` **correctly rounded to binary32**: MPFR at 24 bits, with binary32's
    exponent range and `mpfr_subnormalize`;
  - literals as the nearest binary32 of their decimal text (D9).

  Classes B, C and T compare at **0 ulp**.
- **The f64 tier's reference** is the same formula in binary64: MPFR at 53 bits, literals as the binary64 of their
  text. Classes B, C and T compare at 0 ulp.
- **Rust 1.2.0's own bits are modelled, not run.** `libm_model.py` applies the same binary32 arithmetic and calls the
  host glibc's `expf`, `log1pf`, `sinf`, `cosf` and `powf` through ctypes, which is what 1.2.0 calls when built with
  `std` on x86_64 Linux. The model differs from the f32 reference only where glibc misrounds, and class F lists those
  rows. 1.2.0's `no_std` build uses the `libm` crate, which this model does not cover (that would need Rust); it too
  differs only where it misrounds.

### 3.2 What f32 costs 1.2.0 (measured 2026-12-02, Python model of the f32 path)

| Process | `dt` | f32 (1.2.0 and the f32 tier) | Exact |
|---|---|---|---|
| `MemoryTrace::forget` at reinforcement count ≥ **27,958** | 1/60 | **never decays** (the per-step factor rounds to 1.0) | decays at 0.01 / (1 + 0.2·count) |
| … at count ≥ 55,920 / 167,768 / 1,677,717 | 1/30 / 0.1 / 1 | never decays | decays |
| … at count 100,000 | 0.1 | **19% fast** | — |
| `StressState::recover`, resilience gain at safety 0.001 | 1/60 and 1/30 | **7.3% fast** | +0.01·dt·safety per step |
| … at safety below ≈ 1.8e-4 | 1/60 | **0, it stops** | grows |
| default habituation decay, unreinforced memory, chronic stress at safety 0.1 | 1/60 – 1 | within 0.7% | — |

Rust's per-step change there falls below half a binary32 ulp of the state, so the update rounds to nothing, or to a
whole ulp. jantu's default rates are safe; the failures need long-practised memories or near-zero safety. **The f32
tier keeps them**, because it matches 1.2.0. ADR 005 documents them and points long-running consumers to the f64 tier,
which removes them. **M0 probe P6** repeats the measurement for every stateful update in both tiers.

### 3.3 Expected gains, Cyrius over Rust

- **f32 tier:**
  - Correctly rounded `expf`, `log1pf`, `sinf`, `cosf` and `powf`, the same bits on all three targets. glibc's `cosf`
    misrounds about 1 argument in 75 (soorat P3), and 1.2.0's bits depend on the host libm and on whether `std` is
    enabled.
  - The 1.2.0 backlog item "force libm for bit-identical results" is met by construction.
  - NaN and ±inf handled exactly as specified: every guard is transcribed and gated bit for bit.
- **f64 tier:** all of the above at binary64, about 9 more significant digits, and none of the §3.2 stalls.
- **No new physics in 2.0 or 2.1.** The model-change backlog items wait for 2.2 (D11).

### 3.4 What accuracy costs

- **Correctly rounded `exp` is the hot cost.** kimiya's runs at about 39 ns, against a few ns for glibc's `expf`. The
  f32 tier adds a midpoint test per call, and the accurate path in the rare tie. It touches `memory/forget`,
  `stress/recover`, `habituation/decay`, `pack/hunt_success_probability`, `signals/detection_probability` and the
  bridge's `temperature_to_activity_scale`; `pow` touches `lifecycle` and `migration_energy_cost`.
- **Sub-nanosecond Rust benches will not survive the comparison.** Many of 1.2.0's 56 benches report 0–2 ns because
  criterion measures an inlined constant expression. rasayan's arithmetic-only twins ran 5–10× Rust (Michaelis–Menten
  1.45 → 12 ns); expect jantu's at a few ns to tens of ns, and the transcendental ones at 40–70 ns.
- **The vendored math is larger than jantu.** kimiya's closure for `exp`, `pow`, `sin` and `cos`, with its tables,
  plus pramana's `log1p` and the `crf32` narrowing, is a few thousand lines against jantu's 1,722, until ganita ships a
  correctly rounded tier (`UPSTREAM(L1)`).
- **One class of speedup is allowed:** anything bit-identical. Examples: caching `exp(−rate·dt)` for a repeated
  (`rate`, `dt`); later, a dedicated binary32 algorithm per function, checked against the `crf32` result over all 2³²
  inputs. Anything that changes a value is not allowed.

---

## 4. Scope

### 4.1 Everything, by milestone

There is no dependency order between modules (§2 item 2). The milestones group them by domain, each module a verified
part. Each f32 module listed here gets a generated f64 twin, `src/f64/<module>.cyr`, at M8 (2.1.0).

| Milestone | Rust module | Code lines | Public fns | Unit tests | Doc tests | Benches | Cyrius module(s) (f32 tier) |
|---|---|---|---|---|---|---|---|
| M1 | `math.rs` (private) | 50 | — | 3 | — | — | `src/crmath_data.cyr`, `src/crmath.cyr` (vendored), `src/crf32.cyr`, `src/mathx.cyr` |
| M1 | *(JSON and Debug text)* | — | — | — | — | — | `src/fmtf.cyr` (vendored), `src/json.cyr` |
| M1 | `error.rs` | 16 | — | 3 | 1 | — | `src/error.cyr` (shared) |
| M1 | `logging.rs` | 9 | 2 | 1 | 1 | — | `src/logging.cyr` (shared) |
| M1 | *(constants, `Default` / `new` literals)* | — | — | — | — | — | `src/constants.cyr` (shared), `src/<module>_data.cyr` (generated) |
| M2 | `instinct.rs` | 127 | 11 | 12 | 8 | 3 | `src/instinct.cyr` |
| M2 | `survival.rs` | 42 | 1 | 6 | 3 | 1 | `src/survival.cyr` |
| M2 | `stress.rs` | 86 | 8 | 12 | 4 | 3 | `src/stress.cyr` |
| M2 | `habituation.rs` | 86 | 8 | 11 | 4 | 3 | `src/habituation.cyr` |
| M2 | `memory.rs` | 81 | 9 | 14 | 5 | 3 | `src/memory.cyr` |
| M3 | `social.rs` | 60 | 6 | 8 | 3 | 2 | `src/social.cyr` |
| M3 | `contagion.rs` | 82 | 5 | 10 | 5 | 2 | `src/contagion.cyr` |
| M3 | `kin.rs` | 38 | 3 | 9 | 4 | 2 | `src/kin.cyr` |
| M3 | `pack.rs` | 26 | 2 | 8 | 3 | 3 | `src/pack.cyr` |
| M3 | `swarm.rs` | 49 | 4 | 7 | 5 | 2 | `src/swarm.cyr` |
| M3 | `territory.rs` | 22 | 3 | 5 | 2 | 1 | `src/territory.cyr` |
| M3 | `signals.rs` | 92 | 5 | 13 | 7 | 2 | `src/signals.cyr` |
| M4 | `foraging.rs` | 42 | 5 | 10 | 5 | 3 | `src/foraging.cyr` |
| M4 | `landscape.rs` | 42 | 4 | 9 | 5 | 3 | `src/landscape.cyr` |
| M4 | `gametheory.rs` | 53 | 5 | 13 | 6 | 3 | `src/gametheory.cyr` |
| M4 | `coevolution.rs` | 74 | 7 | 13 | 7 | 2 | `src/coevolution.cyr` |
| M4 | `mating.rs` | 71 | 4 | 12 | 6 | 4 | `src/mating.cyr` |
| M4 | `genetics.rs` | 126 | 6 | 11 | 5 | 2 | `src/genetics.cyr` |
| M4 | `lifecycle.rs` | 35 | 4 | 6 | 5 | 3 | `src/lifecycle.cyr` |
| M5 | `circadian.rs` | 83 | 4 | 15 | 4 | 3 | `src/circadian.cyr` |
| M5 | `migration.rs` | 91 | 3 | 15 | 6 | 2 | `src/migration.cyr` |
| M5 | `bridge.rs` | 67 | 8 | 11 | — | 3 | `src/bridge.cyr` |
| M6 | `integration/soorat.rs` (+ `mod.rs`) | 137 | 1 | 15 | 1 | 1 | `src/soorat.cyr` |

**Totals:** 118 of 118 public functions and methods, 252 unit tests, 105 doc tests, 6 integration tests, 56 benchmarks
and 4 examples (`basic`, `breeding`, `ecosystem`, `social_group`; at M7). The 35 lines of module wiring and re-exports
in `lib.rs` become the bundle lists. Each module's JSON codecs and `Debug` writers land in that module's part.

### 4.2 Rust features → Cyrius

| Rust feature | Cyrius |
|---|---|
| *(none)*: `no_std + alloc` | `[lib]`; Cyrius has no `std` / `no_std` split (D10) |
| `std` | `[lib]` (nothing to switch) |
| `logging` | `src/logging.cyr`, in every bundle: sakshi + `lib/log.cyr`, `JANTU_LOG` via `getenv` (D12) |
| `soorat-compat` | `src/soorat.cyr`, in every bundle; DCE drops it from consumers that never call it (D5) |
| `personality` | not carried: a deprecated no-op since 1.2.0 (§4.4) |
| *(new)* f64 precision | `[lib.f64]` and `[lib.dual]`, 2.1.0 (D1, D5) |

### 4.3 API changes in the Cyrius version (seed for ADR 002)

| # | Rust 1.2.0 | Cyrius 2.0.0 (f32 tier) / 2.1.0 (f64 tier) | Golden comparison |
|---|---|---|---|
| 1 | f32 state, parameters, `dt` and returns | **f32 tier**: the same types, except that a function returns its f32 as bits in an `i64` (Cyrius refuses `: f32` returns). A caller binds it with `var r: f32 = jnt_…(…)`. **f64 tier**: `jnt64_*` with f64 throughout | each tier against its reference; Rust's glibc bits as class F |
| 2 | `JantuError` variants with `String` payloads, thiserror `Display` text | `JNT_ERR_*` codes; `jnt_error_name` / `jnt_error_message` (D7) | the code, class A; message text not compared |
| 3 | methods on types; `impl Default`; `new` constructors | `jnt_<type>_<method>(p, …)`; `jnt_<type>_default(out)` and `jnt_<type>_new(out, …)` filled from generated constants | per function |
| 4 | slices, tuple slices, `&[f32; 5]` | (pointer, count) over strided arrays; `JntInfluence` records for `(f32, EmotionalState)`; pointers to `f32[5]` (D8) | element-wise |
| 5 | `Option<(EmotionalState, f32)>`, `Option<&Instinct>` | presence plus out-pointer; the index or −1 | class A on presence and index |
| 6 | `soorat` structs owning `Vec` and `String` | freelist-owned with `_drop`, built into caller storage, fallible allocation; a full `SwarmField` grid is ~50 MB in the f32 tier as in 1.2.0, ~100 MB in the f64 tier (D8) | element-wise, class A / B |
| 7 | integer parameters (`u32` counts, `u64` ids, `usize`) | i64, saturated into the Rust type's range (D9) | rows at 0, the maximum and just outside |
| 8 | `TerritoryRegion::owner_id: u32` | u64, as `TerritoryMark::owner_id` (D11) | class A |
| 9 | `bourgeois_payoff(…, _contest_cost)` | parameter dropped (D11) | per function |
| 10 | `dominant_instinct` with a NaN priority: input-order-dependent | a NaN priority ranks lowest (D11) | rows with NaN at each position |
| 11 | public fields of `Susceptibility`, `TraitMatchup`, `HeritableTrait`, `Signal`, `MemoryTrace` bypass the documented ranges; derived `Deserialize` accepts anything | constructors clamp, and the JSON readers clamp on read, as `DriveLevel` (D11) | reader rows, class A |
| 12 | 1.x JSON documents (f32 text) | **f32 tier**: byte-compatible both ways. **f64 tier**: read as the nearest f64 of the text, written as f64 text (D6) | reader and writer rows, class A |
| 13 | the `logging` feature's `EnvFilter` directives | level names and `jantu=<level>`; other syntax refused with a warning (D12) | parsing rows, class A |
| 14 | `#[non_exhaustive]` enums | integer enums with `JNT_` members, append-only, shared by both tiers; a function returns the value as an i64 | class A |
| 15 | `no_std` builds for bare-metal ARM and WASM | the Cyrius targets; no WASM (D10) | — |
| 16 | `derive(PartialEq)` / `PartialOrd` | `jnt_<type>_eq` / `jnt_<type>_cmp` (D13) | class A |
| 17 | f32 constants (`core::f32::consts`, the relatedness values) | typed globals `var JNT_…: f32` (Cyrius refuses `const K: f32`); `JNT64_…: f64` in the f64 tier | class A |

### 4.4 Not carried

Rust mechanics only: `#[inline]`, `#[must_use]` (it becomes `#must_use`), lifetimes, `Clone` / `Copy` derives (struct
copies instead), the `std` feature switch, and the `personality` feature (a no-op since 1.2.0, slated for removal in
the roadmap's v2.0 criteria). Nothing observable is dropped except the WASM target (D10).

---

## 5. M0: prep, then initialize with `cyrius port`

0. **Freeze the spec.** *Maintainer: git only.*
   - 1.2.0 is tagged (`035b1d6`). Publish it to crates.io if that hasn't happened, so bhava keeps building (D14).
   - The 1.2.0 benchmark record (`bench-history.csv`, 2026-12-01T21:09:23Z) becomes the Rust column of
     `docs/benchmarks-rust-v-cyrius.md`.
   - Check crates.io reverse dependencies and record them in the header table.
1. **Scaffold.**
   - Run `cyrius port --dry-run .`, then `cyrius port .`. It moves `Cargo.toml`, `src/`, `tests/`, `benches/`,
     `examples/` and `target/` into `rust-old/`.
   - Move by hand into `rust-old/`: `Makefile`, `deny.toml`, `rust-toolchain.toml`, `scripts/bench-history.sh`,
     `scripts/version-bump.sh`, `bench-history.csv`, `docs/architecture/overview.md`, `docs/guides/usage.md` and the
     Rust workflows. (As run: `cyrius port` moved the manifest files and `bench-history.csv` itself.)
   - Add `rust-old/LINES_OF_SOURCE.txt`. Do not track `rust-old/Cargo.lock`: nothing builds the crate.
2. **Repair what the scaffold overwrites.** This is an open issue at 6.7.18:
   - Restore `CLAUDE.md`, merging this repo's process with the Cyrius rule translations (rasayan's and mastishk's):
     cleanliness becomes `cyrius lint`, `fmt --check`, `vet`, `audit` and `doc --check`; `#must_use` on pure
     functions; "no unwrap or panic" becomes "no abort path"; "every type is serde" becomes "every type has JSON
     codecs and a round-trip test"; `JNT_` enum members are append-only; bind every call to a local before a field
     store; `#[non_exhaustive]` becomes the `_ =>` arm rule. Add §0.3's f32 conventions, and a rule that
     `src/f64/` is generated and never edited.
   - Restore the roadmap, README, CHANGELOG, workflows and `.gitignore` (`build/`, `tests/golden/`).
   - Keep `VERSION` at 1.2.0 until M7.
   - ADR 001 (the port and D1–D14) is written (`docs/adr/`, 2026-12-02). Write ADR 002 (divergences, §4.3), ADR 003
     (correct rounding at both precisions), ADR 004 (JSON, D6) and ADR 005 (the two tiers, D1, with P6's table).
3. **`cyrius.cyml`.**
   - `version = "${file:VERSION}"`, `cyrius = "6.7.18"`, `[build] dce = true`.
   - `[deps] stdlib = […]`: every leaf the code calls (math, alloc, freelist, result, tagged, str, fmt, io, bayan,
     sakshi, log).
   - The `[lib]` list: error, constants, crmath_data, crmath, crf32, mathx, fmtf, json, logging, then the f32 modules
     in milestone order, `soorat` last (any order resolves; no `src/` file includes another). `[lib.f64]` and
     `[lib.dual]` arrive at M8.
   - `[test] stdlib = ["assert", "bench"]`.
4. **Math check** (P1's scope). Compare Rust's and Cyrius's NaN semantics for `min` / `max` / `clamp` and 1.2.0's
   `clamp01`; `is_finite` and `is_nan` as bit tests on 32- and 64-bit patterns; `ceil`; float → usize casts
   (saturating, NaN → 0); integer → f32 casts; `rem_euclid` against `zeitgeber_correction`; signed zeros; **the seed
   of Rust's float `Sum`** (−0.0 in current Rust, which decides the sign of an empty or all-negative-zero sum) and
   **`max_by`'s tie rule** (the last of equal maxima).
5. **The reference tooling** (`scripts/oracle/`, Python only):
   - `golden.py`: vendored from rasayan, TSV format 1 (`fn  class  inputs  outputs  note`; f32 as `g:<8 hex>`, f64 as
     `f:<16 hex>`, as selah writes them).
   - `mpfr_ref.py`: the MPFR binding at 24 bits (binary32 range) and 53 bits.
   - `libm_model.py`: 1.2.0's `std` path, binary32 arithmetic plus glibc's f32 functions through ctypes (class F).
   - `rustsrc.py`: reads `rust-old/src` as text: `const` items, `Default` and `new` literals, doc examples, and every
     float literal (D9's double-rounding check). It carries a completeness proof that every `const` and literal-built
     default is covered.
   - `gen.py`: per-module input vectors (edges, the Rust tests' and doc examples' cases, seeded grids on rasayan's
     xorshift64*), the accurate outputs at `--prec 32` and `--prec 64`, the class F model and the data files.
     `--check` regenerates in memory and compares bytes.
   - `cr_verify.py`: the dense MPFR sweep of the vendored primitives at both precisions (`--quick` for routine runs).
   - `digests.txt` (D2).
6. **Data and code generation**, never retyped:
   - `src/constants.cyr`: shared integer constants (`JNT_SWARM_FIELD_MAX_CELLS`) and each tier's float constants (the
     8 relatedness values, `TAU`, `PI`) as typed globals.
   - `src/<module>_data.cyr`: `HabituationParams::default`, `PriorityWeights::default`, `default_genome`,
     `StressState::new` and every other literal-built default, per tier.
   - `scripts/vendor_crmath.py` (after pramana's): the closure of `exp`, `pow`, `sin` and `cos` from kimiya's 2.0.1
     tag and `log1p` from pramana's 2.0.1 tag, renamed to `_jnt_km_` / `_jnt_`; `--check` in the gates.
   - `src/crf32.cyr`: `_jnt_cr_expf`, `_jnt_cr_log1pf`, `_jnt_cr_sinf`, `_jnt_cr_cosf` and `_jnt_cr_powf`, after
     soorat's `_sr_cr_cosf`, each settling the midpoint case with its function's accurate path.
   - `scripts/gen_f64.py` (§0.3) with `--check`.
7. **The parity harness.** Copy rasayan's `tests/parity.tcyr`, `parity_core.cyr` and `ulp.cyr`, with selah's f32
   rows. Each row is ok, FAILED, measured, accepted or pending; the exit code is the number of failing modules.
8. **Baselines on three targets** through `scripts/gates.sh`. Run targets one at a time and check for the summary
   line: wine can truncate output under load and still exit 0.
9. **Probes** (`scripts/probes/`, written up in `docs/development/port-parity.md`):
   - **P0**: the f32 language facts of §0.3, kept as regression probes so a toolchain change that affects them shows.
   - **P1**: math semantics (step 4): NaN-semantic `min` / `max` / `clamp` / `clamp01`, `max_by` ties and NaNs, the
     float `Sum` seed, casts, `ceil` at exact multiples ±1 ulp. Identical to the Python model on three targets, at
     both precisions.
   - **P2**: `_jnt_fmod` against Python's `math.fmod` on 10⁶ arguments (huge, subnormal, ±0, both signs, exact
     multiples of the period), and the zeitgeber's fast path against its fallback.
   - **P3**: the primitives. `vendor_crmath.py --check` and `cr_verify.py --quick` on three targets. For the f32
     narrowing: run `expf`, `log1pf`, `sinf` and `cosf` over **all 2³² binary32 inputs** on x86_64 and list every
     argument whose f64 result is an f32 midpoint. Each listed argument is checked against MPFR in Python and becomes
     a golden row; aarch64 and PE run the list plus a seeded 10⁷ sample. `powf` gets a dense MPFR sweep over jantu's
     argument ranges. The cost of each per call.
   - **P4**: slices and options: strided `JntInstinct` arrays, `JntInfluence` records, out-pointer payloads (never a
     small struct in a `Result`, §1.2).
   - **P5**: soorat memory: `SwarmField` at `MAX_CELLS` and one past it, the out-of-memory path returning
     `JNT_ERR_OUT_OF_MEMORY`, and 10⁴ build-and-drop cycles with zero heap growth after warm-up (D8).
   - **P6**: the f32 table (§3.2) for every stateful update and slow rate, at `dt` 1/60, 1/30, 0.1 and 1, in both
     tiers. This is ADR 005's evidence.
   - **P7**: JSON. Read 1.x documents (f32 text, enums as strings, `JantuError`'s tagged form, out-of-range
     `DriveLevel` and the D11 types); write serde_json's f32 text byte for byte with `fmtf.cyr`'s f32 printer and its
     f64 text for the f64 tier; confirm u64 `owner_id`s at and above 2⁶³ survive bayan (rasayan's open i64-range
     addendum).
   - **P8**: float hygiene on this toolchain (rasayan p12): literals, exponent-free constants, signed zeros, no FMA
     contraction in either Cyrius or Python, at both precisions.
   - **P9**: cost: a skeleton `stress_recover` in the f32 tier against Rust's 20 ns; `#inline` on the clamp helpers.
   - **P10**: platforms (D10): build `[lib]` for bare-metal ELF and AGNOS userspace and list which stdlib leaves are
     missing there.
   - **P11**: the transform (§0.3): `stress` hand-written in f32, `gen_f64.py` writes its f64 twin, tests and bench,
     and both tiers pass their golden rows on three targets.
10. **Draft upstream issues** found by the probes in `docs/development/issues/` (§10), for the maintainer to file.

**M0 gate:** `cyrius build` and `cyrius bench` run; the harness runs on 0 modules with no warnings; `gen.py --check`,
`vendor_crmath.py --check`, `gen_f64.py --check` and the digests agree; `lint`, `fmt --check` and `audit` are clean;
ADRs 001–005 are written.

---

## 6. Parity policy

### 6.1 Classes

Each class applies to both tiers, against that tier's reference (§3.1).

| Class | Tolerance | jantu examples |
|---|---|---|
| **A, exact** | bit-identical; equal integers, codes and bytes | constants and generated defaults; enum values (`select_threat_response`, life stages, courtship phases, migration strategies); `JNT_ERR_*` codes; booleans (`hamiltons_rule`, `should_pursue`, `quorum_reached`, `should_alarm_call`, `is_distressed`); the `dominant_instinct` index; soorat grid dimensions and counts; JSON and Debug text |
| **B, arithmetic** | ≤ 2 ulp, expected 0 | `+ − × ÷ √` only: the game-theory payoffs and ESS, kin and Hamilton terms, contagion, coevolution, territory, hierarchy contests, `food_share`, `apply_stressor`, `behavioral_impact`, `genome_fitness`, `crossover`, `group_cohesion`, the zeitgeber arithmetic, the vigilance and dilution `sqrt` terms, soorat's density and velocity averages |
| **C, transcendental** | **0 ulp** against the MPFR-evaluated reference at the tier's precision | every `exp` (stress, habituation and memory decay, `social_recognition`, hunt success, the signal sigmoid, the bridge's temperature curve), `ln_1p` (mating competition, the refuge penalty), `cos` (activity level), `sin` (the seasonal pulse), `powf` (Kleiber scaling, migration cost) |
| **D, iterative** | relative ≤ 1e-12 | only where an ADR names a path that cannot be transcribed bit for bit. None are planned: jantu has no solver |
| **T, trajectory** | the full state at chosen frames, bit for bit | `StressState`, `StimulusResponse`, `MemoryTrace` and `CircadianClock` runs at `dt` from 1/60 to 100, under scripted stressors, exposures and reinforcements; bhava's sessions |
| **F, functional (measured)** | none gated: maximum error per row family, plus every discrete flip | (1) the f32 tier against 1.2.0's bits as `libm_model.py` models them: identical except rows downstream of a glibc misrounding, each listed in ADR 005. (2) The f64 tier against the f32 tier: the precision gained, every flip (a threshold crossing, an underflow to zero, a different threat response or dominant instinct) and the §3.2 stalls |

- **A zero carries the reference's sign** in every class.
- **Never widen a class to make a row pass.** A failure is a port defect, an upstream defect (draft the issue), or a
  spec defect (the port does it right, with an ADR 002 row).
- **Test every branch point on both sides:**
  - the `1e-6` underflow-to-zero in stress and memory; `is_distressed` (0.7), `is_chronically_stressed` (0.6) and
    `is_accessible`;
  - the zeitgeber at ±half a period, its fast path and its `fmod` fallback, and `period ≤ 0` or non-finite;
  - `migratory_urge` at every `day_of_year % 365` range edge and around the seasonal pulse's zeros (days 0 and
    182.5) and peaks (days 91.25 and 273.75);
  - `axis_cells`: `cell_size` ≤ 0 or NaN, inverted or non-finite extents, `ceil(extent / cell)` at `MAX_CELLS` ±1,
    `nx · nz` overflow and the cap; agents at the grid's edges and outside it;
  - `clamp01` and the clamped newtypes on NaN, ±inf and ±0; `body_mass_kg` NaN, 0 and negative; negative hunt
    difficulty; `food_share` at `u32::MAX`; `quorum_reached` at `total = 0`;
  - `max_by` ties, NaN priorities and empty inputs; float sums of empty slices;
  - in the f32 tier, every literal D9 flags as double-rounding, and every `crf32` midpoint argument P3 lists that
    falls in a function's range.

### 6.2 Functional parity with Rust

This is how "Rust is the functionality parity" is proven without running Rust:

- **Surface parity.** `scripts/surface_parity.py` reads `rust-old/src` as text. Every `pub fn`, method, const, type
  and enum member has an f32-tier counterpart or an ADR 002 row. It is gated. At 2.1.0 it also checks that every
  f32-tier function has its f64 twin.
- **The Rust test ledger.** `scripts/rust_test_ledger.py`: every unit, integration and doc test is ported into an
  f32-tier `.tcyr` suite, or folded into golden rows with the ledger naming the rows. It is gated: **363 of 363** at
  M7 (252 unit, 6 integration, 105 doc). The f64 tier runs the same suites, transformed.
- **Reference scenarios** from the literature jantu implements, carried from 1.2.0's tests and run in both tiers as
  `.tcyr` tests plus class B, C and T rows: Hamilton's rule (Hamilton 1964); the hawk–dove ESS at V/C (Maynard Smith
  & Price 1973), the war of attrition, bourgeois and producer–scrounger payoffs; Holling type II and the marginal value
  theorem (Charnov) with giving-up densities (Brown); optimal diet (MacArthur & Pianka 1966); the landscape of fear
  (Laundré, Brown); Kleiber's ¾ scaling; dual-process habituation (Groves & Thompson); allostatic load (McEwen &
  Stellar 1993); Zahavi's handicap; emotional contagion (Hatfield); quorum sensing; and 1.2.0's two-peak migration and
  zeitgeber wrap.
- **Consumer call shapes.** bhava's `compat.rs` conversions and the sessions behind them get rows, as do the four
  examples' outputs (`docs/examples/*.expected`).

---

## 7. Milestones

Every milestone ends with the full gate run:

- `cyrius build` on every bundle; `cyrius test` and `test --bounds` with no warnings.
- The full corpus on ELF, PE and aarch64 through `scripts/gates.sh`; `cyrius bench` against the Rust record.
- `vet`, `lint`, `fmt --check`, `doc --check` and `audit`; `coverage --exec` at 80% or more.
- `fuzz --poison --bounds` on every reader of untrusted input: the JSON decoders, `JANTU_LOG`, and the soorat builders'
  float inputs.
- `distlib --all` and `--check`; `deps --locked`; `vendor_crmath.py --check`.
- `gen_f64.py --check`, and the generated f64 files compile (from M1; their golden rows are gated from M8).
- Surface parity and the test ledger (§6.2); the milestone's range-edge sweep and its JSON and Debug writers.
- The CHANGELOG and `state.md`.

| Milestone | Modules | Key work | Golden grid (minimum) |
|---|---|---|---|
| **M1 Foundation** | math, error, logging, constants, json / fmtf | the vendored primitives, the five `crf32` functions and the NaN-semantic helpers, `_jnt_fmod`, `_jnt_f32_to_usize`; `JNT_ERR_*`; `jnt_log_init` / `try_init`; serde_json's f32 and f64 text; generated constants and defaults | each primitive over jantu's ranges plus `cr_verify.py --quick` and P3's midpoint list; the helpers over NaN, ±inf, ±0; 9k+ floats' JSON text at each precision; every `JANTU_LOG` form |
| **M2 Drives and state** | instinct, survival, stress, habituation, memory | the clamped newtypes with validating reads; `dominant_instinct` (D11); threat-response selection; the four stateful updates; the D11 clamps for `MemoryTrace` | single steps over each field's edges; stress, habituation and memory sessions at several `dt` (T); `max_by` ties and NaNs; bhava's instinct, stress, memory and habituation shapes |
| **M3 Social and group** | social, contagion, kin, pack, swarm, territory, signals | hierarchy contests and cohesion; contagion and `aggregate_pressure`; Hamilton's rule and alarm calls; hunt success and the closed-form `food_share`; pheromone path choice and quorum; territorial response; signal range and detection | seeded grids plus edges per function; empty, single and tied slices; `u32::MAX` group sizes; bhava's signal, hierarchy, contagion and territory shapes |
| **M4 Ecology and life history** | foraging, landscape, gametheory, coevolution, mating, genetics, lifecycle | prey choice, MVT, vigilance; risk and refuge; the payoff and ESS family (D11's `bourgeois_payoff`); arms races and functional responses; mate choice and selection pressure; inheritance, crossover, fitness; Kleiber scaling | the reference scenarios (§6.2); each formula over its parameter edges; the `&[f32; 5]` arguments; bhava's genome shape |
| **M5 Rhythms, movement and bridges** | circadian, migration, bridge | activity patterns, drive modifiers, the zeitgeber with `_jnt_fmod`; migratory urge, the two-peak pulse and energy cost; the bridge's conversions | 24 h and 365-day waveforms at fine steps; entrainment over days (T); every bridge over its inputs' edges, including the −10 °C / 50 °C cut-offs; bhava's circadian shape |
| **M6 Visualization** | soorat | the five structures, freelist-owned, built into caller storage; `SwarmField::from_agents` with the cap, the checked product and the out-of-grid rules; DCE confirmed to drop them from a consumer that never calls them | grids from 1 to `MAX_CELLS` cells; agents inside, on and past every edge; non-finite inputs; P5's soak; JSON of every structure |
| **M7 Release 2.0.0 (f32 tier)** | all | the 6 integration tests; the test ledger at 363 of 363; the surface diff at zero; `docs/benchmarks-rust-v-cyrius.md` with 56 twins; the 4 examples as `docs/examples/*.cyr` plus `.expected`; `docs/guides/migration-2.0.md` (§4.3, the bits-in-an-`i64` returns, D4 names); README, usage guide and architecture overview rewritten for Cyrius; `VERSION` 2.0.0 | the full f32 corpus green on ELF, PE and aarch64; class F (1) report in ADR 005 |
| **M8 Release 2.1.0 (f64 tier)** | all, generated | every module's f64 twin, tests and benches from `gen_f64.py`; the f64 primitives exposed as `_jnt64_cr_*`; `[lib.f64]` and `[lib.dual]`; f64 JSON and Debug text; the class F (2) report with P6's stall table in both tiers; `docs/guides/precision.md` (which tier to choose); `VERSION` 2.1.0 | the full f64 corpus (`gen.py --prec 64`) green on ELF, PE and aarch64, gated at 0 ulp; both tiers linked together through `[lib.dual]` |

Order: M1 first; M2–M6 in any order after it (no module depends on another). M2 goes first among them because bhava
uses its types most and its stateful updates set up the trajectory harness the later milestones reuse. M7 ships the
f32 tier; M8 follows as an additive release. Each milestone splits into verified parts, a module per part (CLAUDE.md
task sizing).

---

## 8. Rust → Cyrius mapping

### 8.1 Math functions

| Rust (f32) | Call sites | f32 tier | f64 tier | Class |
|---|---|---|---|---|
| `exp` | 10: stress 2, habituation 2, memory 3, pack, signals, bridge | `_jnt_cr_expf` (`crf32` over vendored `exp`) | `_jnt64_cr_exp` | C |
| `ln_1p` | 3: mating 2, landscape | `_jnt_cr_log1pf` | `_jnt64_cr_log1p` | C |
| `cos` | 3: circadian activity patterns | `_jnt_cr_cosf` (soorat's) | `_jnt64_cr_cos` | C |
| `sin` | 1: migration's seasonal pulse | `_jnt_cr_sinf` | `_jnt64_cr_sin` | C |
| `powf` | 2: Kleiber scaling, migration energy cost | `_jnt_cr_powf` | `_jnt64_cr_pow` | C |
| `sqrt` | 3: bridge, foraging, landscape | `f32_from(f64_sqrt(f32_to(x)))` (correctly rounded) | builtin `f64_sqrt` | B |
| `ceil` | 1: soorat `axis_cells` | through f64, exact | builtin `f64_ceil` | A |
| `x % m` then `+ m` (`rem_euclid`) | 1: the zeitgeber's fallback | `_jnt_fmod` (exact, `UPSTREAM(L2)`), narrowed exactly, then the f32 add | `_jnt_fmod`, then the f64 add | A for the `fmod`, B for the add |
| `min` / `max` / `clamp` | 116 | `_jnt_min` / `_jnt_max` / `_jnt_clamp` with Rust's NaN semantics | `_jnt64_*` | A |
| `clamp01` (`x.max(0.0).min(1.0)`) | 4 | `_jnt_clamp01` (NaN → 0) | `_jnt64_clamp01` | A |
| `is_finite`, `is_nan` | 4, 2 | bit tests on the 32-bit pattern | on the 64-bit pattern | A |
| `abs` | 1 | `x & 0x7FFFFFFF` | builtin `f64_abs` | A |
| `as usize` from floats | 2 | `_jnt_f32_to_usize`, saturating like Rust's cast (NaN → 0) | `_jnt64_f64_to_usize` | A |
| `as f32` from integers | 14 | `f32_from(f64_from(n))` (one rounding: `f64_from` is exact below 2⁵³) | `f64_from(n)` | A |
| `TAU`, `PI` | 2, 2 | `0x40C90FDB`, `0x40490FDB` as typed globals | the binary64 constants | A |
| `iter().sum()` | 4: swarm, genetics 2, social | a left-to-right f32 loop seeded as Rust's `Sum` (P1) | the same in f64 | B |
| `max_by(partial_cmp…unwrap_or(Equal))` | 3 | a loop keeping the last of equal maxima; D11 changes only `dominant_instinct`'s NaN rule | the same | A |

### 8.2 Libraries

| Rust | Cyrius |
|---|---|
| `serde` + `serde_json` | hand codecs: bayan's value tree to read, `str_builder` + vendored `fmtf.cyr` (f32 and f64 printers) to write (D6) |
| `thiserror` | `JNT_ERR_*`, `jnt_error_name` / `_message` (D7) |
| `tracing-subscriber` | sakshi + `lib/log.cyr`, `JANTU_LOG` (D12) |
| `libm` / glibc's f32 functions | the vendored correctly rounded f64 primitives, narrowed by `src/crf32.cyr` (§8.1) |
| `criterion` | `cyrius bench` (`*.bcyr`), all 56 Rust benchmarks twinned in the f32 tier; the f64 tier's twins generated |

### 8.3 Types and idioms

| Rust | Cyrius |
|---|---|
| plain-data structs with pub fields (`StressState`, `Instinct`, `PreyItem`, `FitnessTraits`, …) | `Jnt*` structs with f32 fields (`Jnt64*` with f64); JSON and Debug writers per type |
| `fn update(&mut self, dt)` | `jnt_<type>_<method>(p, dt)` through a pointer; every call result bound to a local before a field store |
| `fn f(…) -> f32` | `fn jnt_f(…): i64` returning the bits; callers write `var r: f32 = jnt_f(…);` (Cyrius refuses `: f32` returns, L6) |
| `impl Default`, `new()` | `jnt_<type>_default(out)` / `jnt_<type>_new(out, …)`, filled from generated constants |
| `DriveLevel(f32)`, `HierarchyPosition(f32)` | `JntDriveLevel { v: f32 }`, `JntHierarchyPosition { v: f32 }`; constructors and readers clamp with `_jnt_clamp01` |
| unit enums | `JNT_<ENUM>_<VARIANT>` integer members, append-only, shared; returned as i64 |
| `JantuError` | `JNT_ERR_*` codes (D7) |
| `&[T]`, `&[(f32, E)]`, `&[f32; 5]` | (pointer, count), `JntInfluence` arrays, `f32[5]` pointers (D8) |
| `Option<T>` returns | presence plus out-pointer; an index or −1 |
| `Vec<T>`, `String` (soorat) | freelist-owned strided buffers and `Str` (D8) |
| iterator chains and closures | explicit loops in the source's order |
| `u32` / `u64` / `usize` parameters | i64, saturated into the Rust range (D9) |
| f32 literals | `f32_from(<decimal>)`, typed f32 locals or globals, or generated bit patterns (D9) |
| `#[must_use]`, `#[inline]` | `#must_use` (and `#pure` where it holds) directly above a `fn`, never above a `var` or `const` |

---

## 9. Performance expectations

- **The Rust column** is the 1.2.0 record (56 benches, 2026-12-01, this host). It is not re-run.
- **Cyrius twins** do the same work as each criterion bench, measured pinned at each milestone, with both columns in
  `docs/benchmarks-rust-v-cyrius.md`. Where Rust's bench measured an inlined constant (0 ns), the twin's number stands
  on its own. At 2.1.0 the f64 tier's generated twins get a third column.
- **Expect a few ns to tens of ns** for arithmetic functions and **40–70 ns** for functions with a correctly rounded
  `exp` or `pow`; `SwarmField::from_agents` at 1,000 agents is dominated by the grid allocation (§3.4, D8).
- **A slow row is a finding to file with its numbers, not a gate.** Bit-identical speedups are in scope; anything that
  changes a value is not.

---

## 10. Upstream requests and the conversion ledger

**Where each stands at 2.2.0** (2026-12-24, cyrius 6.7.24). The entries below are as they were drafted, at 6.7.18:

| Row | Status | What jantu did |
|---|---|---|
| L1, the correctly rounded tier | cleared by cyrius 6.7.19 (ganita 1.5.0) | the vendored copies are gone; `src/crf32.cyr` calls ganita at both widths and keeps its binary32 fast paths |
| L2, an exact `fmod` | cleared by 6.7.21 | `_jnt_fmod` and `_jnt64_fmod` call `lib/math.cyr` |
| L3, the Rust-shaped float surface | cleared by 6.7.21 | `f32_fmod`, `f64_fmod` and `f32_from_i64` taken; jantu's `min`, `max` and `clamp` stay, since they inline and answer two NaNs as Rust does |
| L4, a WASM target | **open** | none to build; the request is a draft to file |
| L5, `f32` generics | cleared by 6.7.21 | the f64 tier stays generated (`roadmap.md`) |
| L6, `: f32` returns and constants | cleared by 6.7.23 | the public signatures stay until the next major version (`roadmap.md`) |
| L7, bayan's tree gaps | cleared by 6.7.19 (bayan 1.11.2 and 1.11.3) | the pre-pass is gone |
| L8, Grapheme_Extend | **open** | `src/ucd.cyr` stands in, now from Unicode 18.0.0 (52 ranges); the request is a draft to file |
| L9, exponents past six digits | cleared by 6.7.20 | the rewrite is gone |
| L10, decimal to binary32 | cleared by 6.7.23, and bayan 1.11.2's number places | the reader calls `f32_parse_n` on the number's text |
| L11, `vec` aborts past its bound | cleared by 6.7.21 | the guard on a document's size is gone |
| L12, shortest digits and derived Debug | cleared by 6.7.23 | `lib/float_text.cyr` prints; jantu's public Debug writers stay |
| L13, `{:.N}` | cleared by 6.7.23 | `docs/examples/show.cyr` calls `fmt_f32_fixed_buf` |
| `#inline` on small helpers | cleared by 6.7.23 | the clamps, `min`, `max` and the saturating helpers inline |

Confirm each at 6.7.18 before drafting, and link the existing issue or proposal where one is open:

- **L1: a shared correctly rounded math tier** (ganita's open issue), **with a binary32 tier** built by the `crf32`
  method. jantu would otherwise carry another private copy, after impetus, kimiya, ushma, rasayan, pramana and soorat
  (and mastishk's planned one). jantu adds `log1p`, `sin`, `expf`, `log1pf`, `sinf` and `powf` to the set it must
  cover.
- **L2: an exact `f64_fmod` / `f64_rem_euclid`.** mastishk's proposal is already in cyrius
  ([`2026-12-02-exact-f64-fmod-and-rem-euclid.md`](../../../cyrius/docs/development/proposals/2026-12-02-exact-f64-fmod-and-rem-euclid.md));
  jantu adds itself as a second user rather than drafting another.
- **L3: the Rust-shaped float surface** (rasayan's addendum to I/2026-11-11-f64-min-max-drop-nan-only-as-first-operand):
  NaN-correct `min` / `max`, `is_nan`, `is_finite`, public `log1p`, and a saturating unsigned conversion, for f32 as
  well as f64.
- **L4: a WASM target** (D10), filed as a request with jantu's 1.x WASM support as the use case. Never a blocker.
- **L5: `f32` as a generic type argument.** It would let one generic source serve both tiers and retire
  `gen_f64.py`. New; drafted at M0.
- **L6: `: f32` return types and `f32` constants.** jantu joins soorat's open issue
  (I/2026-11-15-f32-returns-consts-and-f16) as another requester. It would remove the bits-in-an-`i64` return shape
  from jantu's public API; jantu would then add typed wrappers alongside, keeping the `i64` forms until a major
  release.
- **L7: bayan's tree gaps** (P7, port-parity.md §4). bayan 1.11.1 refuses a document holding an integer at or above
  2⁶³ (a u64 `owner_id`), reads `-0` as +0, accepts a raw control byte in a string, and reads `1e400` as ±inf. Each
  is an open bayan issue with sections from impetus, ushma, bijli, soorat and pramana; jantu adds its own. M1's
  readers take pramana's pre-pass (`pramana/src/json.cyr` `_pmn_json_lift`, its ledger L11) as `_jnt_json_lift`
  (`UPSTREAM(L7)`), and refuse a non-finite number, so every document reads as 1.x reads it.
- **L8: Unicode's Grapheme_Extend in `lib/unicode`** (M1 part 1). Rust's `{:?}` of a str escapes every
  Grapheme_Extend char, and `lib/unicode` has the general category but not that property. `src/ucd.cyr` holds the 49
  ranges outside Mn and Me, generated from a committed extract of Unicode 17.0.0's DerivedCoreProperties.txt
  (`UPSTREAM(L8)`). jantu joins mastishk's draft as a second user.
- **L9: the f64 parse cuts an exponent past six digits** (M1 part 3; cyrius
  I/2026-11-17-f64-parse-drops-exponent-digits-past-six). `"0."`, 999,700 zeros and `"1e1000000"` is exactly 1e299 and
  reads as 0.0. The pre-pass rewrites such a number with a small exponent (pramana's `_pmn_json_big_exp`, its L16, as
  `_jnt_json_big_exp`). jantu has nothing to add to the issue.
- **L10: no decimal → binary32 parse, and bayan keeps no number's text** (M1 part 3; cyrius
  I/2026-11-12-no-f32-decimal-parse, bayan I/2026-11-12-json-tree-number-keeps-no-source-text). The f32 reader narrows
  bayan's binary64 and, where that is exactly a binary32 midpoint, compares the number's text with it exactly, finding
  the text by the number's place in the document (pravash's `_pv_jr_f32`, its L15). jantu adds itself as a second user
  with its numbers (`docs/development/issues/`).
- **L11: `vec` keeps its outgrown buffer and aborts** (rasayan's addendum, cyrius
  I/2026-11-11-vec-keeps-outgrown-buffer-and-aborts). `vec_push_a` ends the process when a vec would double past
  `VEC_CAP_MAX`, so `_jnt_json_open` refuses a document whose arrays could (pramana's guard, its L13, with its 2.0.1
  fix). soorat's buffers are freelist-owned (D8) and never meet it.
- **L12: no shortest-digit printer in Rust's forms, and no derived Debug** (cyrius
  I/2026-11-13-derive-debug-and-shortest-float-digits, pravash's, with pramana's section). `src/fmtf.cyr` (selah's
  printer, vendored at M0 part 3) and `src/debug.cyr`'s f64 Debug form and layout helpers (M1 part 4) stand in; every
  type writes its Debug by hand (D13). jantu adds its case: 53 derives in two tiers, and the f64 Debug form the
  vendored printer lacked.
- **L13: `fmt_float_buf` is not Rust's `{:.N}`** (M7 part 1; cyrius
  I/2026-12-03-fmt-float-buf-is-not-rusts-fixed-precision, sharira's). The four examples print 85 f32 values with a
  precision, 6 of them at `{:.0}`. There the stdlib writes a point and rounds every exact k + 0.5 down to k (1.5 →
  `1.0`). `fixed` in `docs/examples/show.cyr` stands in: exact, half to even, from the f32's significand. jantu's
  addendum corrects the issue's "no value is wrong" with the measurements; the library never formats with a precision.
- **Struct-copy and inlining costs** (I/2026-11-02-memcpy-memset-byte-loops…, I/2026-11-11-inline-refuses-small-numeric-helpers):
  add P9's numbers as an addendum. M4 added the hot paths' (2026-12-03): 6.7.18 refuses `#inline` on all four clamp
  helpers; the clamps written in place halve `trait_pressure` and `crossover` (`docs/benchmarks-rust-v-cyrius.md`).
- Anything P0–P11 find.

A stand-in is marked `UPSTREAM(Ln)` in its source file. Only L8's is left (`src/ucd.cyr`, and `gen.py`, which writes
it).

---

## 11. Risks

| Risk | Mitigation |
|---|---|
| The Python model and the port share a misreading (no Rust run to catch it) | Every Rust test is ported, 105 doc examples included (363); the §6.2 reference scenarios; `mpfr_ref.py --check`; class F (1) against glibc-modelled 1.2.0 bits, which should agree on every row a misrounding does not touch; models written from the Rust text, not from the Cyrius module |
| A consumer binds an f32 result (an `i64` of bits) to an untyped or f64 variable and reads garbage silently | the migration guide, getting-started guide and every example bind `var r: f32`; L6 would remove the shape |
| An f32 copied into an f64 without `f32_to` (silent) | only inside the math shims, by convention; P0 pins the behaviour; review rule in `CLAUDE.md` |
| The f64 tier drifts from the f32 source, or the transform mistranslates | `src/f64/` is generated and never edited; `gen_f64.py --check` in every gate from M1; the f64 tier's own golden rows from M8; P11 before any module |
| A literal double-rounds on its way to f32 | `rustsrc.py` checks every literal against MPFR at 24 bits; flagged ones become bit patterns and golden rows (D9) |
| A `crf32` midpoint case mishandled | P3's exhaustive enumeration over all 2³² inputs for the one-argument functions; each midpoint argument is a golden row |
| P6 finds a slow process §3.2 missed, or a discrete flip | P6 runs before any module; each finding is an ADR 005 row before M1 |
| Class T amplifies any 1-ulp difference over long runs | Transcribe operation for operation, with no algebraic "simplifications". Neither Cyrius nor Python contracts to FMA; P8 confirms it |
| Order-sensitive reductions (`max_by`, float sums) transcribed in a different order | P1 pins the semantics; rows with ties, NaNs and empty inputs in every milestone that has one |
| Toolchain defects, especially the silent ones: a call result stored into a field, closure-captured floats, small-struct `Result` payloads | the §1.2 rules written into `CLAUDE.md` at M0 step 2; probes P0, P1, P4 and P8 before any module; no closures and no struct payloads in `Result` |
| The vendored math outgrows jantu (§3.4) and drifts from its sources | `vendor_crmath.py --check` against kimiya's and pramana's tags in every gate run; L1 retires it (retired in 2.2.0) |
| No Cyrius WASM target | D10: an ADR 002 row and L4; consumers that need WASM stay on 1.2.x meanwhile |
| bhava stays on Rust 1.2.x | D14: the spec is unaffected; bhava's own port decides its move |
| Python effort | rasayan's `gen.py` is 2,755 lines for a library 3.9× jantu's size; most jantu functions are one formula, one model serves both precisions, and `gen.py`'s shared generators cover the four stateful types |

---

## 12. After 2.0.0

- **2.0.x** (no API change): delete `rust-old/` (the maintainer); retire `surface_parity.py` and `rust_test_ledger.py`
  (their records stay); move the zugot recipe (`marketplace/jantu.cyml`) from the Rust crate to the Cyrius bundle
  (done: the recipe installs 2.1.0's bundles);
  follow the upstream drafts; bit-identical performance work; a deprecation notice for crates.io 1.2.x.
- **2.1.0**: the f64 tier (M8).
- **2.2.0**: the move to cyrius 6.7.24, which took the number the model changes were planned under (§10).
- **2.3.x**: the model-change backlog (D11): habituation's sensitization ceiling, the temperature cut-off taper. A
  benchmark regression gate against the Cyrius record.
- **2.4.x onward**: the roadmap's Future list: boids and flocking, play, thermoregulation, parasite manipulation, the
  ideal free distribution, producer–scrounger dynamics, sleep and torpor, coalitions and reciprocal altruism,
  behavioural hysteresis, batched SIMD updates (Cyrius has `f32v4` / `f32v8`), and kiran and joshua integration
  guides.

---

## 13. Tracking

| Milestone | Status | Golden rows | Rust tests ported | Bench twins | Notes |
|---|---|---|---|---|---|
| M0 Prep + scaffold + tooling + probes | part 1 done 2026-12-02 (steps 0–3: freeze checks, `cyrius port`, repairs, ADRs 001–005, manifest; `cyrius audit` clean). Part 2 done 2026-12-02 in bites 2a–2c (steps 4–7): the math check (p0, 108 lines byte-identical to mastishk's); `golden.py` with the `g:` token, `mpfr_ref.py` at 24 and 53 bits, `rustsrc.py`, `gen.py`, digests; `src/mathx.cyr` (both tiers); `vendor_crmath.py` (kimiya's exp/pow/sin/cos and the accurate-path internals, pramana's log1p) and `src/crf32.cyr` (binary32 by narrowing with the midpoint tie-break; f64 wrappers); `src/constants.cyr`; the harness with binary32 ulps; `gen_f64.py` (self-test, `--check`); `[lib]` and `dist/jantu.cyr`; CI's reference steps. Part 3 done 2026-12-02 in bites 3a–3e (steps 8–10): `scripts/gates.sh`; `cr_verify.py`; the probes P0–P11 (`scripts/probes/run.sh`, port-parity.md §4); P3's exhaustive midpoint scan (`f32_midpoints.tsv`, the golden `midpoints` module); P6's tables in ADR 005; `src/fmtf.cyr` (`vendor_fmtf.py`); 11 upstream drafts (`docs/development/issues/`) | constants 17, math 13,430 (A 6,690 · B 442 · C 6,298, both tiers), midpoints 32 (C): **13,479 ok** on x86_64 ELF, `--bounds`, PE and aarch64, one summary line on all four | — | — | crates.io reverse dependencies: bhava, kiran. No float literal double-rounds (D9). P2: the zeitgeber's fast path is load-bearing (5.9%). P7: four bayan gaps, read through pramana's pre-pass (L7). P10: bare metal takes the math core and the pure functions |
| M1 Foundation | part 1 done 2026-12-02: `src/error.cyr` (the codes, `JntError` with its Display and Debug, a str's Debug), `src/ucd.cyr` (L8), `tests/error.tcyr`, `tests/math.tcyr`, `surface_parity.py`, `rust_test_ledger.py` (doc tests included), the error benches and the benchmark record. Part 2 done 2026-12-02: `src/logging.cyr` (`JANTU_LOG`, init once, `JNT_ERR_ALREADY_INITIALIZED`), `logging_xcheck.py`, `tests/logging.tcyr`, the fuzz harness. Part 3 done 2026-12-02: `src/json.cyr` (writers into caller buffers; the pre-pass, the document, serde's readers; the exact f32 read), `src/fmtf.cyr` in `[lib]`, `JantuError`'s codec, `json_xcheck.py`, `tests/json.tcyr`, the readers fuzzed, `gen_f64.py`'s shared names. Part 4 done 2026-12-02: `src/debug.cyr` (the f32 and f64 `{:?}` forms, core::fmt's struct, tuple and list builders), `debug_xcheck.py`, `tests/debug.tcyr`. **M1 done** | error 1,101, logging 140, json 42,177, debug 25,342 (A): **82,239 ok** on x86_64 ELF, `--bounds`, PE and aarch64 | 9 of 9 (7 unit, 2 doc) | — (no Rust bench; 15 Cyrius-only rows) | `JantuError` ports as a value with its text (ADR 002 row 2). `jantu=<level>` sets nothing the host sees, as in Rust (row 13); the 59 read forms match Rust's filter. The JSON models agree with 31,972 rows serde_json wrote and decided (port-parity §6); an f32 reads as the binary32 nearest its text, midpoints included (L10). The Debug models agree with rustc's recorded text: 9,436 floats, 49 structs in both forms, 12,030 Display values (port-parity §7) |
| M2 Drives and state | part 1 done 2026-12-02: `src/stress.cyr` (the first f32-tier module) with `src/stress_shared.cyr`, its generated f64 twin and suite (`tests/f64/`), the struct and enum codec helpers, `gen_f64.py --build` in the gates. Part 2 done 2026-12-02: `src/instinct.cyr` with its shared and generated data files (every `Default` / `new` literal now generated), `dominant_instinct`'s D11 NaN rule. Part 3 done 2026-12-02: `src/survival.cyr` (`select_threat_response` with `max_by` exactly), the first integration test. Part 4 done 2026-12-02: `src/habituation.cyr` (`expose` and `decay` exactly, the count saturated into u32's range, ADR 002 row 7; `expose`'s clamp by a parameter without Rust's panic, row 18). Part 5 done 2026-12-02: `src/memory.cyr` (`reinforce` and `forget` exactly; the D11 clamp on read, ADR 002 row 11 as built; binary32's stall at a count of 27,958 kept in the f32 tier). The M2 exit done 2026-12-02: the reference scenarios (allostatic load, dual-process habituation: class T rows and suite tests in both tiers) and bhava 2.0.0's call shapes (`tests/golden/bhava.tsv`, `tests/bhava_compat.cyr`, bhava's tests in `tests/bhava.tcyr`). **M2 complete** | stress 5,791 (A 397, B 1,896, C 2,835, T 663), instinct 1,319, survival 4,781, habituation 9,585 (A 750, B 4,768, C 3,473, T 594), memory 8,881 (A 1,829, B 2,560, C 3,920, T 572), bhava 1,320 (A 121, B 954, T 245): **113,916 ok** on x86_64 ELF, `--bounds`, PE and aarch64 | **79 of 79** (stress 12 + 4 doc, instinct 12 + 8 doc, survival 6 + 3 doc, habituation 11 + 4 doc, memory 14 + 5 doc), and 1 integration test | 13 of 13 (stress, instinct, survival, habituation, memory) | Rust 3 / 20 / 2 ns, Cyrius 28 / 148 / 11 ns: two correctly rounded `expf` calls and clamps the compiler won't inline; `recover` 92 ns after the binary32 exp's fast path (P12: all 2³² arguments unchanged). instinct: Rust 0 / 1 / 4 ns, Cyrius 12 / 20 / 46 ns, the call shape alone. survival: Rust 2 ns, Cyrius 25 ns. habituation: Rust 5 / 5 / 0 ns, Cyrius 29–32 / 74–88 / 6 ns. memory: Rust 5 / 3 / 5 ns, Cyrius 24–25 / 58 / 86–87 ns (both at a load of 9). A module's precision-free part is a shared file (ADR 005 as built) |
| M3 Social and group | part 1 done 2026-12-03: `src/social.cyr` with `src/social_shared.cyr` (HierarchyPosition clamped on construction and read, the contest, `group_cohesion`'s sum from Rust's −0.0 seed over a `&[f32]`), the slice helpers `_jnt_at` / `_jnt_put` and their f64 twins, the integration test `social_dynamics`, bhava's `dominance_from_rank`. Part 2 done 2026-12-03: `src/contagion.cyr` with `src/contagion_shared.cyr` (`aggregate_pressure` as presence and `JntPressure`, `max_by` exactly; Susceptibility's D11 clamp on read), bhava's `mood_from_contagion` and `trust_from_cohesion` with `bhava::flow::` rows. Part 3 done 2026-12-03: `src/kin.cyr` with `src/kin_shared.cyr` (Relatedness a unit struct, `null` both ways; the group size saturated into u32's range). Part 4 done 2026-12-03: `src/pack.cyr` with `src/pack_shared.cyr` (the hunt's `expf`, the closed-form share, both sizes saturated). Part 5 done 2026-12-03: `src/swarm.cyr` with `src/swarm_shared.cyr` (Pheromone's position as three fields, serde's array; the path's sum from −0.0; the quorum's counts saturated). Part 6 done 2026-12-03: `src/territory.cyr` with `src/territory_shared.cyr` (the u64 owner as its word; decay's NaN-dropping floor), bhava's `mood_from_territorial`. Part 7 done 2026-12-03: `src/signals.cyr` with its shared and generated data files (the detection sigmoid's `expf`; Signal's D11 clamp on read), bhava's `mood_from_signal`. The M3 exit done 2026-12-03: the reference scenarios (Hamilton's rule with Haldane's thresholds and Sherman's alarm calls; emotional contagion after Hatfield; the double bridge and quorum sensing), class B and T rows and suite tests in both tiers. **M3 complete** | social 6,207 (A 631, B 5,576), contagion 5,064 (A 846, B 3,958, T 260), kin 3,845 (A 19, B 3,826), pack 2,600 (A 34, B 1,970, C 596), swarm 2,957 (A 152, B 2,580, T 225), territory 1,582 (A 103, B 1,383, T 96), signals 4,270 (A 481, B 1,290, C 2,499), bhava +692 (B; 2,012): **141,133 ok** on x86_64 ELF, `--bounds`, PE and aarch64 | **89 of 89** (social 8 + 3 doc, contagion 10 + 5 doc, kin 9 + 4 doc, pack 8 + 3 doc, swarm 7 + 5 doc, territory 5 + 2 doc, signals 13 + 7 doc), and the integration tests `social_dynamics`, `alpha_predator_hunts_successfully`, `swarm_decision_making` and `territory_lifecycle` | **14 of 14** | social: Rust 1 / 40 ns, Cyrius 7 / 278–284 ns (load 5); `_jnt_at` inlined, 1.65 times faster on the cohesion. contagion: Rust 2 / 26 ns, Cyrius 26–29 / 115–168 ns. kin: Rust 0 / 1 ns, Cyrius 6 / 26 ns. pack: Rust 5 / 1 / 1 ns, Cyrius 52–57 / 15–17 / 15–16 ns. swarm: Rust 3 / 1 ns, Cyrius 19–21 / 17–19 ns. territory: Rust 1 ns, Cyrius 15 ns. signals: Rust 1 / 6 ns, Cyrius 9 / 72–73 ns |
| M4 Ecology and life history | part 1 done 2026-12-03: `src/foraging.cyr` with `src/foraging_shared.cyr` (the diet and patch choices, the giving-up density, vigilance's saturated group and correctly rounded square root). Part 2 done 2026-12-03: `src/landscape.cyr` with `src/landscape_shared.cyr` (perceived risk on the correctly rounded `ln_1p`), bhava's `stress_from_landscape`. Part 3 done 2026-12-03: `src/gametheory.cyr` with `src/gametheory_shared.cyr` (`bourgeois_payoff` without its unused cost, D11). Part 4 done 2026-12-03: `src/coevolution.cyr` with `src/coevolution_shared.cyr` (TraitMatchup's reader clamping, D11). Part 5 done 2026-12-03: `src/mating.cyr` with `src/mating_shared.cyr` (both `ln_1p` terms on the binary32 log1p's fast path). Part 6 done 2026-12-03: `src/genetics.cyr` with `src/genetics_shared.cyr` and the generated `src/genetics_data.cyr` (HeritableTrait's reader clamping, D11; the `&[f32; 5]` arguments; the sums' −0.0 seed), bhava's `trait_seeds_from_genome`. Part 7 done 2026-12-03: `src/lifecycle.cyr` with `src/lifecycle_shared.cyr` (Kleiber's laws on the correctly rounded `powf`), the last integration test. The M4 exit part 1 done 2026-12-03: the contest, Kleiber and handicap scenarios (the hawk–dove ESS by replicator dynamics, the bourgeois ESS, the war of attrition, the producer–scrounger equilibrium, Kleiber's ¾ law with invariant heartbeats, Zahavi's handicap), rows and suite tests in both tiers. The M4 exit part 2 done 2026-12-03: the foraging scenarios (optimal diet and the zero-one rule, the marginal value theorem, giving-up densities on the landscape of fear, Holling's half-saturation). **M4 complete** | foraging 3,734 (A 236, B 3,498), landscape 2,241 (A 29, B 1,052, C 1,160), gametheory 3,573 (A 49, B 3,284, T 240), coevolution 4,003 (A 349, B 3,654), mating 2,487 (A 127, B 785, C 1,575), genetics 3,532 (A 329, B 3,203), lifecycle 3,002 (A 33, C 2,969), bhava +210 (B; 2,222): **163,915 ok** on x86_64 ELF, `--bounds`, PE and aarch64 | **113 of 113** (foraging 10 + 5 doc, landscape 9 + 5 doc, gametheory 13 + 6 doc, coevolution 13 + 7 doc, mating 12 + 6 doc, genetics 11 + 5 doc, lifecycle 6 + 5 doc), and `allometric_scaling_consistency`, the sixth of six integration tests | **20 of 20** (foraging, landscape, gametheory, coevolution, mating, genetics, lifecycle) | foraging: Rust 0 / 1 / 2 ns, Cyrius 8 / 16 / 37 ns. landscape: Rust 6 / 1 / 4 ns, Cyrius 139–147 / 24 / 24 ns, then `perceived_risk` 67–68 ns after the binary32 log1p's fast path (probe P13: all 2³² arguments unchanged). gametheory: Rust 1 / 1 / 2 ns, Cyrius 11 / 18 / 31 ns. coevolution: Rust 1 / 1 ns, Cyrius 24–26 / 14–15 ns. mating: Rust 1 / 9 / 1 / 4 ns, Cyrius 15 / 79 / 20 / 41 ns. genetics: Rust 4 / 5 ns, Cyrius 160–173 / 124–146 ns. lifecycle: Rust 5 / 5 / 5 ns, Cyrius 158–165 / 159–164 / 157–164 ns (the correctly rounded `powf`), then 96–97 ns after the binary32 pow's fast path (probe P14: every x at jantu's exponents and 2³⁰ pairs unchanged) |
| M5 Rhythms, movement and bridges | part 1 done 2026-12-03: `src/circadian.cyr` with `src/circadian_shared.cyr` and the generated `src/circadian_data.cyr` (the activity curve on the correctly rounded `cos`; the zeitgeber's fast path and full wrap on the exact `_jnt_fmod`), bhava's `alertness_from_activity`; part 2 done 2026-12-03: `src/migration.cyr` with `src/migration_shared.cyr` (the urge's two-peak pulse on the correctly rounded `sin`, the cost on `powf` at −0.3, the `u16` day saturated by `_jnt_sat_u16`); part 3 done 2026-12-03: `src/bridge.cyr` (the eight conversions; `[f32; 3]` behind a pointer and the footstep pair a record through an out-pointer, ADR 002 rows 4 and 5 as built; the radius's correctly rounded `sqrt`, the temperature curve's `exp`). The M5 exit done 2026-12-03: the reference scenarios (the daily activity waveform after Aschoff; entrainment to a light cycle with its phase angle and range after Pittendrigh & Daan; the two-peak migration after Gwinner), rows and suite tests in both tiers. **M5 complete** | circadian 5,586 (A 95, B 1,679, C 3,140, T 672), bhava +232 (B 36, C 196; 2,454), migration 2,979 (A 482, C 2,497), bridge 3,488 (B 2,654, C 834): **176,200 ok** on x86_64 ELF, `--bounds`, PE and aarch64 | **51 of 51** (circadian 15 + 4 doc, migration 15 + 6 doc, bridge 11) | **8 of 8** (circadian, migration, bridge) | circadian: Rust 2 / 5 / 2 ns, Cyrius 123–128 / 126–132 / 18–19 ns (the correctly rounded `cosf`), then 70–71 / 72 ns after the binary32 sin's and cos's fast path (probe P15: all 2³² arguments of each unchanged); migration: Rust 6 / 6 ns, Cyrius 72 / 107–108 ns (`sinf` and `powf` on their fast paths); bridge: Rust 3 / 0 / 1 ns, Cyrius 46 / 9 / 13 ns |
| M6 Visualization | part 1 done 2026-12-03: `src/soorat.cyr`'s `SwarmField` (freelist-owned buffers in caller storage, `jnt_swarm_field_drop`, Err(`JNT_ERR_OUT_OF_MEMORY`) on a failed allocation; `from_agents` with 1.2.0's cap, checked product and out-of-grid rules; ADR 002 row 6 as built), P5 through the module; part 2 done 2026-12-03: the four other structures and their elements (texts copied on construction, push as a move, `_drop`, the derived `_eq`; `src/soorat_shared.cyr`); part 3 done 2026-12-03: the JSON and Debug of all nine types (SwarmField's own list lengths, as 1.2.0's derive reads them), `scripts/dce_check.py` (a consumer that never calls soorat carries none of it). **M6 complete** | soorat 969 (A 638, B 331): **177,169 ok** on x86_64 ELF, `--bounds`, PE and aarch64 | **16 of 16** (15 unit, 1 doc); the ledger at 363 of 363 | **1 of 1** | Rust 7.07 µs, Cyrius 143 µs as transcribed, 126 µs with the `max_density` fold at occupied cells only (the same bits) |
| M7 Release 2.0.0 (f32 tier) | part 1 done 2026-12-03: 1.2.0's four examples as `docs/examples/*.cyr` on `dist/jantu.cyr` with `docs/examples/show.cyr` (core::fmt's text; its exact `{:.p}` the L13 stand-in), their output gated against gen.py's `.expected` by `scripts/examples.sh` (gates, CI), the examples in the test ledger. Part 2 done 2026-12-03: `docs/guides/migration-2.0.md`; the README, getting-started guide, architecture overview, CONTRIBUTING and SECURITY rewritten for Cyrius; `scripts/doc_snippets.py` (gates, CI) builds and runs every Cyrius block of them. Part 3 done 2026-12-03: class F (1), `scripts/oracle/libm_model.py` (glibc's five f32 functions in the models, the corpus and examples compared row by row), reported in ADR 005: 33 of 177,169 rows differ by 1–2 ulp on glibc 2.44, no flips. Part 4 done 2026-12-03: `scripts/bench_record.py` (56 of 56 twins, gated; the record's M7 table), `VERSION` 2.0.0, the CHANGELOG's `[2.0.0]` section. **M7 done: 2.0.0** | the 4 examples' output (125 lines), identical on the first run | 6 of 6 integration (ported at M2–M4); 363 of 363 in all (reached at M6 part 3); 4 of 4 examples | 56 of 56 | L13: `fmt_float_buf` at 0 decimals rounds every exact k + 0.5 down (port-parity §38) |
| M8 Release 2.1.0 (f64 tier) | done 2026-12-11: `gen_f64.py` writes `[lib.f64]` and `[lib.dual]` (`dist/jantu-f64.cyr`, standalone; `dist/jantu-dual.cyr`), the f64 benches (`tests/f64/jantu.bcyr`) and the f64 parity dispatchers from the split harness (`tests/parity_shared.cyr`, `tests/parity_tier.cyr`); `gen.py`'s module builders take the tier (`tests/golden/f64/`); `dce_check.py` builds consumers of both bundles; `fuzz_f64`; class F (2) on the port (`tests/precision.tcyr`, ADR 005 as built at M8); `docs/guides/precision.md`; surface parity's twin check; `VERSION` 2.1.0. **M8 done: 2.1.0** | f64 92,768 (A 13,367 · B 50,581 · C 25,498 · T 3,322), every row at 0 ulp: **92,768 ok** on x86_64 ELF, `--bounds`, PE and aarch64 beside the f32 tier's 177,611 (270,379 in all) | the 363, transformed (23 module suites in `tests/f64/`) | 56 of 56, generated, in the record's f64 column | the `_jnt64_cr_*` primitives were in `src/crf32.cyr` from M0; the binary32 primitives' exact-path benches moved to `tests/crf32.bcyr` (no f64 twin). f64 / f32 time: ≈1× for scalar arithmetic, 1.6–1.7× for the slice bodies, 1.3–2.4× where a body calls a transcendental (the binary32 fast paths have no binary64 counterpart), 1.5× for soorat's grid |

# Getting started with jantu

## Using the library

Declare jantu in your `cyrius.cyml` and include its bundle, `dist/jantu.cyr`:

```toml
[deps.jantu]
git = "https://github.com/MacCracken/jantu"
tag = "2.2.0"
modules = ["dist/jantu.cyr"]
```

For the f64 tier, take `dist/jantu-f64.cyr` instead (its names are `jnt64_*`, `Jnt64*` and `JNT64_*`, its floats
f64), or `dist/jantu-dual.cyr` for both tiers in one program; [`precision.md`](precision.md) says which to choose.

[`../examples/`](../examples/) holds four complete programs, the Rust crate's examples in Cyrius, each beside the
output it prints:

```sh
cyrius build docs/examples/basic.cyr build/examples/basic && ./build/examples/basic
```

Coming from the Rust crate 1.2.0? [`migration-2.0.md`](migration-2.0.md) maps its API onto this one.

## The shapes of the API

Each snippet below is part of a `main` that includes the bundle; `scripts/doc_snippets.py` builds and runs every one.

**f32 results.** jantu works in f32, as 1.2.0 did. Cyrius refused `: f32` as a return type when this API was made, so
a function that returns an f32 returns its bits in an `i64`: bind it to a typed `f32`, never to an untyped or `f64`
variable. Write literals as `f32_from(…)`, and give every f32 operator an f32 on its right:

```cyrius
var success: f32 = jnt_hunt_success_probability(6, f32_from(1.0));
var percent: f32 = success * f32_from(100.0);
```

**Records and methods.** A type is a record with Rust's fields; a method takes it by pointer and updates it in place,
as `&mut self` does. Assignment copies a plain record (soorat's types that own memory clone with
`jnt_<type>_clone` instead):

```cyrius
var stress: JntStressState;
jnt_stress_state_new(&stress);
var i = 0;
while (i < 5) {
    jnt_stress_state_apply_stressor(&stress, f32_from(0.6));    # a predator encounter
    i = i + 1;
}
var shaken: JntStressState = stress;                          # a copy, as stress.clone()
jnt_stress_state_recover(&stress, f32_from(10.0), f32_from(0.9));
var chronic: f32 = stress.chronic;
var immune: f32 = jnt_immune_function(chronic, stress.resilience);
```

**Slices** are a pointer and a count, over a typed array:

```cyrius
var distances: f32[4];
distances[0] = f32_from(5.0);
distances[1] = f32_from(8.0);
distances[2] = f32_from(3.0);
distances[3] = f32_from(6.0);
var cohesion: f32 = jnt_group_cohesion(&distances, 4, f32_from(100.0));
```

**Enums** are integer members, `JNT_<ENUM>_<VARIANT>`. A function that returns one returns an `i64`, and its Debug
writer gives the variant's name. Text goes into a buffer you own, through a builder (`jnt_sb_on`):

```cyrius
var hdr[24];
var buf[64];
var sb = jnt_sb_on(&hdr, &buf, 64);
var response = jnt_select_threat_response(f32_from(0.8), f32_from(0.6), f32_from(1.3), f32_from(0.9));
var n = jnt_threat_response_debug(sb, response);              # "Fight"
print(&buf, n);
println("");
```

**JSON and Debug.** Every type has serde_json's text and Rust's `{:?}` / `{:#?}`, byte for byte, so documents
written by 1.x load unchanged. A writer returns the length the whole text takes, which is above the buffer's capacity
when the text was cut. A reader returns a value-form `Result`:

```cyrius
var hdr[24];
var buf[256];
var sb = jnt_sb_on(&hdr, &buf, 256);
var food: JntMemoryTrace;
jnt_memory_trace_new(&food, JNT_MEMORY_TYPE_FOOD_SOURCE, f32_from(0.6), f32_from(0.7));
var n = jnt_memory_trace_to_json(sb, &food);
var loaded: JntMemoryTrace;
var t, code = jnt_memory_trace_from_json(&buf, n, &loaded);
if (is_err_result(t) == 1) {
    println(jnt_error_name(code));                            # "Deserialize" for a document serde refuses
}
```

**soorat's structures** own memory, so you build them into your storage and drop them. A push moves the record in:

```cyrius
var field: JntAgentField;
jnt_agent_field_new(&field);
var position: f32[3];
var heading: f32[3];
position[0] = f32_from(1.0);
position[1] = f32_from(0.0);
position[2] = f32_from(2.0);
heading[0] = f32_from(0.0);
heading[1] = f32_from(0.0);
heading[2] = f32_from(1.0);
var wolf: JntAgentViz;
var t, e = jnt_agent_viz_new(&wolf, &position, &heading, "hunting", 7, f32_from(4.5), f32_from(0.9));
if (is_err_result(t) == 0) {
    jnt_agent_field_push(&field, &wolf);
}
var count = jnt_agent_field_len(&field);                      # 1
jnt_agent_field_drop(&field);
```

A failed allocation is `Err(JNT_ERR_OUT_OF_MEMORY)` with nothing kept, never an abort. Nothing outside soorat
allocates.

**Logging.** `jnt_log_init()` reads `JANTU_LOG` (`warn` by default) once, as 1.2.0's `logging::init` did.

## Building and testing

```sh
cyrius deps                              # resolve dependencies (vendors lib/)
cyrius build src/main.cyr build/jantu    # compile
python3 -I -B scripts/oracle/gen.py --write .   # write the golden corpus (not committed) before testing
cyrius test                              # tests/*.tcyr, the golden parity corpus among them
cyrius bench                             # tests/*.bcyr
bash scripts/gates.sh                    # every gate, on x86_64 ELF, PE and aarch64
```

## Layout

- `src/<module>.cyr` — the f32 tier, one file per Rust module, written by hand; its precision-free part (enums and
  their codecs, field lists) in `src/<module>_shared.cyr`, and its generated constructor literals in
  `src/<module>_data.cyr`. The shared layers come first: the correctly rounded math (`src/crf32.cyr` over
  the stdlib's ganita, its tables in the generated `src/crf32_data.cyr`), Rust's float semantics (`src/mathx.cyr`),
  errors, JSON, Debug and logging.
- `src/f64/` — the f64 tier, generated by `scripts/gen_f64.py` and never edited; it ships at 2.1.0.
- `dist/jantu.cyr` — the bundle, written by `cyrius distlib --all` from `cyrius.cyml`'s `[lib]` list.
- `tests/` — the ported Rust tests (`tests/<module>.tcyr`, each `# rust …` marker naming the Rust test it ports), the
  golden corpus's replay (`tests/parity.tcyr`), and the benchmarks (`jantu.bcyr`) and fuzz harness (`jantu.fcyr`).
- `scripts/oracle/` — the Python models on MPFR that write the golden rows and the generated files (`gen.py`). No
  Rust.
- `docs/examples/` — the Rust crate's four examples, with their expected output.
- `rust-old/` — the frozen Rust 1.2.0 crate: the functional spec, read as text, never compiled, run or edited.

[`../architecture/README.md`](../architecture/README.md) describes how the pieces fit.

## Changing something

Follow the work loop in [`CLAUDE.md`](../../CLAUDE.md): change the Python model in `scripts/oracle/gen.py` from the
Rust text first, then the Cyrius module, then regenerate the rows and the f64 tier, and run the cleanliness check.
A golden value is the function's accurate value, never an implementation's printed bits (ADR 001).
[`../adr/template.md`](../adr/template.md) is the form for a design choice that deserves an ADR.

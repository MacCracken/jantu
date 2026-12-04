# Contributing to Jantu

Thank you for your interest in contributing to Jantu.

## Development Setup

```bash
# Clone
git clone https://github.com/MacCracken/jantu.git
cd jantu

# The toolchain is pinned in cyrius.cyml ([package].cyrius); the reference tooling needs Python 3 and MPFR
cyrius deps                                       # resolve dependencies (vendors lib/)
python3 -I -B scripts/oracle/gen.py --write .     # write the golden corpus (not committed)
cyrius test                                       # the suites and the parity corpus
```

## Development Process

All changes follow the work loop in [`CLAUDE.md`](CLAUDE.md):

1. Change the Python model in `scripts/oracle/gen.py` first, from the Rust text in `rust-old/`, then the Cyrius
   module. A golden value is the function's accurate value, never an implementation's printed bits (ADR 001)
2. Regenerate what is generated: `gen.py --write .` and `--digests .` for the corpus, `scripts/gen_f64.py .` for the
   f64 tier. Never edit `src/f64/` or a generated file by hand
3. Add tests (ported Rust tests, golden rows, a JSON round trip for every type) and benchmarks for new code
4. Run the full gate run, `bash scripts/gates.sh`: the cleanliness check (`cyrius fmt --check`, `cyrius lint`,
   `cyrius vet`, `cyrius doc --check`), the warning-free build and tests on x86_64 ELF, PE and aarch64, benchmarks,
   fuzzing, coverage, `cyrius audit`, the probes, the examples and the parity ledgers
5. Record benchmark changes in `docs/benchmarks-rust-v-cyrius.md`, with numbers

## Code Standards

- Public names carry jantu's prefix: `jnt_*` functions, `Jnt*` structs, `JNT_*` constants and enum members
- Enums are append-only, with explicit values that are never renumbered
- `#must_use` on all pure functions
- Every public type has JSON codecs and Debug, byte-identical to 1.2.0's serde_json and derived Debug, and a round-trip
  test
- No aborts and no allocation outside soorat in library code; errors are `JNT_ERR_*` codes
- Every public function documented (`cyrius doc --check`)
- `cyrius test` must be warning-free: each float type diagnostic is a bug

## Adding a Module

Jantu 2.0.0 ports all of 1.2.0's modules. A new module after the port:
1. Write its Python model in `gen.py` and its golden rows, then `src/<module>.cyr` (and `src/<module>_shared.cyr`
   for its enums) with a file header explaining the biological basis
2. Add it to `cyrius.cyml`'s `[lib]` list and regenerate `dist/jantu.cyr` (`cyrius distlib --all`)
3. Add its suite (`tests/<module>.tcyr`), its fuzz and bench entries, and regenerate the f64 tier
4. Update `CHANGELOG.md`, `README.md`, `docs/architecture/README.md` and `docs/development/state.md`

## Commit Messages

Use concise messages that focus on *why*, not *what*. Reference biological models or papers where applicable.

## Code of Conduct

This project follows the [Contributor Covenant v2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/).

# Security Policy

## Scope

Jantu 2.x is a Cyrius library of creature-behavior computation: instincts, drives, social and group dynamics,
ecology, life history, rhythms and movement, and visualization data for soorat. Its bundles (`[lib]`,
`dist/jantu.cyr`, the f32 tier; from 2.1.0 `[lib.f64]`, `dist/jantu-f64.cyr`, and `[lib.dual]`,
`dist/jantu-dual.cyr`, the same code generated at binary64) do no network I/O. It reads one environment variable (`JANTU_LOG`, once, in `jnt_log_init`)
through the stdlib's `getenv`, which on Linux reads `/proc/self/environ`; that is the only file it reads. It also
reads JSON documents a caller hands it (each tier has its readers; both are fuzzed). The Rust crate 1.2.0 is frozen in `rust-old/` as the
port's functional spec, and gets no further releases.

## Attack Surface

| Area | Risk | Mitigation |
|------|------|------------|
| Floating-point computation | NaN or infinity spreading from edge-case inputs | Every clamp has Rust's NaN semantics (`_jnt_clamp`, `_jnt_min`, `_jnt_max`), so a result is what 1.2.0 documents for that input. The clamped newtypes (`DriveLevel`, `HierarchyPosition`) map NaN to 0 on construction and on read. Zero, negative or NaN masses and periods return early, as in 1.2.0 |
| Stateful updates | Drift over long sessions | Stress, habituation and memory clamp their state to its documented range on every step, and the circadian zeitgeber wraps its phase fully. The golden corpus replays multi-step sessions (class T) |
| JSON documents | Crafted input with invalid values | The `jnt_<type>_from_json` readers refuse what serde_json refuses: invalid UTF-8, a raw control byte in a string, a mistyped field, a number out of its type's range ([ADR 004](docs/adr/004-serde-compatible-json-and-debug.md)). A document may hold at most 128 containers open at once and 2 GiB of text. The clamped types clamp on read (ADR 002 row 11). A read keeps nothing after it returns, and a refusal leaves `*out` untouched. The fuzz harness runs every reader over 50,000 inputs |
| soorat grids | Allocation sized by caller-supplied floats (`jnt_swarm_field_from_agents`) | Non-finite or inverted bounds are rejected. The cell count is overflow-checked and capped at `JNT_SOORAT_SWARM_FIELD_MAX_CELLS` (2048²). Out-of-grid and NaN agents are rejected before the float-to-integer cast. A capacity past 2⁶² bytes is refused, and a failed allocation is `Err(JNT_ERR_OUT_OF_MEMORY)` with nothing kept |
| Text output | Writing past a caller's buffer | Every writer appends only as far as the builder's capacity, never grows it, and returns the length the whole text needs |
| Logging | A malformed `JANTU_LOG`; two threads initializing at once | It is read once; anything outside the grammar is refused with one warning and `warn` applies. The once-only flag is taken by a compare-and-swap, so exactly one first call installs a level (2.0.1). jantu emits no events of its own |
| Dependencies | Supply-chain compromise | `cyrius deps --locked` checks the committed, sha256-pinned `cyrius.lock`, and the stdlib is vendored in `lib/`. jantu has no other dependency: the math and the float printer it vendored through 2.1.0 are the stdlib's since 2.2.0. No Rust toolchain is used ([ADR 001](docs/adr/001-cyrius-port-rust-spec-accuracy-reference.md)) |

## Supported Versions

| Version | Supported |
|---------|-----------|
| 2.2.x (Cyrius) | Yes — the current release; fixes land here |
| 2.0.x, 2.1.x (Cyrius) | No — 2.2.0 has the same API and, but for the cases its CHANGELOG names, the same results: upgrade |
| 1.2.x (Rust) | Final release, frozen as the port's functional spec; no further Rust releases |
| < 1.2 | No |

## Reporting a Vulnerability

If you discover a security vulnerability in Jantu, please report it responsibly:

1. **Do not** open a public issue
2. Use [GitHub Security Advisories](https://github.com/MacCracken/jantu/security/advisories) to report privately
3. Include steps to reproduce if possible

### Response SLA

| Severity | Acknowledgement | Fix Target  |
|----------|----------------|-------------|
| Critical | 48 hours       | 14 days     |
| High     | 48 hours       | 30 days     |
| Moderate | 5 days         | Next release |
| Low      | 5 days         | Next release |

We follow coordinated disclosure. Reporters are credited unless they prefer anonymity.

## Design Principles

- **No aborts in library code.** `src/` uses no `+?`, `-?`, `*?`, `panic`, `unwrap`, `assert_fatal` or `vec_push`.
  Errors are value-form `Result`s carrying `JNT_ERR_*` codes.
- **No allocation outside soorat**, with one exception. Every other function works in the caller's or its own stack
  storage, and a JSON read releases its blocks before it returns. soorat's structures live in the caller's storage,
  own freelist blocks, and free them in `_drop`. The exception is the stdlib's `getenv` behind `jnt_log_init`, which
  keeps the process's environment (about 16 KiB) on the heap after its first call.
- **Reentrant.** The library writes no global state except logging's level, which `jnt_log_init` sets once (behind a
  compare-and-swap). Calls on
  separate records may run on separate threads, and the stdlib's freelist takes a lock. A record is plain memory with
  no lock: updating one record from two threads at once is a data race, where Rust's `&mut` made it a compile error.
- **Correctly rounded transcendentals** ([ADR 003](docs/adr/003-correct-rounding-at-both-precisions.md)): the same
  bits on every target.

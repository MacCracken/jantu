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


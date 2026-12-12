#!/usr/bin/env python3
"""The benchmark record's 56 twins (port plan §9, M7): every criterion bench of jantu 1.2.0 against its Cyrius twin.

    python3 -I -B scripts/bench_record.py . --check                  # every Rust bench has its twin
    python3 -I -B scripts/bench_record.py . <cyrius bench output>...  # the table: Rust beside the rounds' median

The Rust side is 1.2.0's own criterion record, the last run in `rust-old/bench-history.csv` (2026-12-01T21:09:23Z,
56 benches); it is never re-run (ADR 001). A twin is a `bench_new("<the same name>")` in tests/*.bcyr, doing the same
work. `--check` fails when a Rust bench has no twin or a twin's name appears twice, or (from 2.1.0, M8) when a twin
has no f64-tier twin in tests/f64/*.bcyr (scripts/gen_f64.py's, named "<name> (f64)"). Given the output of one or more
`cyrius bench` runs (pinned rounds), it prints the markdown table for docs/benchmarks-rust-v-cyrius.md: each bench's
Rust time, the median of the rounds' f32-tier averages and of the f64 tier's. Speed is measured, not gated
(CLAUDE.md).
"""
import pathlib
import re
import statistics
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
args = sys.argv[2:]


def rust_run():
    """[(name, ns)] of the last run in the Rust record, in its order."""
    lines = (root / "rust-old" / "bench-history.csv").read_text().splitlines()
    start = max(i for i, line in enumerate(lines) if line.startswith("# "))
    out = []
    for line in lines[start + 1:]:
        m = re.match(r"test (\S+) \.\.\. bench:\s+([\d,]+) ns/iter", line)
        if m:
            out.append((m.group(1), int(m.group(2).replace(",", ""))))
    return lines[start][2:], out


def twins(sub=""):
    names = []
    for f in sorted((root / "tests" / sub).glob("*.bcyr") if sub else (root / "tests").glob("*.bcyr")):
        names += re.findall(r'bench_new\("([^"]+)"\)', f.read_text())
    return names


UNIT = {"ns": 1.0, "us": 1e3, "µs": 1e3, "ms": 1e6, "s": 1e9}


def cyrius_avgs(path):
    """{name: average ns} of one `cyrius bench` output."""
    out = {}
    for line in pathlib.Path(path).read_text().splitlines():
        m = re.match(r"\s+(.+?): ([\d.]+)(ns|us|µs|ms|s) avg ", line)
        if m:
            out[m.group(1)] = float(m.group(2)) * UNIT[m.group(3)]
    return out


def show(ns):
    if ns >= 1e6:
        return f"{ns / 1e6:.2f} ms"
    if ns >= 1e3:
        return f"{ns / 1e3:.2f} µs"
    return f"{ns:.0f} ns"


run, rust = rust_run()
names = twins()
names64 = twins("f64")
missing = [n for n, _ in rust if n not in names]
missing64 = [n for n, _ in rust if n in names and f"{n} (f64)" not in names64]
doubled = sorted({n for n in names if names.count(n) > 1})
if "--check" in args or not args:
    for n in missing:
        print(f"bench record: no Cyrius twin of {n}")
    for n in missing64:
        print(f"bench record: no f64-tier twin of {n} (regenerate: python3 -I -B scripts/gen_f64.py .)")
    for n in doubled:
        print(f"bench record: two twins named {n}")
    bad = len(missing) + len(missing64) + len(doubled)
    print(f"bench record: {len(rust) - len(missing)} of {len(rust)} Rust benches twinned, "
          f"{len(rust) - len(missing) - len(missing64)} in the f64 tier too ({run}); {bad} problem(s)")
    sys.exit(1 if bad else 0)

rounds = [cyrius_avgs(p) for p in args]
print("| Bench | Rust 1.2.0 | Cyrius, f32 tier | Cyrius / Rust | Cyrius, f64 tier |")
print("|---|---:|---:|---:|---:|")
for name, ns in rust:
    vals = [r[name] for r in rounds if name in r]
    vals64 = [r[f"{name} (f64)"] for r in rounds if f"{name} (f64)" in r]
    wide = show(statistics.median(vals64)) if vals64 else "(not run)"
    if not vals:
        print(f"| `{name}` | {ns} ns | (not run) | | {wide} |")
        continue
    mine = statistics.median(vals)
    ratio = f"{mine / ns:.1f}×" if ns > 0 else "—"
    print(f"| `{name}` | {ns} ns | {show(mine)} | {ratio} | {wide} |")

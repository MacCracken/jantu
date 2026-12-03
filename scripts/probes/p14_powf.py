"""Probe 14's driver (M4): the binary32 pow's fast path against its exact path.

    python3 -I -B scripts/probes/p14_powf.py --scan     # all 2^32 x at each exponent below, 64 chunks on 12 processes
    python3 -I -B scripts/probes/p14_powf.py --pairs    # 2^30 seeded (x, y) pairs, 64 chunks on 12 processes

src/crf32.cyr's `_jnt_cr_powf` evaluates x^y in binary64 to under 2^-50 (for x > 0 and y ≠ 0 finite, the result in
[2^-125, 2^127)) and narrows it when it is farther than `_JNT_POWF_GUARD` binary64 ulps from a binary32 midpoint;
otherwise it takes the exact path (`_jnt_cr_powf_exact`: kimiya's correctly rounded binary64 pow, narrowed, the midpoint
settled by the accurate path). Two arguments cannot be scanned exhaustively. `--scan` compares the two functions on
every binary32 x at each exponent jantu calls powf with (lifecycle's 0.75, 0.25 and −0.25, migration's −0.3) and at 0.5
and 2, whose exact results and midpoints (x^2 of a 12-bit x, x^0.5 of a square) the guard must send to the exact path.
`--pairs` compares them on 2^30 pairs drawn by scripts/probes/p14_powf.cyr (any x and y, and x near 1 with y up to
2^24). Both require the same bits everywhere (a NaN as a NaN) and report the fast value's largest distance from the
correctly rounded binary64 x^y (in binary64 ulps; the guard must exceed it) and how often the test falls back. Builds
and runs under build/probes/ (gitignored). No Rust (ADR 001).
"""
import concurrent.futures as cf
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "probes"
CHUNK = 1 << 26
WORKERS = 12
# jantu's powf exponents (lifecycle.rs's three, migration.rs's one), then 0.5 and 2, as binary32 bits.
EXPONENTS = [("0.75", 0x3F400000), ("0.25", 0x3E800000), ("-0.25", 0xBE800000), ("-0.3", 0xBE99999A),
             ("0.5", 0x3F000000), ("2", 0x40000000)]
PAIRS = 1 << 30


def run_chunk(env):
    out = subprocess.run([str(OUT / "p14_powf")], env=dict(os.environ, **env), capture_output=True, text=True,
                         check=True).stdout
    tail = [ln for ln in out.splitlines() if ln.startswith("p14 ")]
    if len(tail) != 1:
        raise RuntimeError(f"p14 chunk {env}: no summary line")
    words = tail[0].replace(",", "").split()
    n, bad, fast, fell, maxu = int(words[4]), int(words[6]), int(words[8]), int(words[10]), int(words[14])
    diffs = [ln for ln in out.splitlines() if ln.startswith("diff ")]
    return n, bad, fast, fell, maxu, diffs


def run_all(envs, expect):
    totals = [0, 0, 0, 0]
    maxu = 0
    shown = []
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for n, bad, fast, fell, mu, diffs in pool.map(run_chunk, envs):
            totals = [totals[0] + n, totals[1] + bad, totals[2] + fast, totals[3] + fell]
            maxu = max(maxu, mu)
            shown += diffs
    if totals[0] != expect:
        raise SystemExit(f"p14: compared {totals[0]}, expected {expect}")
    return totals, maxu, shown


def report(label, totals, maxu, shown):
    n, bad, fast, fell = totals
    for line in shown[:10]:
        print(line)
    print(f"p14 {label}: {n} compared, {bad} differ; the fast path took {fast} and fell back on {fell} "
          f"({fell / max(fast + fell, 1):.2e}); its largest distance from the correctly rounded binary64 x^y: "
          f"{maxu} ulps (the guard: 1024)")
    return bad == 0 and maxu < 1024


def main(argv):
    if "--scan" not in argv and "--pairs" not in argv:
        print(__doc__)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cyrius", "build", "scripts/probes/p14_powf.cyr", str(OUT / "p14_powf")], cwd=ROOT, check=True,
                   capture_output=True)
    ok = True
    if "--scan" in argv:
        for name, yb in EXPONENTS:
            envs = [{"P14_Y": str(yb), "P14_START": str(s), "P14_END": str(s + CHUNK)}
                    for s in range(0, 1 << 32, CHUNK)]
            totals, maxu, shown = run_all(envs, 1 << 32)
            ok = report(f"--scan y = {name}, every binary32 x", totals, maxu, shown) and ok
    if "--pairs" in argv:
        per = PAIRS // 64
        envs = [{"P14_PAIRS": str(per), "P14_SEED": str(k + 1)} for k in range(64)]
        totals, maxu, shown = run_all(envs, PAIRS)
        ok = report(f"--pairs, {PAIRS} seeded (x, y)", totals, maxu, shown) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

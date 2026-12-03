"""Probe 13's driver (M4): the binary32 log1p's fast path against its exact path, over every binary32 argument.

    python3 -I -B scripts/probes/p13_log1pf.py --scan      # all 2^32 patterns, 64 chunks on 12 processes (minutes)

src/crf32.cyr's `_jnt_cr_log1pf` evaluates ln(1 + x) in binary64 to under 2^-48 and narrows it when the result is
farther than `_JNT_LOG1PF_GUARD` binary64 ulps from a binary32 midpoint; otherwise, and outside its domain (±0 and the
subnormals, −1 and below, ±inf, NaN), it takes the exact path (`_jnt_cr_log1pf_exact`: pramana's correctly rounded
binary64 log1p, narrowed, the midpoint settled by the accurate path). This runs scripts/probes/p13_log1pf.cyr over all
2^32 binary32 patterns and requires the two functions to give the same bits on every one (a NaN as a NaN), so the fast
path changes no result. It reports the fast value's largest distance from the correctly rounded binary64 ln(1 + x) (in
binary64 ulps; the guard must exceed it), and how often the rounding test falls back. Builds and runs under
build/probes/ (gitignored). No Rust (ADR 001).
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


def scan_chunk(start):
    end = start + CHUNK
    env = dict(os.environ, P13_START=str(start), P13_END=str(end))
    out = subprocess.run([str(OUT / "p13_log1pf")], env=env, capture_output=True, text=True, check=True).stdout
    tail = [ln for ln in out.splitlines() if ln.startswith("p13 ")]
    if len(tail) != 1:
        raise RuntimeError(f"p13 chunk {start:#x}: no summary line")
    words = tail[0].replace(",", "").split()
    n, bad, fast, fell, maxu = int(words[3]), int(words[5]), int(words[7]), int(words[9]), int(words[13])
    diffs = [ln for ln in out.splitlines() if ln.startswith("diff ")]
    return start, n, bad, fast, fell, maxu, diffs


def main(argv):
    if "--scan" not in argv:
        print(__doc__)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cyrius", "build", "scripts/probes/p13_log1pf.cyr", str(OUT / "p13_log1pf")], cwd=ROOT, check=True,
                   capture_output=True)
    totals = [0, 0, 0, 0]
    maxu = 0
    shown = []
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for start, n, bad, fast, fell, mu, diffs in pool.map(scan_chunk, range(0, 1 << 32, CHUNK)):
            if n != CHUNK:
                raise SystemExit(f"p13: chunk {start:#x} compared {n}, expected {CHUNK}")
            totals = [totals[0] + n, totals[1] + bad, totals[2] + fast, totals[3] + fell]
            maxu = max(maxu, mu)
            shown += diffs
    n, bad, fast, fell = totals
    for line in shown[:10]:
        print(line)
    print(f"p13 --scan: {n} binary32 patterns compared, {bad} differ; the fast path took {fast} and fell back on "
          f"{fell} ({fell / max(fast + fell, 1):.2e}); its largest distance from the correctly rounded binary64 "
          f"ln(1 + x): {maxu} ulps (the guard: 1024)")
    return 1 if bad or n != 1 << 32 or maxu >= 1024 else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

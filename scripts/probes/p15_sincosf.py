"""Probe 15's driver (M5): the binary32 sin's and cos's fast path against their exact paths, over every argument.

    python3 -I -B scripts/probes/p15_sincosf.py --scan    # all 2^32 patterns for each, 64 chunks on 12 processes

src/crf32.cyr's `_jnt_cr_sinf` and `_jnt_cr_cosf` evaluate f(|x|) in binary64 to under 2^-49 (for 0 < |x| < 2^20, the
result at least 2^-125 in size) and narrow it when it is farther than `_JNT_SINCOSF_GUARD` binary64 ulps from a binary32
midpoint; otherwise they take the exact path (`_jnt_cr_sinf_exact`, `_jnt_cr_cosf_exact`: kimiya's correctly rounded
binary64 sin and cos, narrowed, the midpoint settled by the accurate path). This runs scripts/probes/p15_sincosf.cyr
over all 2^32 binary32 patterns for each function and requires the same bits on every one (a NaN as a NaN), so the
fast path changes no result. It reports the fast value's largest distance from the correctly rounded binary64 f(|x|)
(in binary64 ulps; the guard must exceed it), and how often the rounding test falls back. Builds and runs under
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


def scan_chunk(job):
    sel, start = job
    env = dict(os.environ, P15_FN=str(sel), P15_START=str(start), P15_END=str(start + CHUNK))
    out = subprocess.run([str(OUT / "p15_sincosf")], env=env, capture_output=True, text=True, check=True).stdout
    tail = [ln for ln in out.splitlines() if ln.startswith("p15 ")]
    if len(tail) != 1:
        raise RuntimeError(f"p15 chunk {sel} {start:#x}: no summary line")
    words = tail[0].replace(",", "").split()
    n, bad, fast, fell, maxu = int(words[4]), int(words[6]), int(words[8]), int(words[10]), int(words[14])
    diffs = [ln for ln in out.splitlines() if ln.startswith("diff ")]
    return n, bad, fast, fell, maxu, diffs


def main(argv):
    if "--scan" not in argv:
        print(__doc__)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cyrius", "build", "scripts/probes/p15_sincosf.cyr", str(OUT / "p15_sincosf")], cwd=ROOT,
                   check=True, capture_output=True)
    ok = True
    for sel, name in ((0, "sinf"), (1, "cosf")):
        totals = [0, 0, 0, 0]
        maxu = 0
        shown = []
        with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for n, bad, fast, fell, mu, diffs in pool.map(scan_chunk, [(sel, s) for s in range(0, 1 << 32, CHUNK)]):
                totals = [totals[0] + n, totals[1] + bad, totals[2] + fast, totals[3] + fell]
                maxu = max(maxu, mu)
                shown += diffs
        n, bad, fast, fell = totals
        for line in shown[:10]:
            print(line)
        print(f"p15 --scan {name}: {n} binary32 patterns compared, {bad} differ; the fast path took {fast} and fell "
              f"back on {fell} ({fell / max(fast + fell, 1):.2e}); its largest distance from the correctly rounded "
              f"binary64 {name[:3]}(|x|): {maxu} ulps (the guard: 1024)")
        ok = ok and bad == 0 and n == 1 << 32 and maxu < 1024
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

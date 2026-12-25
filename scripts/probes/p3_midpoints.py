"""Probe 3's driver (port plan §5 step 9, P3): the binary32 midpoint arguments of jantu's f32 functions.

    python3 -I -B scripts/probes/p3_midpoints.py --scan             # every function (about 7 minutes on 8
                                                                    # processes), then verify and write
                                                                    # scripts/oracle/f32_midpoints.tsv
    python3 -I -B scripts/probes/p3_midpoints.py --scan powf,exp    # only those; the others' rows are kept
    python3 -I -B scripts/probes/p3_midpoints.py --check            # verify the committed list against MPFR

Narrowing a correctly rounded binary64 result y to binary32 gives the correctly rounded binary32 unless y is itself a
binary32 midpoint, where the side needs more digits than y has (ADR 003): src/crf32.cyr hands every value that near a
midpoint to the stdlib's ganita, which decides it. This finds every such argument, by running scripts/probes/p3_midpoints.cyr over the whole binary32 domain of exp, log1p, sin and cos,
and over every positive binary32 base of powf at each exponent the library passes (POW_EXPONENTS: lifecycle's 0.75,
0.25 and −0.25, migration's −0.3, and the 0.667 lifecycle documents), and checks each one against MPFR: its binary64
result (53 bits) must be the listed midpoint, and the port's binary32 result must be MPFR's correctly rounded binary32
(24 bits). The scan is the proof of completeness for those arguments; MPFR checks the answers. powf at any other
exponent is covered by the golden `math` rows and the side-function checks, not by enumeration (two arguments).

The domain, by symmetry: exp, every pattern but NaN; log1p, x > −1 (every positive pattern and −0 … −1; below −1 the
result is NaN); sin, x ≥ 0 (sin is odd: a negative x mirrors, its midpoint and result negated); cos, x ≥ 0 (cos is
even); powf, x ≥ +0 (a negative base at a non-integer exponent is NaN, and −0 gives an exact ±0 or ±inf). The mirrored
arguments are listed too. Builds and runs under build/probes/ (gitignored), never /tmp. No Rust (ADR 001).
"""
import concurrent.futures as cf
import importlib.util
import math
import os
import struct
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "probes"
LIST = ROOT / "scripts" / "oracle" / "f32_midpoints.tsv"
FNS = ["exp", "log1p", "sin", "cos", "powf"]
DOMAINS = {
    "exp": [(0x00000000, 0x7F800001), (0x80000000, 0xFF800001)],
    "log1p": [(0x00000000, 0x7F800001), (0x80000000, 0xBF800001)],
    "sin": [(0x00000000, 0x7F800001)],
    "cos": [(0x00000000, 0x7F800001)],
    "powf": [(0x00000000, 0x7F800001)],
}
# The exponents rust-old/src passes to powf, as their decimal text there (each one's nearest binary32, D9).
POW_EXPONENTS = ["0.75", "0.25", "-0.25", "-0.3", "0.667"]
CHUNK = 1 << 26
WORKERS = 8


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "oracle" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load("mpfr_ref")
sys.path.insert(0, str(ROOT / "scripts" / "oracle"))   # rustsrc imports mpfr_ref by name
RS = _load("rustsrc")


def f32_of(b):
    return struct.unpack("<f", struct.pack("<I", b))[0]


def f64_of(b):
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def bits32(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def bits64(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def _ord(b):
    """A binary32 pattern as a signed integer in value order (±0 both 0)."""
    return -(b & 0x7FFFFFFF) if b & 0x80000000 else b


def _unord(o):
    return (-o) | 0x80000000 if o < 0 else o


def _val(b):
    """A binary32 pattern's value, with ±inf as ±2^128 (the rounding grid's next value past ±f32::MAX)."""
    v = f32_of(b)
    return math.copysign(2.0 ** 128, v) if math.isinf(v) else v


def is_mid(y):
    """True when the binary64 y is exactly halfway between two adjacent binary32 values (as p3_midpoints.cyr's p3_is_mid)."""
    if y != y or abs(y) >= 2.0 ** 128:
        return False
    c = bits32(M.f32(y))
    cv = _val(c)
    if cv == y:
        return False
    n = _unord(_ord(c) + (1 if y > cv else -1))
    return (cv + _val(n)) / 2 == y


def exp_bits():
    """powf's exponents as binary32 bits."""
    return [bits32(RS.decimal_to(e, 32)) for e in POW_EXPONENTS]


def scan_chunk(job):
    fsel, start, end, e = job
    env = dict(os.environ, P3_FN=str(fsel), P3_START=str(start), P3_END=str(end), P3_Y=str(e))
    out = subprocess.run([str(OUT / "p3_midpoints")], env=env, capture_output=True, text=True, check=True).stdout
    mids = [line.split()[1:] for line in out.splitlines() if line.startswith("mid ")]
    tail = [line for line in out.splitlines() if line.startswith("p3 ")]
    if len(tail) != 1:
        raise RuntimeError(f"p3 chunk {job}: no summary line")
    scanned = int(tail[0].rsplit(",", 1)[1].split()[0])
    return job, scanned, [(int(f), int(x, 16), int(y, 16), int(r, 16), e) for f, x, y, r in mids]


def expected_count(lo, hi):
    """The non-NaN patterns of [lo, hi)."""
    n = 0
    for a, b in ((0x00000000, 0x7F800001), (0x80000000, 0xFF800001)):
        s, e = max(lo, a), min(hi, b)
        if e > s:
            n += e - s
    return n


def mirrored(rows):
    """The scanned rows plus their mirrors: sin's at -x (midpoint and result negated), cos's at -x (unchanged)."""
    out = list(rows)
    for f, x, y, r, e in rows:
        if FNS[f] == "sin" and x != 0:
            out.append((f, x | 0x80000000, bits64(-f64_of(y)), r ^ 0x80000000, e))
        if FNS[f] == "cos" and x != 0:
            out.append((f, x | 0x80000000, y, r, e))
    return sorted(set(out))


def verify(rows):
    """Each row against MPFR; returns the number of failures."""
    ref64 = {"exp": M.exp, "log1p": M.log1p, "sin": M.sin, "cos": M.cos}
    ref32 = {"exp": M.expf, "log1p": M.log1pf, "sin": M.sinf, "cos": M.cosf}
    bad = 0
    for f, x, y, r, e in rows:
        name = FNS[f]
        xv = f32_of(x)
        if name == "powf":
            ev = f32_of(e)
            y_ref, r_ref = M.pow(xv, ev), bits32(M.powf(xv, ev))
        else:
            y_ref, r_ref = ref64[name](xv), bits32(ref32[name](xv))
        if bits64(y_ref) != y or not is_mid(y_ref) or r_ref != r:
            bad += 1
            print(f"FAILED {name}(0x{x:08x}{f', 0x{e:08x}' if name == 'powf' else ''}): binary64 "
                  f"0x{bits64(y_ref):016x} (listed 0x{y:016x}, midpoint {is_mid(y_ref)}), binary32 MPFR 0x{r_ref:08x}, "
                  f"port 0x{r:08x}")
    return bad


def read_list():
    """The committed rows, (fn index, x, binary64 result, binary32 result, powf's exponent or 0), and the scanned counts
    by function name."""
    rows, scanned = [], {}
    for line in LIST.read_text().splitlines():
        if line.startswith("# arguments scanned: "):
            for part in line[len("# arguments scanned: "):].split(", "):
                name, n = part.rsplit(" ", 1)
                scanned[name] = int(n)
        if line.startswith("#") or not line.strip():
            continue
        name, x, y, r = line.split()
        xb, _, eb = x.partition(",")
        rows.append((FNS.index(name), int(xb, 16), int(y, 16), int(r, 16), int(eb, 16) if eb else 0))
    return rows, scanned


def write_list(rows, scanned):
    head = ["# Every binary32 argument at which an f32-tier function's correctly rounded binary64 result is an exact",
            "# binary32 midpoint (port plan P3; ADR 003): the arguments its narrowing's tie-break decides. Found by",
            "# scripts/probes/p3_midpoints.py --scan over all 2^32 inputs of exp, log1p, sin and cos (by symmetry for sin",
            "# and cos) and every positive base of powf at the library's exponents (" + ", ".join(POW_EXPONENTS) + "),",
            "# each checked against MPFR. GENERATED: do not edit; scripts/oracle/gen.py reads it for the golden",
            "# `midpoints` rows.",
            "# arguments scanned: " + ", ".join(f"{name} {scanned[name]}" for name in FNS if name in scanned),
            "# columns: fn  x (binary32 bits; powf: base,exponent)  binary64 result (the midpoint)  binary32 result",
            "# (correctly rounded)"]
    body = []
    for f, x, y, r, e in rows:
        arg = f"{x:08x},{e:08x}" if FNS[f] == "powf" else f"{x:08x}"
        body.append(f"{FNS[f]}\t{arg}\t{y:016x}\t{r:08x}")
    LIST.write_text("\n".join(head + body) + "\n")


def main(argv):
    if "--check" in argv:
        rows, _ = read_list()
        bad = verify(rows)
        counts = {n: sum(1 for f, *_ in rows if FNS[f] == n) for n in FNS}
        print(f"p3 --check: {len(rows)} midpoint arguments ({counts}), {bad} failed against MPFR")
        return 1 if bad else 0
    if "--scan" not in argv:
        print(__doc__)
        return 2
    i = argv.index("--scan")
    only = FNS if i + 1 >= len(argv) or argv[i + 1].startswith("-") else argv[i + 1].split(",")
    for name in only:
        if name not in FNS:
            raise SystemExit(f"p3: unknown function {name!r} (one of {', '.join(FNS)})")
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cyrius", "build", "scripts/probes/p3_midpoints.cyr", str(OUT / "p3_midpoints")], cwd=ROOT,
                   check=True, capture_output=True)
    jobs = []
    for f, name in enumerate(FNS):
        if name not in only:
            continue
        for e in (exp_bits() if name == "powf" else [0]):
            for lo, hi in DOMAINS[name]:
                for s in range(lo, hi, CHUNK):
                    jobs.append((f, s, min(s + CHUNK, hi), e))
    kept, scanned = read_list() if LIST.exists() else ([], {})
    kept = [row for row in kept if FNS[row[0]] not in only]
    for name in only:
        scanned.pop(name, None)
    rows = []
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for (fsel, start, end, _), n, mids in pool.map(scan_chunk, jobs):
            if n != expected_count(start, end):
                raise SystemExit(f"p3: chunk {FNS[fsel]} [{start:#x}, {end:#x}) scanned {n}, expected "
                                 f"{expected_count(start, end)}")
            scanned[FNS[fsel]] = scanned.get(FNS[fsel], 0) + n
            rows += mids
    rows = mirrored(rows) + kept
    rows.sort()
    bad = verify(rows)
    write_list(rows, scanned)
    counts = {n: sum(1 for f, *_ in rows if FNS[f] == n) for n in FNS}
    print(f"p3 --scan {','.join(only)}: {len(jobs)} chunks, scanned {scanned}; {len(rows)} midpoint arguments "
          f"({counts}), {bad} failed against MPFR; wrote {LIST.relative_to(ROOT)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

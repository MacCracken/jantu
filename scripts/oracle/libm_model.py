#!/usr/bin/env python3
"""Class F (1): jantu 1.2.0's f32 bits, modelled, against the reference (port plan §6, ADR 005).

    python3 -I -B scripts/oracle/libm_model.py .            # the report
    python3 -I -B scripts/oracle/libm_model.py . --rows     # and every row that differs

1.2.0 built with `std` on x86_64 Linux computes every f32 operation in binary32 and calls the host glibc's `expf`,
`log1pf`, `sinf`, `cosf` and `powf` (its `sqrt` is `libm::sqrtf`, correctly rounded). This model is gen.py's f32
models with those five functions taken from glibc through ctypes instead of MPFR. Every golden module, and the four
examples' output, is regenerated so and compared with the reference. The port matches the reference at 0 ulp on every
row (gated), so a row that differs here is one where 2.0.0 and 1.2.0 give different bits. Each distinct argument a
glibc function is called with is checked once against MPFR, and its misroundings are counted by the module whose
generation first called it.

A differing row is **direct** when its inputs are the reference row's (the function's own transcendental misrounds
there) and **downstream** when its inputs already differ (a session's state carried an earlier misrounding forward, or
a scenario fed one function's output to another). A **flip** is a discrete difference: an integer, enum, error or text
output that differs, or a float that changes between zero and nonzero, sign, or NaN-ness. Floats are compared in ulps
of their own precision; any NaN equals any NaN, as the harness compares them.

Measured, not gated: the result depends on the host glibc, whose version the report names. 1.2.0's `no_std` build
calls the `libm` crate instead, which this does not model (that would need Rust). Nothing here runs Rust (ADR 001).
"""
import ctypes
import ctypes.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen  # noqa: E402

NAMES = ("expf", "log1pf", "sinf", "cosf", "powf")
# {(function, the module whose generation first called it with an argument): [distinct arguments, misrounded]}, and
# "module": the module being generated.
origin = {}


def glibc():
    """(glibc's version, {name: the glibc function as a Python callable}, {name: {arguments: misrounded?}}). Each
    distinct argument tuple a function is called with is checked once against MPFR's correctly rounded value."""
    libc = ctypes.CDLL(ctypes.util.find_library("c"))
    libc.gnu_get_libc_version.restype = ctypes.c_char_p
    libm = ctypes.CDLL(ctypes.util.find_library("m"))
    seen = {n: {} for n in NAMES}
    fns = {}
    origin["module"] = None
    for n in NAMES:
        f = getattr(libm, n)
        f.argtypes = [ctypes.c_float] * (2 if n == "powf" else 1)
        f.restype = ctypes.c_float
        exact = getattr(gen.mpfr_ref, n)

        def call(*xs, _f=f, _n=n, _exact=exact):
            y = float(_f(*xs))
            key = tuple(gen.bits32(x) if x == x else "nan" for x in xs)
            if key not in seen[_n]:
                want = _exact(*xs)
                bad = not (y != y and want != want) and gen.bits32(y) != gen.bits32(want)
                seen[_n][key] = bad
                by = origin.setdefault((_n, origin["module"]), [0, 0])
                by[0] += 1
                by[1] += bad
            return y
        fns[n] = call
    return libc.gnu_get_libc_version().decode(), fns, seen


def rows_of(build):
    return build().rows


def midpoints_unchecked():
    """gen.midpoint_rows without its check that each output is the list's correctly rounded value: under glibc, a
    midpoint argument where glibc misrounds is the finding, not an error."""
    m = gen.g.Module("midpoints")
    for line in gen.MIDPOINTS.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, xb, yb, _rb = line.split()
        fname, fn = gen.MIDPOINT_FNS[name]
        args = [gen.from_bits32(int(b, 16)) for b in xb.split(",")]
        m.row(fname, "C", [gen.g.g(a) for a in args], [gen.g.g(fn(*args))],
              f"binary64 result 0x{yb} is a binary32 midpoint (P3)")
    return m


def ordered(b, width):
    sign = 1 << (width - 1)
    return -(b & (sign - 1)) if b & sign else b


def is_nan(b, width):
    exp_mask = ((1 << (8 if width == 32 else 11)) - 1) << (23 if width == 32 else 52)
    frac = (1 << (23 if width == 32 else 52)) - 1
    return (b & exp_mask) == exp_mask and (b & frac) != 0


def compare_tokens(ref, got):
    """(differ?, max ulp over the float tokens, a flip?) of two token lists, any NaN equal to any NaN."""
    if len(ref) != len(got):
        return True, 0, True
    differ, worst, flip = False, 0, False
    for a, b in zip(ref, got):
        if a == b:
            continue
        kind = a[:2]
        if kind in ("g:", "f:") and b[:2] == kind:
            width = 32 if kind == "g:" else 64
            x, y = int(a[2:], 16), int(b[2:], 16)
            if is_nan(x, width) and is_nan(y, width):
                continue
            differ = True
            if is_nan(x, width) != is_nan(y, width):
                flip = True
                continue
            mag = (1 << (width - 1)) - 1
            if ((x & mag) == 0) != ((y & mag) == 0) or (x >> (width - 1)) != (y >> (width - 1)):
                flip = True
            worst = max(worst, abs(ordered(x, width) - ordered(y, width)))
        else:
            differ, flip = True, True
    return differ, worst, flip


def main(argv):
    show_rows = "--rows" in argv
    version, fns, seen = glibc()
    ref = {name: rows_of(build) for name, build in gen.MODULES}
    examples_ref = gen.examples_expected()
    t32 = gen.T32
    saved = (t32.exp, t32.log1p, t32.sin, t32.cos, t32.pow, dict(gen.MIDPOINT_FNS))
    t32.exp, t32.log1p, t32.sin, t32.cos, t32.pow = (fns[n] for n in NAMES)
    for key, (label, _) in list(gen.MIDPOINT_FNS.items()):
        gen.MIDPOINT_FNS[key] = (label, fns["powf" if key == "powf" else key + "f"])
    try:
        got = {}
        for name, build in gen.MODULES:
            origin["module"] = name
            got[name] = rows_of(midpoints_unchecked if name == "midpoints" else build)
        origin["module"] = "examples"
        examples_got = gen.examples_expected()
    finally:
        t32.exp, t32.log1p, t32.sin, t32.cos, t32.pow = saved[:5]
        gen.MIDPOINT_FNS.clear()
        gen.MIDPOINT_FNS.update(saved[5])

    print(f"class F (1): the f32 reference (MPFR {gen.MPFR}) against 1.2.0's std build modelled on glibc {version}")
    print()
    print("| glibc function | Distinct arguments called | Misrounded | Share |")
    print("|---|---:|---:|---:|")
    for n in NAMES:
        called, bad = len(seen[n]), sum(seen[n].values())
        print(f"| `{n}` | {called:,} | {bad:,} | {100.0 * bad / max(called, 1):.3f}% |")
    print()
    print("| glibc function | Module first calling the argument | Distinct arguments | Misrounded |")
    print("|---|---|---:|---:|")
    for (n, mod), (called, bad) in sorted((k, v) for k, v in origin.items() if k != "module" and v[1]):
        print(f"| `{n}` | {mod} | {called:,} | {bad:,} |")
    print()
    print("| Module | Rows | Differ | Direct | Downstream | Max ulp | Flips |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    totals = [0, 0, 0, 0, 0]
    worst_all = 0
    families = {}
    flips = []
    listed = []
    for name, _ in gen.MODULES:
        r, s = ref[name], got[name]
        if len(r) != len(s):
            print(f"| {name} | {len(r):,} | the model wrote {len(s):,} rows: not comparable | | | | |")
            continue
        differ = direct = down = nflip = worst = 0
        for a, b in zip(r, s):
            if a == b:
                continue
            fa, fb = a.split("\t"), b.split("\t")
            in_differ, in_ulp, _ = compare_tokens(fa[2].split(), fb[2].split())
            out_differ, ulp, flip = compare_tokens(fa[3].split(), fb[3].split())
            if fa[:2] != fb[:2]:
                in_differ = flip = True
            if not (in_differ or out_differ):
                continue  # equal but for a NaN's payload or the note
            differ += 1
            if not in_differ:
                direct += 1
                kind = "direct"
            else:
                down += 1
                kind = "downstream"
                ulp = max(ulp, in_ulp)
            worst = max(worst, ulp)
            fam = families.setdefault((name, fa[0]), [0, 0, 0, 0])
            fam[0] += 1
            fam[1 if kind == "direct" else 2] += 1
            fam[3] = max(fam[3], ulp)
            if flip:
                nflip += 1
                flips.append((name, kind, fa, fb))
            listed.append((name, kind, ulp, fa, fb))
        if differ:
            print(f"| {name} | {len(r):,} | {differ:,} | {direct:,} | {down:,} | {worst:,} | {nflip:,} |")
        for k, v in enumerate((len(r), differ, direct, down, nflip)):
            totals[k] += v
        worst_all = max(worst_all, worst)
    print(f"| **all {len(gen.MODULES)}** | **{totals[0]:,}** | **{totals[1]:,}** | **{totals[2]:,}** | "
          f"**{totals[3]:,}** | **{worst_all:,}** | **{totals[4]:,}** |")
    print()
    print("| Module | Row family | Differ | Direct | Downstream | Max ulp |")
    print("|---|---|---:|---:|---:|---:|")
    for (mod, fn), (n, d, w, u) in sorted(families.items()):
        print(f"| {mod} | `{fn}` | {n:,} | {d:,} | {w:,} | {u:,} |")
    print()
    same = [path for path in examples_ref if examples_ref[path] == examples_got[path]]
    print(f"The four examples' output: {len(same)} of {len(examples_ref)} files identical under the model")
    for path in examples_ref:
        if examples_ref[path] != examples_got[path]:
            print(f"- {path} differs")
    print()
    print(f"Flips: {len(flips)}")
    for name, kind, fa, fb in flips:
        print(f"- {kind}: {fa[4]}  |  glibc: {fb[4]}")
    if show_rows:
        print()
        print("| Module | Call | 2.0.0 (the reference) | 1.2.0 (modelled) | ulp |")
        print("|---|---|---|---|---:|")
        for name, kind, ulp, fa, fb in listed:
            call, _, mine = fa[4].partition(" -> ")
            theirs = fb[4].partition(" -> ")[2]
            mine, theirs = mine.split(" [")[0], theirs.split(" [")[0]
            print(f"| {name} | `{call}` | {mine} | {theirs} | {ulp} |")
    print()
    print(f"class F (1): {totals[1]:,} of {totals[0]:,} rows differ ({totals[2]:,} direct, {totals[3]:,} downstream), "
          f"at most {worst_all:,} ulp, {totals[4]:,} flips")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

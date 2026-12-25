#!/usr/bin/env python3
"""jantu's golden-row and data-file generator (port plan §5 steps 5–6; ADR 001).

    python3 -I -B scripts/oracle/gen.py --write .      # write tests/golden/ (never committed) and the data files
    python3 -I -B scripts/oracle/gen.py --check .      # regenerate in memory: golden digests and data files agree
    python3 -I -B scripts/oracle/gen.py --digests .    # rewrite scripts/oracle/digests.txt (after a reviewed change)

The reference is accuracy, at each tier's precision (D1, ADR 005): an f32-tier row's outputs are its function with
every operation rounded to binary32 and every transcendental correctly rounded to binary32; an f64-tier row's the same
in binary64 (MPFR, through mpfr_ref.py's binding), in the operation order of jantu 1.2.0's source. rust-old/ is the
functional spec: rustsrc.py reads it as text; nothing here runs Rust. The Cyrius port is the second implementation:
the parity harness replays every row against it.

The golden corpus is not committed (D2): CI and local runs write it with `--write` before `cyrius test`.
`scripts/oracle/digests.txt` (one sha256 per file) is committed, and `--check` requires the in-memory corpus to match
it. With MPFR the only reference (no host libm), the digests are the same on every host.

Modules so far (M0): `constants` (every scalar const of the spec's library code, both tiers, class A), `math` (each
Rust float method the library calls, over jantu's ranges, both tiers: classes A, B and C) and `midpoints` (every
binary32 argument of the f32 functions whose binary64 result is a binary32 midpoint, class C; P3's list). M1 adds
`error` (JantuError's names, messages, Display and Debug text, a str's Debug text, and the JSON codec, class A),
`logging` (the level JANTU_LOG gives, class A) and `json` (serde_json's text of floats, Strings, integers and bools,
and what each reader takes from a document: the float nearest its text at the tier's precision, or a refusal, class
A) and `debug` (Rust's `{:?}` of an f32 and an f64, and the derived `{:?}` / `{:#?}` layout of jantu's shapes, class A),
and writes src/ucd.cyr (the Grapheme_Extend ranges Rust's str Debug needs). Before writing, `--write` and `--check` also prove
D9: no float literal of the spec double-rounds through binary64. M2 to M6 add a module each (MODULES), and M7 the four
examples' output, docs/examples/<name>.expected (`examples_expected`).
"""
import decimal
import hashlib
import math
import pathlib
import re
import struct
import sys
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import golden as g  # noqa: E402
import mpfr_ref  # noqa: E402
import rustsrc as rs  # noqa: E402

ROOT = HERE.parents[1]
MPFR = mpfr_ref.VERSION
REGENERATE = "python3 -I -B scripts/oracle/gen.py --write ."
DIGESTS = HERE / "digests.txt"
NAN = math.nan
INF = math.inf
TWO63 = 9223372036854775808.0
TWO64 = 18446744073709551616.0
I64_MAX = 9223372036854775807
F32_MAX = 3.4028234663852886e38
F32_TINY = 1.1754943508222875e-38      # 2^-126
F32_SUB = 1.401298464324817e-45        # 2^-149
U32_MAX = 4294967295

f32 = mpfr_ref.f32
i = g.i


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def from_bits(b):
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def bits32(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def from_bits32(b):
    return struct.unpack("<f", struct.pack("<I", b))[0]


class Tier:
    """One precision: its token, its rounding, its name prefix and its correctly rounded primitives."""

    def __init__(self, width):
        self.width = width
        self.ty = f"f{width}"
        self.tok = g.g if width == 32 else g.f
        self.rnd = f32 if width == 32 else (lambda x: x)
        self.prefix = "JNT_" if width == 32 else "JNT64_"
        # The golden corpus's directory for the tier's module rows (M8): the f32 tier's at tests/golden/, the f64
        # tier's under tests/golden/f64/, listed in modules.txt as `f64/<module>`.
        self.dir = "" if width == 32 else "f64/"
        self.bits = bits32 if width == 32 else bits
        self.from_bits = from_bits32 if width == 32 else from_bits
        self.const_fn = "const" if width == 32 else "const64"
        self.exp = mpfr_ref.expf if width == 32 else mpfr_ref.exp
        self.log1p = mpfr_ref.log1pf if width == 32 else mpfr_ref.log1p
        self.sin = mpfr_ref.sinf if width == 32 else mpfr_ref.sin
        self.cos = mpfr_ref.cosf if width == 32 else mpfr_ref.cos
        self.pow = mpfr_ref.powf if width == 32 else mpfr_ref.pow
        if width == 32:
            self.max, self.tiny, self.sub = F32_MAX, F32_TINY, F32_SUB
            self.flip = lambda x: from_bits32(bits32(x) ^ 0x80000000)
            self.clear = lambda x: from_bits32(bits32(x) & 0x7FFFFFFF)
            self.qnan_neg = from_bits32(0xFFC00000)
            self.snan = from_bits32(0x7F800001)
        else:
            self.max, self.tiny, self.sub = sys.float_info.max, sys.float_info.min, 5e-324
            self.flip = lambda x: from_bits(bits(x) ^ 0x8000000000000000)
            self.clear = lambda x: from_bits(bits(x) & 0x7FFFFFFFFFFFFFFF)
            self.qnan_neg = from_bits(0xFFF8000000000000)
            self.snan = from_bits(0x7FF0000000000001)

    def next_up(self, x):
        if self.width == 64:
            return math.nextafter(x, INF)
        if x != x or x == INF:
            return x
        if x == 0:
            return F32_SUB
        b = bits32(x)
        return from_bits32(b + 1 if x > 0 else b - 1)

    def next_down(self, x):
        return -self.next_up(-x)

    def nb(self, x):
        """x and its neighbours at the tier's precision."""
        return [self.next_down(x), x, self.next_up(x)]

    def specials(self):
        return [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 2.0, self.tiny, -self.tiny, self.sub, -self.sub, self.max,
                -self.max, INF, -INF, NAN, self.qnan_neg, self.snan]


T32 = Tier(32)
T64 = Tier(64)
TIERS = (T32, T64)


# ── Rust 1.100's semantics, as port-parity.md §0 records them (port plan §5 step 4) ──

def rmin(a, b):
    """`a.min(b)`: a NaN b gives a; otherwise the smaller, b when they compare equal (±0)."""
    if b != b:
        return a
    return a if a < b else b


def rmax(a, b):
    """`a.max(b)`: a NaN b gives a; otherwise the larger, b when they compare equal (±0)."""
    if b != b:
        return a
    return a if a > b else b


def rclamp(x, lo, hi):
    """`x.clamp(lo, hi)` (lo <= hi): NaN stays NaN, a zero keeps its sign."""
    if x < lo:
        x = lo
    if x > hi:
        x = hi
    return x


def clamp01(x):
    """jantu 1.2.0's `math::clamp01`: `x.max(0.0).min(1.0)`, so NaN gives 0 and -0 gives +0."""
    return rmin(rmax(x, 0.0), 1.0)


def rceil(x):
    """IEEE ceil, −0 kept: ceil(−0.5) is −0."""
    if x != x or math.isinf(x) or x == 0:
        return x
    c = float(math.ceil(x))
    return math.copysign(0.0, -1.0) if c == 0 and x < 0 else c


def as_usize(x):
    """Rust's saturating `x as usize` (64-bit): NaN and x <= −1 give 0, truncation inside, 2^64 and past usize::MAX;
    the port's i64 saturates at i64::MAX from 2^63 (ADR 002 row 7)."""
    if x != x or x < 0.0:
        return 0
    if x >= TWO63:
        return I64_MAX
    return int(x)


def fmod(x, y):
    """C fmod, exact (Python's math.fmod is IEEE's), with Annex F's specials: Rust's `x % y` on floats."""
    if x != x or y != y or math.isinf(x) or y == 0:
        return NAN
    if math.isinf(y):
        return x
    return math.fmod(x, y)


# ── the grids' generator (rasayan's xorshift64*) ──

LOG2_10 = 3.321928094887362


class Rng:
    def __init__(self, seed):
        self.s = max(seed, 1)

    def next(self):
        x = self.s
        x ^= x >> 12
        x ^= (x << 25) & 0xFFFFFFFFFFFFFFFF
        x ^= x >> 27
        self.s = x
        return (x * 0x2545F4914F6CDD1D) & 0xFFFFFFFFFFFFFFFF

    def unit(self):
        """Uniform in [0, 1): the top 53 bits as a fraction."""
        return float(self.next() >> 11) * (1.0 / 9007199254740992.0)

    def int(self, lo, hi):
        return lo + self.next() % (hi - lo + 1)

    def uniform(self, lo, hi):
        return lo + (hi - lo) * self.unit()

    def log_uniform(self, lo10, hi10):
        """Roughly 10^u, u uniform in [lo10, hi10): a binary exponent drawn uniformly over the binades, times a
        uniform mantissa in [1, 2); no transcendental."""
        lo = math.floor(lo10 * LOG2_10)
        hi = math.floor(hi10 * LOG2_10) - 1
        k = self.int(max(lo, -1074), min(hi, 1023))
        return (1.0 + self.unit()) * math.ldexp(1.0, k)


# ── constants ──

def upper_snake(name):
    """`SwarmField` → `SWARM_FIELD`; `HALF_SIBLING` stays."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).upper()


def cyr_base(it):
    """`kin::Relatedness::CLONE` → `KIN_RELATEDNESS_CLONE`; the module is its Cyrius module (`integration::soorat::…`
    → `SOORAT_…`)."""
    parts = it["path"].split("#")[0].split("::")
    if "#" in it["path"]:
        raise SystemExit(f"gen: {it['path']}: a repeated path needs a naming rule")
    if parts[0] == "integration":
        parts = parts[1:]
    return "_".join(upper_snake(p) for p in parts[:-1]) + "_" + parts[-1]


def doc_of(module, it):
    """The item's Rust doc comment (its first paragraph), or its trailing `//` comment, as text lines."""
    lines = rs.rust_text(module).split("\n")
    at = it["line"] - 1
    docs, k = [], at
    while k > 0:
        k -= 1
        s = lines[k].strip()
        if s.startswith("#["):
            continue
        if s.startswith("///"):
            rest = s[3:]
            docs.append((rest[1:] if rest.startswith(" ") else rest).rstrip())
        else:
            break
    docs = docs[::-1]
    if "" in docs:
        docs = docs[: docs.index("")]
    if not docs:
        m = re.search(r";\s*//\s*(.*)$", lines[at])
        if m:
            docs = [m.group(1)]
    return docs


def scalar_items():
    """[(item, {32: value, 64: value}, doc lines)] of every scalar const of the spec's library code; the coverage of all
    const / static items is proved here (each is a row)."""
    out, seen = [], 0
    for mod in rs.modules():
        src = rs.module_src(mod)
        items = rs.scan_items(mod, src)
        envs = {t: rs.module_env(items, t) for t in (32, 64)}
        for it in items:
            seen += 1
            vals = {t: rs.scalar_value(it, envs[t], t) for t in (32, 64)}
            if isinstance(vals[32], tuple):
                raise SystemExit(f"gen: {it['path']}: a tuple const needs a rule")
            out.append((it, vals, doc_of(mod, it)))
    if seen != len(out):
        raise SystemExit("gen: constants coverage does not add up")
    bases = [cyr_base(it) for it, _, _ in out]
    if len(set(bases)) != len(bases):
        raise SystemExit("gen: two constants map to one Cyrius name")
    return out


def constants():
    """Every scalar const and static of the spec's library code, class A: a float const once per tier (`const` with a
    binary32 output, `const64` with a binary64 one), an integer const once (`const`)."""
    m = g.Module("constants")
    for it, vals, _ in scalar_items():
        vis = f"{'pub' if it['pub'] else 'private'} {it['ty']}"
        if isinstance(vals[32], float):
            for t in TIERS:
                m.row(t.const_fn, "A", [g.s(it["path"])], [t.tok(vals[t.width])], f"{vis}, {t.ty} tier")
        else:
            m.row("const", "A", [g.s(it["path"])], [i(vals[32])], vis)
    return m


def f32_literal(v):
    """A decimal whose Cyrius f32 initialization (the binary64 of the text, rounded to binary32) is exactly v (D9)."""
    for prec in range(1, 10):
        text = f"{v:.{prec - 1}e}"
        if bits32(f32(float(text))) == bits32(v):
            return rs.positional_literal(float(text)) if float(text) != 0 else ("-0.0" if bits32(v) >> 31 else "0.0")
    raise SystemExit(f"gen: no f32 literal for {v!r} (needs a bit pattern, D9)")


def constants_data():
    """src/constants.cyr: every scalar const, both tiers (D4 names; D9 values)."""
    out = ["# jantu — constants", "#",
           "# GENERATED by scripts/oracle/gen.py from jantu 1.2.0's source (rust-old/, read as text). Do not edit.",
           f"# Regenerate: {REGENERATE}", "#",
           "# Every scalar const of the spec's library code. A float const has one value per precision tier (D1, D9): the",
           "# f32 tier's `JNT_<MODULE>_<SCOPE>_<NAME>` is the nearest binary32 of its decimal text (a typed f32 global:",
           "# Cyrius refused `const K: f32` until 6.7.23), and the f64 tier's `JNT64_…` the nearest binary64 of the same text. An",
           "# integer const is precision-free: one `const JNT_…`. Each float is written as the shortest decimal that",
           "# initializes it exactly (Cyrius has no exponent literals). tests/golden/constants.tsv pins every bit, and",
           "# tests/parity_const.cyr replays it. Each comment is the first paragraph of the Rust doc comment.", ""]
    for it, vals, doc in scalar_items():
        base = cyr_base(it)
        out += [f"# {d}" if d else "#" for d in doc]
        out.append(f"# Rust: jantu::{it['path']} ({'pub ' if it['pub'] else ''}{it['ty']})")
        if isinstance(vals[32], float):
            out.append(f"var JNT_{base}: f32 = {f32_literal(vals[32])};")
            out.append(f"var JNT64_{base}: f64 = {rs.positional_literal(vals[64])};")
        else:
            out.append(f"const JNT_{base} = {vals[32]};")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


# ── each module's Default and new literals (src/<module>_data.cyr) ──

# (module, type, constructor) whose struct literal's float fields become data: every `Default` and `new` literal of a
# module the port has reached.
MODULE_DATA = {
    "stress": [("StressState", "new")],
    "instinct": [("PriorityWeights", "default"), ("Instinct", "new")],
    "habituation": [("HabituationParams", "default"), ("StimulusResponse", "new")],
    "memory": [("MemoryTrace", "new")],
    "signals": [("Signal", "new")],
    "genetics": [("BehavioralGenome", "default_genome")],
    "circadian": [("CircadianClock", "new")],
}
FLOAT_LIT = re.compile(r"-?\d[\d_]*\.\d[\d_]*")


def ctor_pairs(src, ty, names, ctor):
    """(field, value text) pairs of `<ty>::<ctor>`'s struct literal: `impl Default`'s fn default, or the named fn of
    `impl <ty>` (`new`, `default_genome`)."""
    return rs.default_fields(src, ty, names) if ctor == "default" else rs.new_fields(src, ty, names, ctor)


def ctor_literals(module, ty, ctor):
    """[(field, literal text)] of the float fields of `<ty>::<ctor>`'s struct literal, in declaration order: a bare
    literal (`2.0`), or the one literal argument of a newtype constructor (`DriveLevel::new(0.5)`, whose clamp leaves
    a literal in [0, 1] as it is), or each literal argument of a struct's constructor (`HeritableTrait::new(0.5, 0.4)`),
    named `<field>_<parameter>` after the nested field the parameter sets, which that constructor must set as
    `<parameter>.clamp(0.0, 1.0)` (so a literal in [0, 1] is stored as it is). A field set from a parameter is skipped."""
    src = rs.module_src(module)
    names = rs.struct_names(src, ty)
    pairs = ctor_pairs(src, ty, names, ctor)
    out = []
    for f, v in pairs:
        m = re.fullmatch(r"(?:\w+::new\()?(" + FLOAT_LIT.pattern + r")\)?", v)
        if m:
            lit = m.group(1).replace("_", "")
            if "::new(" in v and not 0.0 <= float(lit) <= 1.0:
                raise SystemExit(f"gen: {ty}::{ctor}.{f} = {v}: a clamping constructor would change it")
            out.append((f, lit))
            continue
        m = re.fullmatch(r"(\w+)::new\((" + FLOAT_LIT.pattern + r"(?:, " + FLOAT_LIT.pattern + r")+)\)", v)
        if m:
            sub = m.group(1)
            lits = [x.strip().replace("_", "") for x in m.group(2).split(",")]
            params = rs.new_params(src, sub)
            sets = dict(rs.new_fields(src, sub, rs.struct_names(src, sub)))
            if len(params) != len(lits):
                raise SystemExit(f"gen: {ty}::{ctor}.{f} = {v}: {sub}::new takes {params}")
            for prm, lit in zip(params, lits):
                if sets.get(prm) != f"{prm}.clamp(0.0, 1.0)" or not 0.0 <= float(lit) <= 1.0:
                    raise SystemExit(f"gen: {ty}::{ctor}.{f} = {v}: {sub}::new would change {prm} = {lit}")
                out.append((f"{f}_{prm}", lit))
    return out


def ctor_ints(module, ty, ctor):
    """[(field, literal text)] of the integer fields `<ty>::<ctor>`'s struct literal sets from a bare literal (`0`), in
    declaration order: a count's start, shared by both tiers."""
    src = rs.module_src(module)
    names = rs.struct_names(src, ty)
    pairs = ctor_pairs(src, ty, names, ctor)
    return [(f, v.replace("_", "")) for f, v in pairs if re.fullmatch(r"\d[\d_]*", v)]


def module_data(module):
    """src/<module>_data.cyr: each listed constructor's float literals, both tiers (D4 names, D9 values)."""
    out = [f"# jantu — {module}.rs's Default and new literals", "#",
           "# GENERATED by scripts/oracle/gen.py from jantu 1.2.0's source (rust-old/, read as text). Do not edit.",
           f"# Regenerate: {REGENERATE}", "#",
           "# Each float field a constructor sets from a literal: the f32 tier's `JNT_<TYPE>_<CTOR>_<FIELD>` is the nearest",
           "# binary32 of the literal's text (a typed f32 global), the f64 tier's `JNT64_…` the nearest binary64 of the",
           "# same text. scripts/gen_f64.py renames the first to the second in the f64 tier; neither tier types a literal.",
           "# An integer field's literal (a count's start) is one `const JNT_…`, shared by both tiers.",
           ""]
    for ty, ctor in MODULE_DATA[module]:
        out.append(f"# Rust: jantu::{module}::{ty}::{ctor}()")
        for f, lit in ctor_literals(module, ty, ctor):
            base = f"{upper_snake(ty)}_{ctor.upper()}_{f.upper()}"
            out.append(f"var JNT_{base}: f32 = {f32_literal(f32(rs.decimal_to(lit, 32)))};")
            out.append(f"var JNT64_{base}: f64 = {rs.positional_literal(rs.decimal_to(lit, 64))};")
        for f, lit in ctor_ints(module, ty, ctor):
            out.append(f"const JNT_{upper_snake(ty)}_{ctor.upper()}_{f.upper()} = {lit};")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def parity_const():
    """tests/parity_const.cyr: the `const` / `const64` rows' dispatcher, one comparison per constant."""
    out = ["# parity_const.cyr — the `const` and `const64` rows of tests/golden/constants.tsv, answered from",
           "# src/constants.cyr.", "#", "# GENERATED by scripts/oracle/gen.py. Do not edit. Regenerate: " + REGENERATE, "",
           "# 1 when the row named a constant and its outputs were filled, -1 for an unusable row, 0 for an unknown name.",
           "# tier is 32 (`const`: the f32 tier's float, or an integer) or 64 (`const64`: the f64 tier's float).",
           "fn _par_const(tier): i64 {",
           "    if (_par_in_n != 1 || load64(_par_in_k) != 115) { return 0 - 1; }",
           "    var np = load64(_par_in_v);",
           "    var nl = load64(_par_in_l);"]
    for it, vals, _ in scalar_items():
        p = it["path"]
        base = cyr_base(it)
        if isinstance(vals[32], float):
            out.append(f"    if (tier == 32 && _par_eq(np, nl, \"{p}\") == 1) {{")
            out.append(f"        var c32: f32 = JNT_{base};")
            out.append("        _par_got_g(load32(&c32));")
            out.append("        return 1;")
            out.append("    }")
            out.append(f"    if (tier == 64 && _par_eq(np, nl, \"{p}\") == 1) {{")
            out.append(f"        var c64: f64 = JNT64_{base};")
            out.append("        _par_got_f(c64);")
            out.append("        return 1;")
            out.append("    }")
        else:
            out.append(f"    if (tier == 32 && _par_eq(np, nl, \"{p}\") == 1) {{")
            out.append(f"        _par_got_i(JNT_{base});")
            out.append("        return 1;")
            out.append("    }")
    out += ["    return 0;", "}"]
    for line in out:
        if len(line) > 120:
            raise SystemExit(f"gen: parity_const.cyr line over 120 columns: {line}")
    return "\n".join(out) + "\n"


# ── math ──

def clamp_bounds():
    """The distinct literal (lo, hi) pairs of the spec's `.clamp(lo, hi)` calls, each with lo <= hi (Rust panics
    otherwise, so a row there could not be meant), in both tiers' values."""
    pairs = set()
    for mod in rs.modules():
        for m in re.finditer(r"\.clamp\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\)", rs.module_src(mod)):
            pairs.add((m.group(1), m.group(2)))
    out = []
    for lo, hi in sorted(pairs):
        a, b = rs.decimal_to(lo, 32), rs.decimal_to(hi, 32)
        if not a <= b:
            raise SystemExit(f"gen: clamp({lo}, {hi}) has lo > hi")
        out.append((lo, hi))
    return out


def math_rows():
    """Each Rust float method jantu's library calls (port plan §8.1), in both tiers, over special values, jantu's
    ranges and seeded draws. Classes: A for the exact ones, B for one correctly rounded operation (sqrt), C for the
    correctly rounded transcendentals."""
    m = g.Module("math")
    bounds = clamp_bounds()
    for t in TIERS:
        rng = Rng(0x6A616E74 + t.width)  # "jant"
        T, R = t.tok, t.rnd
        fn = lambda name: f"{t.ty}::{name}"  # noqa: E731
        sp = t.specials()

        def draw(lo, hi):
            return R(rng.uniform(lo, hi))

        def draw_log(lo10, hi10):
            return R(rng.log_uniform(lo10, hi10))

        for x in sp:
            m.row(fn("abs"), "A", [T(x)], [T(t.clear(x))])
            m.row(fn("neg"), "A", [T(x)], [T(t.flip(x))], "Rust's -x: the sign bit flips")
            m.row(fn("is_finite"), "A", [T(x)], [g.b(math.isfinite(x))])
            m.row(fn("is_nan"), "A", [T(x)], [g.b(x != x)])

        # min / max: every ordered pair of specials, then levels in [0, 1] (drives, stress, signals).
        for a in sp:
            for b in sp:
                m.row(fn("min"), "A", [T(a), T(b)], [T(rmin(a, b))])
                m.row(fn("max"), "A", [T(a), T(b)], [T(rmax(a, b))])
        for _ in range(300):
            a, b = draw(-0.5, 1.5), draw(-0.5, 1.5)
            m.row(fn("min"), "A", [T(a), T(b)], [T(rmin(a, b))])
            m.row(fn("max"), "A", [T(a), T(b)], [T(rmax(a, b))])

        # clamp: every literal bound pair the spec's 97 `.clamp` calls use, at their edges and over the specials.
        for lo_t, hi_t in bounds:
            lo, hi = rs.decimal_to(lo_t, t.width), rs.decimal_to(hi_t, t.width)
            for x in sp + [lo, hi, t.next_down(lo), t.next_up(lo), t.next_down(hi), t.next_up(hi)]:
                m.row(fn("clamp"), "A", [T(x), T(lo), T(hi)], [T(rclamp(x, lo, hi))], f"clamp({lo_t}, {hi_t})")
        for _ in range(200):
            x = draw(-1.0, 2.0)
            m.row(fn("clamp"), "A", [T(x), T(0.0), T(1.0)], [T(rclamp(x, 0.0, 1.0))])

        # clamp01 (1.2.0's NaN-sanitising clamp: DriveLevel, HierarchyPosition).
        for x in sp + [t.next_down(1.0), t.next_up(1.0), t.next_up(0.0), t.next_down(0.0)]:
            m.row(fn("clamp01"), "A", [T(x)], [T(clamp01(x))])
        for _ in range(100):
            x = draw(-1.0, 2.0)
            m.row(fn("clamp01"), "A", [T(x)], [T(clamp01(x))])

        # ceil and `as usize`: soorat's grid (`ceil(extent / cell)` up to MAX_CELLS = 2^22, then `as usize`).
        ints = [0.0, 1.0, 2.0, 3.0, 63.0, 64.0, 2048.0, 4194303.0, 4194304.0, 4194305.0, 2.0 ** 23, 2.0 ** 24]
        xs = list(sp)
        for k in ints:
            xs += [R(k), t.next_up(R(k)), t.next_down(R(k)), R(k + 0.5), R(-k), t.next_down(R(-k))]
        for x in xs:
            m.row(fn("ceil"), "A", [T(x)], [T(rceil(x))])
        for x in xs + [R(TWO63), t.next_down(R(TWO63)), R(TWO64), R(1e30)]:
            u = as_usize(x)
            note = "ADR 002 row 7: saturates at i64::MAX" if x == x and x >= TWO63 else None
            m.row(fn("as_usize"), "A", [T(x)], [i(u)], note)
        for _ in range(200):
            q = R(draw_log(-3, 4) / draw_log(-3, 2))
            m.row(fn("ceil"), "A", [T(q)], [T(rceil(q))])
            m.row(fn("as_usize"), "A", [T(rceil(q))], [i(as_usize(rceil(q)))])

        # Integer → float (`n as f32`): counts (group sizes, encounters, reinforcements, day of year), u32's range.
        for n in [0, 1, 2, 365, 2 ** 24 - 1, 2 ** 24, 2 ** 24 + 1, 2 ** 24 + 3, 2 ** 31, U32_MAX - 1, U32_MAX]:
            m.row(fn("from_int"), "A", [i(n)], [T(R(float(n)))])
        for _ in range(100):
            n = rng.int(0, U32_MAX)
            m.row(fn("from_int"), "A", [i(n)], [T(R(float(n)))])

        # sqrt (B, one correctly rounded operation): group sizes (vigilance, dilution, bridge spread), specials.
        for x in sp + [3.0, 10.0, 1e6]:
            r = math.sqrt(x) if x == x and x >= 0 else (x if x == 0 or x != x else NAN)
            m.row(fn("sqrt"), "B", [T(R(x))], [T(R(r))])
        for _ in range(200):
            x = R(float(rng.int(1, 10 ** 6))) if rng.unit() < 0.5 else draw_log(-6, 6)
            m.row(fn("sqrt"), "B", [T(x)], [T(R(math.sqrt(x)))])

        # `x % m` (exact): the zeitgeber's fallback reduction modulo a period near 24 h, and other periods.
        periods = [24.0, 23.5, 25.0, 1.0, 12.0, 365.0, R(0.1)]
        ys = list(sp)
        for p in (24.0, 25.0):
            for k in (1, 2, 3, 100, 10 ** 4):
                for base in (p * k, -p * k):
                    ys += [R(base), t.next_up(R(base)), t.next_down(R(base))]
        for per in periods:
            for x in ys:
                m.row(fn("rem"), "A", [T(x), T(per)], [T(fmod(x, per))])
        for x in sp:
            for per in (0.0, -0.0, INF, NAN, -24.0):
                m.row(fn("rem"), "A", [T(x), T(per)], [T(fmod(x, per))])
        for _ in range(300):
            x = draw(-200.0, 200.0) if rng.unit() < 0.5 else (1.0 if rng.unit() < 0.5 else -1.0) * draw_log(-3, 7)
            per = periods[rng.int(0, len(periods) - 1)]
            m.row(fn("rem"), "A", [T(x), T(per)], [T(fmod(x, per))])

        # exp (C): decays exp(−rate·dt) (stress, habituation, memory), exp(−0.3·n) (hunt, social recognition), the
        # signal sigmoid's exp(−k·(s − θ)), the bridge's thermal curve; the subnormal and overflow ends.
        ends = ([-103.97208, -103.98, -87.33655, 88.72283, 88.7229, -1e-7, -1e-10] if t.width == 32 else
                [-745.1332191019411, -745.2, 709.78, 709.8, -1e-17, -6.43e-9, -1e-300])
        for x in sp + [R(v) for v in ends]:
            m.row(fn("exp"), "C", [T(x)], [T(t.exp(x))])
        for _ in range(800):
            x = -draw_log(-8, 3) if rng.unit() < 0.8 else draw(-10.0, 10.0)
            m.row(fn("exp"), "C", [T(x)], [T(t.exp(x))])

        # ln_1p (C): mating's competition count and landscape's refuge distance (both >= 0), and (−1, 0).
        for x in sp + [R(-0.75), R(-0.999999), R(1e-9), R(1e9)]:
            m.row(fn("ln_1p"), "C", [T(x)], [T(t.log1p(x))])
        for _ in range(500):
            x = draw_log(-10, 7) if rng.unit() < 0.8 else -R(rng.unit())
            m.row(fn("ln_1p"), "C", [T(x)], [T(t.log1p(x))])

        # sin (C): migration's seasonal pulse, sin(τ·day / 365) over the year; cos (C): circadian activity,
        # cos(τ·(hour − offset) / period − π). Plus wide bands.
        for x in sp + [R(math.pi), R(math.pi / 2), R(2 * math.pi), R(1e6), R(1e22)]:
            m.row(fn("sin"), "C", [T(x)], [T(t.sin(x))])
            m.row(fn("cos"), "C", [T(x)], [T(t.cos(x))])
        for _ in range(400):
            x = draw(0.0, 6.3) if rng.unit() < 0.7 else draw(-60.0, 60.0)
            m.row(fn("sin"), "C", [T(x)], [T(t.sin(x))])
            y = draw(-7.0, 7.0) if rng.unit() < 0.7 else draw(-60.0, 60.0)
            m.row(fn("cos"), "C", [T(y)], [T(t.cos(y))])

        # powf (C): Kleiber scaling mass^exponent (mass in (0, 1e5] kg, exponents near ±0.75) and migration's
        # mass^−0.3; with C99's specials.
        exps = [R(v) for v in (0.0, -0.0, 0.5, 1.0, 0.75, -0.25, 0.25, 0.667, -0.3, 2.0, INF, NAN)]
        bases = sp[:8] + [INF, NAN, R(3.0), R(70.0), R(0.02)]
        for a in bases:
            for b in exps:
                m.row(fn("powf"), "C", [T(a), T(b)], [T(t.pow(a, b))])
        for _ in range(800):
            a = draw_log(-3, 5)
            b = exps[rng.int(2, 8)] if rng.unit() < 0.5 else draw(-2.0, 2.0)
            m.row(fn("powf"), "C", [T(a), T(b)], [T(t.pow(a, b))])
    # 2.0.1 (audit X1), appended: `n as f32` / `as f64` past 2^53, where a conversion through binary64 rounds twice.
    # Each output is MPFR's one rounding of the integer's exact value (rs.decimal_to of its decimal text): binary32 ties
    # and their neighbours, i64's ends, and draws of every width.
    rng = Rng(0x58310000)
    big = [2 ** 53 - 1, 2 ** 53, 2 ** 53 + 1, 2 ** 54 + 2 ** 30, 2 ** 54 + 2 ** 30 + 1, 2 ** 54 + 2 ** 30 - 1,
           2 ** 62 + 2 ** 38, 2 ** 62 + 2 ** 38 + 1, 3 * 2 ** 60 + 2 ** 36 - 1, 2 ** 63 - 1, 2 ** 63 - 2 ** 39,
           2 ** 63 - 2 ** 39 - 1]
    big = big + [-n for n in big] + [-2 ** 63]
    for _ in range(60):
        w = rng.int(54, 63)
        n = (1 << (w - 1)) | (rng.int(0, (1 << 24) - 1) << (w - 25))
        n = n + rng.int(0, 6) - 3 + ((1 << (w - 26)) if rng.unit() < 0.5 else 0)
        big.append(min(n, 2 ** 63 - 1) if rng.unit() < 0.5 else -min(n, 2 ** 63))
    for t in TIERS:
        for n in big:
            m.row(f"{t.ty}::from_int", "A", [i(n)], [t.tok(rs.decimal_to(str(n), t.width))])
    return m


MIDPOINTS = HERE / "f32_midpoints.tsv"
MIDPOINT_FNS = {"exp": ("f32::exp", mpfr_ref.expf), "log1p": ("f32::ln_1p", mpfr_ref.log1pf),
                "sin": ("f32::sin", mpfr_ref.sinf), "cos": ("f32::cos", mpfr_ref.cosf),
                "powf": ("f32::powf", mpfr_ref.powf)}


def midpoint_rows():
    """Every binary32 argument at which an f32 function's binary64 result is a binary32 midpoint (P3's list,
    scripts/oracle/f32_midpoints.tsv: exp, log1p, sin and cos over all 2^32 inputs, powf over every positive base at
    the library's exponents), class C: the arguments its narrowing's tie-break decides. Each output is MPFR's
    correctly rounded binary32, and must equal the list's."""
    m = g.Module("midpoints")
    for line in MIDPOINTS.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, xb, yb, rb = line.split()
        fname, ref = MIDPOINT_FNS[name]
        args = [from_bits32(int(b, 16)) for b in xb.split(",")]
        want = ref(*args)
        if bits32(want) != int(rb, 16):
            raise SystemExit(f"gen: f32_midpoints.tsv: {name}(0x{xb}) lists 0x{rb}, MPFR gives 0x{bits32(want):08x}")
        m.row(fname, "C", [g.g(a) for a in args], [g.g(want)], f"binary64 result 0x{yb} is a binary32 midpoint (P3)")
    return m


# ── error (M1 part 1): JantuError's names, messages, Display and Debug text ──

ERROR_VARIANTS = ["InvalidBehavior", "InvalidDrive", "InvalidSocialState", "ComputationError"]


def error_variants():
    """[(variant, message)] of `JantuError`, in declaration order, read from the spec's text: each variant is a tuple
    variant over a String, and its message is its `#[error("…")]` format up to `: {0}`."""
    body = rs.block(rs.module_src("error"), r"pub enum JantuError \{")
    out = []
    for m in re.finditer(r'#\[error\("([^"]*)"\)\]\s*(\w+)\((\w+)\)', body):
        fmt, name, ty = m.group(1), m.group(2), m.group(3)
        if ty != "String" or not fmt.endswith(": {0}"):
            raise SystemExit(f"gen: JantuError::{name} is not a String tuple variant with `<message>: {{0}}`")
        out.append((name, fmt[:-len(": {0}")]))
    if [n for n, _ in out] != ERROR_VARIANTS:
        raise SystemExit(f"gen: JantuError's variants changed: {out}")
    return out


def debug_tuple(name, fields, alternate):
    """Rust's derived Debug of a tuple struct or variant (`Formatter::debug_tuple`) over the fields' own Debug texts:
    `Name(a, b)`, or with `{:#?}` one field a line, indented four spaces (the PadAdapter indents a field's own line
    breaks too), each followed by a comma."""
    if not alternate:
        return f"{name}(" + ", ".join(fields) + ")"
    return f"{name}(\n" + "".join("    " + fld.replace("\n", "\n    ") + ",\n" for fld in fields) + ")"


def error_rows():
    """error.rs (M1 part 1, ADR 002 row 2): each variant's message, read from its `#[error]` text; thiserror's
    Display (`<message>: <text>`) and the derived Debug, `{:?}` and `{:#?}` (`InvalidDrive("…")`), of every variant
    over texts that exercise every branch of a String's text; and Rust's `{:?}` of a str on its own (which soorat's
    String fields write too, at M6). A text is bytes, read as `String::from_utf8_lossy` reads them (ADR 002 row 2).
    Class A."""
    text_chars_checked()
    m = g.Module("error")
    rng = Rng(0x6A6E7465)  # "jnte"
    variants = error_variants()
    for name, msg in variants:
        m.row("error::JantuError::message", "A", [g.s(name)], [g.s(msg)])
    # The Rust tests' and doc test's payloads, then texts over every escaping branch.
    texts = [b"unknown instinct", b"negative hunger", b"a", b"b", b"c", b"d", b"", b"drive 1.5 out of [0, 1]",
             b'say "hi"', b"back\\slash", b"tab\there\nnewline", "café é \U0001f600".encode()]
    texts += [ch.encode() for ch in TEXT_CHARS] + LOSSY
    for name, msg in variants:
        for raw in texts:
            text = rs.from_utf8_lossy(raw)
            m.row("error::JantuError::display", "A", [g.s(name), g.sb(raw)], [g.s(f"{msg}: {text}")])
            m.row("error::JantuError::debug", "A", [g.s(name), g.sb(raw)],
                  [g.s(debug_tuple(name, [rs.debug_str(text)], False))])
            m.row("error::JantuError::debug_alt", "A", [g.s(name), g.sb(raw)],
                  [g.s(debug_tuple(name, [rs.debug_str(text)], True))])
    # A str's Debug text: every branch of `impl Debug for str`, over bytes read as from_utf8_lossy reads them.
    for raw in DEBUG_STR:
        m.row("error::str::debug", "A", [g.sb(raw)], [g.s(rs.debug_str(rs.from_utf8_lossy(raw)))])
    pool = [bytes([c]) for c in range(0x20, 0x7F)] + [bytes([c]) for c in range(0x00, 0x20)] + [b"\x7f"]
    pool += [ch.encode() for ch in TEXT_CHARS] + [b"\x80", b"\xc0", b"\xe2\x82", b"\xed\xa0", b"\xf4\x90", b"\xff"]
    for _ in range(120):
        raw = b"".join(pool[rng.int(0, len(pool) - 1)] for _ in range(rng.int(1, 12)))
        m.row("error::str::debug", "A", [g.sb(raw)], [g.s(rs.debug_str(rs.from_utf8_lossy(raw)))])
    error_json_rows(m)
    return m


# Code points the text rows use beyond ASCII, one per branch of Rust's escaping (mastishk's set). All were assigned by
# Unicode 6.0 (U+0378 and U+FFFF are unassigned in every version), so Python's unicodedata, whatever its version, and
# the stdlib's Unicode 18.0.0 tables agree on each one's category (guarded in text_chars_checked).
TEXT_CHARS = [
    "é",      # Ll, printable
    " ",      # Zs NO-BREAK SPACE: escaped
    "­",      # Cf SOFT HYPHEN: escaped
    "\u0085",      # Cc NEXT LINE: escaped
    "́",      # Mn COMBINING ACUTE ACCENT: grapheme-extended, escaped
    "⃝",      # Me COMBINING ENCLOSING CIRCLE: grapheme-extended, escaped
    "ா",      # Mc TAMIL VOWEL SIGN AA: printable but Other_Grapheme_Extend, escaped
    "ः",      # Mc DEVANAGARI SIGN VISARGA: printable, not grapheme-extended
    "ﾞ",      # Lm HALFWIDTH KATAKANA VOICED SOUND MARK: Other_Grapheme_Extend, escaped
    "‌",      # Cf ZERO WIDTH NON-JOINER: grapheme-extended, escaped
    "‍",      # Cf ZERO WIDTH JOINER: escaped
    " ",      # Zl LINE SEPARATOR: escaped
    " ",      # Zp PARAGRAPH SEPARATOR: escaped
    "͸",      # Cn (unassigned): escaped
    "﻿",      # Cf BYTE ORDER MARK: escaped
    "￿",      # Cn (noncharacter): escaped
    "�",      # So REPLACEMENT CHARACTER: printable
    "",      # Co private use: escaped
    "中",      # Lo CJK: printable
    "\U0001f600",  # So emoji: printable
    "\U0001d165",  # Mc MUSICAL SYMBOL COMBINING STEM: Other_Grapheme_Extend, escaped
    "\U000e0041",  # Cf TAG LATIN CAPITAL LETTER A: escaped
    "\U000e0100",  # Mn VARIATION SELECTOR-17: escaped
    "\U0010fffd",  # Co plane-16 private use: escaped
    "˿",      # Sk, the last code point below the Grapheme_Extend fast path: printable
    "̀",      # Mn, the first Grapheme_Extend code point: escaped
]
CATEGORIES_6_0 = {"͸": "Cn", "￿": "Cn"}

LOSSY = [b"a\x80b", b"\xc0\xaf", b"\xe2\x82", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xf0\x9f\x98", b"ok\xff"]

DEBUG_STR = [
    b"", b"Foraging", b"Alpha", b"arctic tern", b"it's", b'say "hi"', b"back\\slash", b"\x00\t\r\n",
    b"\x01\x1b\x1f\x7f", b" ~", "café".encode(), "é".encode(), "́start".encode(),
    "\U0001f600 中".encode(),
] + [ch.encode() for ch in TEXT_CHARS] + LOSSY


def text_chars_checked():
    """Fails when Python's unicodedata disagrees with Unicode 6.0+ on a TEXT_CHARS category (so a row would depend on
    the host's Unicode version)."""
    import unicodedata
    for ch in TEXT_CHARS:
        cat = unicodedata.category(ch)
        if cat == "Cn" and ch not in CATEGORIES_6_0:
            raise SystemExit(f"gen: U+{ord(ch):04X} is unassigned in this Python's Unicode {unicodedata.unidata_version}")


def ucd_data():
    """src/ucd.cyr: Unicode 18.0.0's Grapheme_Extend ranges outside Mn and Me (UPSTREAM(L8))."""
    extra = [(a, b, c) for a, b, c in rs.grapheme_extend_ranges() if c not in ("Mn", "Me")]
    points = sum(b - a + 1 for a, b, _ in extra)
    out = [
        "# ucd.cyr — the Unicode property jantu's text writers need beyond the stdlib's",
        "#",
        "# GENERATED by scripts/oracle/gen.py from scripts/oracle/ucd/GraphemeExtend-18.0.0.txt (the Grapheme_Extend",
        "# section of Unicode 18.0.0's DerivedCoreProperties.txt). Do not edit. Regenerate:",
        f"# {REGENERATE}",
        "#",
        "# Rust's `{:?}` of a str escapes every Grapheme_Extend char (src/error.cyr, _jnt_debug_str). Grapheme_Extend is",
        "# Mn + Me + Other_Grapheme_Extend. lib/unicode/categories.cyr (Unicode 18.0.0) gives Mn and Me by",
        f"# unicode_category, and has no Grapheme_Extend; this table holds the {len(extra)} ranges ({points} code points)",
        "# outside Mn and Me, as (first, last) pairs in ascending order.",
        "# UPSTREAM(L8): cyrius:docs/development/issues/2026-12-02-unicode-has-no-grapheme-extend.md (mastishk's draft)",
        "#   replace with lib/unicode's Grapheme_Extend once it has one; parity: every error::str::debug row",
        "",
        "# The number of (first, last) pairs in _JNT_UCD_GE_EXTRA.",
        f"const _JNT_UCD_GE_EXTRA_N = {len(extra)};",
        "",
        f"var _JNT_UCD_GE_EXTRA: i64[{2 * len(extra)}] = {{",
    ]
    pairs = [f"0x{a:05X}, 0x{b:05X}" for a, b, _ in extra]
    for k in range(0, len(pairs), 4):
        out.append("    " + ", ".join(pairs[k:k + 4]) + ("," if k + 4 < len(pairs) else ""))
    out.append("};")
    return "\n".join(out) + "\n"


# ── the binary32 fast paths' tables (src/crf32_data.cyr) ──

def fixed_bits(x, prec):
    """The Fraction x rounded to prec significant bits, nearest even, as a Fraction."""
    if x == 0:
        return x
    e = x.numerator.bit_length() - x.denominator.bit_length()
    scale = Fraction(2) ** (prec - 1 - e)
    if abs(x) * scale < 2 ** (prec - 1):
        scale *= 2
    return Fraction(round(x * scale)) / scale


def sin_cos_exact(x):
    """(sin x, cos x) of a Fraction 0 <= x < 1 as Fractions, to under 2^-300, by their Taylor series."""
    s, c, term, k = Fraction(0), Fraction(0), Fraction(1), 0
    while abs(term) > Fraction(1, 1 << 300):
        if k % 2 == 0:
            c += term if k % 4 == 0 else -term
        else:
            s += term if k % 4 == 1 else -term
        k += 1
        term = term * x / k
    return s, c


def pi_fraction():
    """pi to under 2^-290, by Machin's formula 16 atan(1/5) - 4 atan(1/239) in integers."""
    scale = 1 << 320

    def atan_inv(n):
        total, term, k, sign = 0, scale // n, 1, 1
        while term:
            total += sign * (term // k)
            term //= n * n
            k += 2
            sign = -sign
        return total

    return Fraction(16 * atan_inv(5) - 4 * atan_inv(239), scale)


def crf32_tables():
    """{name: ([words], comment lines)} of the tables and {name: (word, comment)} of the scalars the binary32 fast paths
    of src/crf32.cyr read, each rounded once from its exact value (Python's `fractions` and `decimal` only: a
    Fraction's float is its nearest double, and Decimal's exp and ln are correctly rounded at 90 digits)."""
    with decimal.localcontext() as ctx:
        ctx.prec = 90
        ln2d = decimal.Decimal(2).ln()
        ln2 = Fraction(ln2d)
        exp_t = [float(Fraction((ln2d * j / 512).exp())) for j in range(512)]
        ln_t = []
        for j in range(512):
            lo, hi = (Fraction(from_bits(0x3FE7FC0000000000 + ((j + k) << 43))) for k in (0, 1))
            inv = 2 / (lo + hi)
            q = 512 if inv > 1 else 1024
            c = Fraction(round(inv * q), q)
            v = -Fraction((decimal.Decimal(c.numerator) / decimal.Decimal(c.denominator)).ln())
            high = float(v)
            ln_t += [float(c), high, float(v - Fraction(high))]
    sc_t = []
    for k in range(202):
        sc_t += [float(v) for v in sin_cos_exact(Fraction(k, 256))]
    pio2 = pi_fraction() / 2
    l1 = fixed_bits(ln2 / 512, 33)
    ln2h = fixed_bits(ln2, 42)
    p1 = fixed_bits(pio2, 33)
    p2 = fixed_bits(pio2 - p1, 33)
    tables = [
        ("_JNT_CRF_EXP_T", exp_t, ["2^(j/512) for j = 0 ... 511, one word per j."]),
        ("_JNT_CRF_LN_T", ln_t,
         ["ln: x = 2^E * m, m in [0.74951171875, 1.4990234375), j = the 9 bits of bits(x) - 0x3FE7FC0000000000 below the",
          "exponent field. Three words per j at index 3j: c_j, 1/m at the middle of interval j rounded to a multiple of",
          "2^-9 (above 1) or 2^-10 (below), so r = m * c_j - 1 is exact for a short m and |r| < 2^-9; then -ln(c_j) as a",
          "double-double. Interval 256 holds m = 1: c = 1, -ln c = 0."]),
        ("_JNT_CRF_SC_T", sc_t,
         ["sin(i/256) then cos(i/256) for i = 0 ... 201, two words per i at index 2i (|r| <= pi/4 after the reduction,",
          "so |round(256 r)| <= 201)."]),
    ]
    scalars = [
        ("_JNT_CRF_EXP_INVLN2N", 512 / ln2, "512/ln 2"),
        ("_JNT_CRF_EXP_LN2N", ln2 / 512, "ln 2/512"),
        ("_JNT_CRF_EXP_L1", l1, "ln 2/512 to 33 bits, so k * L1 is exact for |k| < 2^20"),
        ("_JNT_CRF_EXP_L2", ln2 / 512 - l1, "ln 2/512 - L1"),
        ("_JNT_CRF_LN2H", ln2h, "ln 2 to 42 bits, so e * LN2H is exact for |e| < 2^11"),
        ("_JNT_CRF_LN2M", ln2 - ln2h, "ln 2 - LN2H"),
        ("_JNT_CRF_INVPIO2", 1 / pio2, "2/pi"),
        ("_JNT_CRF_P1", p1, "pi/2 to 33 bits, so k * P1 is exact for |k| < 2^20"),
        ("_JNT_CRF_P2", p2, "pi/2 - P1 to 33 bits"),
        ("_JNT_CRF_P3", pio2 - p1 - p2, "pi/2 - P1 - P2"),
        ("_JNT_CRF_R3", Fraction(1, 3), "1/3"),
        ("_JNT_CRF_R5", Fraction(1, 5), "1/5"),
        ("_JNT_CRF_R6", Fraction(1, 6), "1/6"),
        ("_JNT_CRF_R7", Fraction(1, 7), "1/7"),
        ("_JNT_CRF_R24", Fraction(1, 24), "1/24"),
        ("_JNT_CRF_R120", Fraction(1, 120), "1/120"),
    ]
    return tables, [(name, float(v), what) for name, v, what in scalars]


def crf32_data():
    """src/crf32_data.cyr: crf32_tables as Cyrius constants."""
    tables, scalars = crf32_tables()
    out = ["# crf32_data.cyr — the tables of the binary32 fast paths in src/crf32.cyr (ADR 003)", "#",
           "# GENERATED by scripts/oracle/gen.py (crf32_tables): do not edit. Regenerate:", f"# {REGENERATE}", "#",
           "# Every entry is a double rounded once, to nearest even, from its exact value. A table is a `const` string literal",
           "# of little-endian 64-bit words: word k is load64(NAME + 8 * k), read without `&` (a const has no storage)."]
    for name, words, doc in tables:
        out += [""] + [f"# {d}" for d in doc] + [f"# {8 * len(words):,} bytes: {len(words):,} words."]
        out.append(f'const {name} = "'
                   + "".join(f"\\x{b:02X}" for w in words for b in struct.pack("<d", w)) + '";   #skip-lint')
    out += ["", "# The scalars, as bit patterns (`var c: f64 = NAME;` takes the bits)."]
    for name, v, what in scalars:
        out.append(f"const {name} = 0x{bits(v):016X};   # {what}")
    return "\n".join(out) + "\n"


# ── logging (M1 part 2): the level JANTU_LOG gives jantu's subscriber ──
#
# logging.rs builds `EnvFilter::try_from_env("JANTU_LOG").unwrap_or_else(|_| EnvFilter::new("warn"))`
# (tracing-subscriber 0.3) and installs it as the process's subscriber. jantu emits no events, so what the filter
# decides is the level of everyone else's: the host's events, under targets no `jantu` directive matches. The port
# reads the directives whose effect on those is one level, and refuses the rest (ADR 002 row 13). This is that
# grammar, mastishk's (from rasayan 2.0.1's scripts/oracle/validate.py, whose rows came from Rust's own filter): a
# comma-separated list of level words (a name in any ASCII case, or a decimal 0-5; after `jantu=` an optional `+`)
# and `jantu`, `jantu=`, `jantu=<word>` items. The level is the last word's. A `jantu` item is read and checked, but
# it sets the level of jantu's own targets only, which have no events: a list with no level word is OFF for
# everything else, as Rust's filter enables nothing that no directive matches. A value outside the grammar is refused
# and `warn` applies; so does a variable that is not UTF-8, which Rust's `env::var` refuses. Each row's output is the
# level the port applies; the refused rows are noted, and scripts/oracle/logging_xcheck.py compares every form with
# what Rust's filter gave it for rasayan.

LOG_NAMES = {b"trace": "TRACE", b"debug": "DEBUG", b"info": "INFO", b"warn": "WARN", b"error": "ERROR", b"off": "OFF"}
LOG_DIGITS = {0: "OFF", 1: "ERROR", 2: "WARN", 3: "INFO", 4: "DEBUG", 5: "TRACE"}
CRATE = b"jantu"
LOG_DEFAULT = "WARN"   # EnvFilter::new("warn")


def log_word(w, plus):
    if plus and w.startswith(b"+"):
        w = w[1:]
    if re.fullmatch(rb"[0-9]+", w):
        return LOG_DIGITS.get(int(w))
    return LOG_NAMES.get(w.lower()) if w.isascii() else None


def log_list(text, empty, crate_wins=False):
    """The level of a list in the grammar, or None outside it. jantu's model (the default): the last level word's,
    `empty` when there is none. With crate_wins, rasayan's and mastishk's (for crates that emit events): the last crate
    item's level wins over the words."""
    target = word = None
    for item in text.split(b","):
        if not item:
            continue
        if item.startswith(CRATE):
            rest = item[len(CRATE):]
            if rest in (b"", b"="):
                target = "TRACE"
            elif rest.startswith(b"="):
                target = log_word(rest[1:], True)
                if target is None:
                    return None
            else:
                return None
        else:
            word = log_word(item, False)
            if word is None:
                return None
    if crate_wins:
        return target or word or empty
    return word or empty


def log_level_of(env):
    """(level, refused): the level jantu's subscriber gives the host's events for JANTU_LOG `env` (None: unset), and
    whether the port refused the variable."""
    if env is not None:
        try:
            env.decode("utf-8")
            lv = log_list(env, "OFF")
        except UnicodeDecodeError:
            lv = None
        if lv is not None:
            return lv, False
        return LOG_DEFAULT, True
    return LOG_DEFAULT, False


# JANTU_LOG forms: rasayan 2.0.1's rows' forms, in its order (tests/golden/logging.tsv there; mastishk's carried them
# over too), the crate's name and its prefixes (`jant`, `j`, `jan`) carried over to jantu's, and its modules to
# jantu's (`stress` and `kin` are modules, `hab` is a prefix of `habituation`). jantu emits no events, so no module is
# special: every per-module form is refused.
def _c(s):
    return s.replace(b"{c}", CRATE).replace(b"{p}", CRATE[:-1])


LOG_ENV_FORMS = [_c(s) for s in [
    b"trace", b"TRACE", b"Trace", b"debug", b"DEBUG", b"Debug", b"info", b"INFO", b"Info", b"warn", b"WARN", b"Warn",
    b"error", b"ERROR", b"Error", b"off", b"OFF", b"Off", b"", b" ", b"\t", b",", b",,",
    b"0", b"1", b"2", b"3", b"4", b"5", b"6", b"-1", b"deb", b"inf", b"err", b"warning", b"verbose", b"all", b"none",
    b"infoo", b"debug!", b"tracee", b"05", b"003", b"0000000000000000000005", b"99999999999999999999999", b"+3", b"+",
    b"-0", b"1.0", b" debug", b"debug ", b"\tdebug", b"debug\t", b"debug\n", b" debug ", b"de bug",
    b"{c}=trace", b"{c}=debug", b"{c}=info", b"{c}=warn", b"{c}=error", b"{c}=off", b"{c}=DEBUG", b"{c}=Warn",
    b"{c}=3", b"{c}", b"{c}=", b"=debug", b"{c}==debug", b"{c}=debug=info", b"Jantu=debug", b"JANTU=debug",
    b"{c} =debug", b"{c}= debug", b" {c}=debug", b"{c}=debug ", b"{c}=verbose", b"{c}:debug", b"{c}=+3", b"{c}=03",
    b"{c}=+", b"{c}=6", b"{c}=-1", b"{c}=0", b"{c}=OFF,debug", b"{c},warn", b"{c}=,info",
    b"other=debug", b"bhava=trace", b"{c}x=debug", b"{p}=debug", b"j=trace", b"jan=warn", b"::=debug",
    b"{c}::stress=debug", b"{c}::kin=trace", b"{c}::hab=trace", b"{c}::habituation=trace", b"{c}::stress",
    b"{c}::=trace", b"{c}::swarm=warn,{c}=trace",
    b"debug,info", b"info,debug", b"warn,trace", b"info,{c}=debug", b"{c}=debug,warn", b"warn,{c}=trace",
    b"{c}=debug,{c}=warn", b"{c}=warn,{c}=debug", b"debug,", b",debug", b"debug,,info", b"other=trace,{c}=error",
    b"{c}=trace,other=off", b"{c}::memory=trace,{c}=warn", b"debug,{c}=off", b"off,{c}::stress=trace",
    b"[span]=debug", b"{c}[span]=debug", b"{c}[{x}]=debug", b"[{x=1}]=trace", b"{c}[]=debug", b"[", b"{c}[",
    b"{c}[span", b"]=debug", b"{c}[{x=]=debug", b"{c}=debug;info", b"debug info", b"=", b"==", b"{c}==", b"info=",
    b"/debug", "débug".encode(), "{c}=débug".encode(), "जन्तु=debug".encode(),
    b"debug\xff", b"\xfe",
]]


def logging_rows():
    """logging.rs (M1 part 2): `try_init`'s filter over every JANTU_LOG form, and the variable unset. Class A; one
    LevelFilter per row, the level the port applies to the host's events."""
    m = g.Module("logging")

    def row(ins, env):
        lv, refused = log_level_of(env)
        m.row("logging::init", "A", ins, [g.e("LevelFilter", lv)], "refused by the port (ADR 002 row 13)" if refused
              else None)

    row([g.NONE], None)
    for env in LOG_ENV_FORMS:
        row([g.sb(env)], env)
    return m


# ── JSON (M1 part 3, D6, ADR 004): serde_json 1.0.154's text and serde's derive on read ──
#
# The model of src/json.cyr's helpers. Writers: serde_json's text (rustsrc.json_float for a float; its String escapes;
# integers and bools). Readers, on a whole document: a float is the value nearest the number's decimal text at the
# tier's precision (MPFR's correctly rounded decimal conversion, rustsrc.decimal_to), refused when the text is past
# binary64's range (serde_json's "number out of range"); an unsigned integer is a JSON integer in range; a String is a
# JSON string whose bytes are UTF-8. scripts/oracle/json_xcheck.py compares these models with serde_json's own text
# and decisions, recorded by selah and rasayan.

JSON_WS = b" \t\n\r"
JSON_NUMBER = re.compile(rb"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?")


def json_number_text(doc):
    """The number of a document that is one JSON number (JSON whitespace around it allowed), or None."""
    body = doc.strip(JSON_WS)
    if not JSON_NUMBER.fullmatch(body):
        return None
    return body.decode()


def json_read_float(doc, width):
    """A float field's value from a document, or None when serde_json refuses it: the binary32 (width 32) or binary64
    nearest the number's text. A text past binary64's range is refused; an f32 past binary32's range is ±∞, as 1.x's
    `as f32` gives it. An integer is the same rounding of its exact value (`as f32` / `as f64`)."""
    t = json_number_text(doc)
    if t is None:
        return None
    if math.isinf(rs.decimal_to(t, 64)):
        return None
    return rs.decimal_to(t, width)


def json_read_uint(doc, bits_):
    """An unsigned integer field (u32: 32, u64 / usize: 64) from a document, or None: a JSON integer token (no
    fraction or exponent, no minus sign: serde_json reads `-0` as a float) in range."""
    t = json_number_text(doc)
    if t is None or t.startswith("-") or any(c in t for c in ".eE"):
        return None
    v = int(t)
    return v if v < (1 << bits_) else None


def json_read_bool(doc):
    body = doc.strip(JSON_WS)
    return {b"true": 1, b"false": 0}.get(body)


def json_str(text):
    """serde_json's text of a String: quoted, `"` and `\\` escaped, `\\b \\t \\n \\f \\r`, the other C0 controls as
    `\\u00xx`, everything else raw. Python's json.dumps(ensure_ascii=False) escapes exactly these (json_xcheck.py checks
    it against serde_json's recorded text)."""
    import json
    return json.dumps(text, ensure_ascii=False)


class JsonRefused(Exception):
    pass


class JNum:
    """A JSON number as its document writes it (json_value keeps the text, so nothing rounds through a Python float)."""
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text


# The documents jantu refuses where serde_json reads them, each in a member serde's derive skips unread (bayan refuses
# them, ADR 002): json_value refuses them too, and json_xcheck.py counts them as mapped.
BAYAN_GAPS = ("too deep", "lone surrogate escape")


def lone_surrogate_escape(doc):
    """1 when a string of doc holds a `\\uD800`–`\\uDFFF` escape that is not half of a surrogate pair (bayan refuses
    one anywhere; serde_json only in a string it reads)."""
    i, n, inside, pending = 0, len(doc), False, False
    while i < n:
        c = doc[i]
        if not inside:
            inside = c == 0x22
            i += 1
            continue
        if c == 0x5C and i + 1 < n:
            if doc[i + 1] == 0x75 and i + 5 < n:
                try:
                    u = int(doc[i + 2:i + 6], 16)
                except ValueError:
                    return 0
                if 0xD800 <= u <= 0xDBFF:
                    if pending:
                        return 1
                    pending = True
                elif 0xDC00 <= u <= 0xDFFF:
                    if not pending:
                        return 1
                    pending = False
                elif pending:
                    return 1
                i += 6
                continue
            if pending:
                return 1
            i += 2
            continue
        if pending:
            return 1
        if c == 0x22:
            inside = False
        i += 1
    return 0


def is_utf8_text(s):
    """1 when a decoded JSON string came from UTF-8 bytes: json_value decodes raw bytes that are not UTF-8 to lone
    surrogates (surrogateescape), and has refused every lone surrogate escape, so any surrogate left is such a byte."""
    return not any(0xD800 <= ord(ch) <= 0xDFFF for ch in s)


def json_value(doc):
    """A whole document as src/json.cyr's tree holds it, every object as ("obj", its (key, value) pairs), a repeated key
    kept, and every number as a JNum; raises JsonRefused(reason) where jantu refuses the text: not one RFC 8259 value
    (NaN and Infinity included, bytes that are not UTF-8 outside a string), a raw control character in a string, or one
    of BAYAN_GAPS anywhere: more than 128 nested containers (the root counts; a scalar does not), a lone surrogate
    escape. A string's bytes are not judged here: serde_json checks the UTF-8 of a string it reads (is_utf8_text) and
    skips one it ignores."""
    import json
    if lone_surrogate_escape(doc):
        raise JsonRefused("lone surrogate escape")
    text = doc.decode("utf-8", "surrogateescape")

    def constant(name):
        raise JsonRefused(name)

    try:
        v = json.loads(text, parse_constant=constant, object_pairs_hook=lambda ps: ("obj", ps), parse_int=JNum, parse_float=JNum)
    except (ValueError, RecursionError):
        raise JsonRefused("not JSON")

    def depth(x):
        if isinstance(x, list):
            return 1 + max((depth(e) for e in x), default=0)
        if isinstance(x, tuple):
            return 1 + max((depth(e) for _, e in x[1]), default=0)
        return 0
    if depth(v) > 128:
        raise JsonRefused("too deep")
    return v


def json_node_float(node, width):
    """A float field's value from a document's node (json_value's), or None: as json_read_float."""
    if not isinstance(node, JNum):
        return None
    return json_read_float(node.text.encode(), width)


def serde_struct(v, names):
    """The nodes of a struct's fields, by serde derive's rules (src/json.cyr's `_jnt_jr_struct`), or None: an object by
    field name, every key UTF-8, unknown members skipped and every field present once, or an array of exactly the fields,
    in order."""
    if isinstance(v, list):
        return v if len(v) == len(names) else None
    if not isinstance(v, tuple) or not all(is_utf8_text(k) for k, _ in v[1]):
        return None
    got = {n: [x for k, x in v[1] if k == n] for n in names}
    if any(len(xs) != 1 for xs in got.values()):
        return None
    return [got[n][0] for n in names]


def serde_unit(v, names):
    """A unit variant's index among names, externally tagged (`"Name"` or `{"Name":null}`), or None."""
    if isinstance(v, str):
        key = v
    elif isinstance(v, tuple) and len(v[1]) == 1 and v[1][0][1] is None:
        key = v[1][0][0]
    else:
        return None
    return names.index(key) if key in names else None


def json_read_string(doc):
    """A String field's text (UTF-8 bytes) from a document, or None."""
    try:
        v = json_value(doc)
    except JsonRefused:
        return None
    return v.encode("utf-8") if isinstance(v, str) and is_utf8_text(v) else None


def json_error_read(doc):
    """A JantuError from a document as serde reads its externally tagged form: (variant, text bytes), or None. The
    document is one object with exactly one member, keyed by a variant's name, whose value is a String."""
    try:
        v = json_value(doc)
    except JsonRefused:
        return None
    if not isinstance(v, tuple) or len(v[1]) != 1:
        return None
    key, val = v[1][0]
    if key not in ERROR_VARIANTS or not isinstance(val, str) or not is_utf8_text(val):
        return None
    return key, val.encode("utf-8")


def json_error_write(variant, raw):
    """serde_json's text of `JantuError::<variant>(String::from_utf8_lossy(raw))`."""
    return '{"' + variant + '":' + json_str(rs.from_utf8_lossy(raw)) + "}"


def g_bits(b):
    """A `g:` token from a binary32 bit pattern (NaN payloads kept)."""
    return g.Tok(f"g:{b:08x}", g.rust_debug_f32(from_bits32(b)))


def f_bits(b):
    """An `f:` token from a binary64 bit pattern."""
    return g.Tok(f"f:{b:016x}", g.rust_debug_f64(from_bits(b)))


def json_floats32(rng):
    """The binary32 patterns the f32 rows write: the spec's literals, specials and NaN payloads, the layout's edges
    (serde_json's f32 text is positional for decimal exponents −6 … 12), every binade's first value with its
    neighbours, the binary32 nearest every power of ten with its neighbours, integers about 2^24, uniform draws in
    [0, 1) and random patterns; both signs. (structured, random) lists of patterns."""
    vals = set()
    for _, _, text in rs.float_literals():
        vals.add(bits32(rs.decimal_to(text, 32)))
    vals |= {0x00000000, 0x7F800000, 0x7FC00000, 0x7F800001, 0x7FFFFFFF, 0x00000001, 0x007FFFFF, 0x00800000,
             0x7F7FFFFF, 0x7F7FFFFE}
    for e in range(-149, 128):
        b = bits32(math.ldexp(1.0, e))
        vals |= {b, b + 1, b - 1}
    for k in range(-45, 39):
        b = bits32(rs.decimal_to(f"1e{k}", 32))
        if b < 0x7F800000:
            vals |= {b, b + 1, b - 1}
    for n in [1, 2, 3, 7, 10, 100, 1000, 65535, 16777215, 16777216, 16777217, 16777218, 33554432, 33554436]:
        vals.add(bits32(f32(float(n))))
    vals = {b for b in vals if 0 <= b <= 0x7FFFFFFF}
    structured = sorted(vals | {b | 0x80000000 for b in vals})
    rand = []
    for _ in range(3000):
        rand.append(bits32(f32(rng.unit())))
    for _ in range(5000):
        rand.append(rng.int(0, 0x7F7FFFFF) | (rng.int(0, 1) << 31))
    seen = set(structured)
    rand = [b for b in rand if not (b in seen or seen.add(b))]
    return structured, rand


def json_floats64(rng):
    """The binary64 patterns the f64 rows write, as json_floats32 chooses them, plus every binade's first value and
    binary32 values widened (1.x documents read by the f64 tier)."""
    vals = set()
    for _, _, text in rs.float_literals():
        vals.add(bits(rs.decimal_to(text, 64)))
    vals |= {0, 0x7FF0000000000000, 0x7FF8000000000000, 0x7FF0000000000001, 1, 0x000FFFFFFFFFFFFF,
             0x0010000000000000, 0x7FEFFFFFFFFFFFFF}
    for e in range(-1074, 1024):
        vals.add(bits(math.ldexp(1.0, e)))
    for k in range(-323, 309):
        b = bits(rs.decimal_to(f"1e{k}", 64))
        if b < 0x7FF0000000000000:
            vals |= {b, b + 1, b - 1}
    for n in [9007199254740991, 9007199254740992, 9007199254740993, 2**63, 2**64 - 1, 2**64]:
        vals.add(bits(float(n)))
    vals = {b for b in vals if 0 <= b <= 0x7FFFFFFFFFFFFFFF}
    structured = sorted(vals | {b | (1 << 63) for b in vals})
    rand = []
    for _ in range(2000):
        rand.append(bits(rng.unit()))
    for _ in range(1000):
        rand.append(bits(float(from_bits32(rng.int(0, 0x7F7FFFFF)))))
    for _ in range(4000):
        rand.append(rng.int(0, 0x7FEFFFFFFFFFFFFF) | (rng.int(0, 1) << 63))
    seen = set(structured)
    rand = [b for b in rand if not (b in seen or seen.add(b))]
    return structured, rand


def json_layouts(x, width):
    """The texts a document may hold for a finite x: serde_json's own, and the same shortest digits in the other layout
    (positional or exponent), as another writer would put them."""
    t = rs.json_float(x, width)
    out = [t]
    if x != 0:
        d, k = rs.shortest_digits(x, width, True)
        sign = "-" if x < 0 else ""
        for alt in (sign + rs.positional(d, k, True), rs._exp_form(sign, d, k, True)):
            if alt not in out:
                out.append(alt)
    return out


def exact_decimal(x):
    """x's exact decimal expansion, positional (a binary64 is a finite decimal)."""
    from decimal import Decimal
    return format(Decimal(x), "f")


def f32_midpoint_texts(m):
    """Texts on and beside the binary32 midpoint m > 0 (a binary64): its shortest binary64 digits (which read back to m
    in binary64 but lie off it), its exact expansion (a tie: to even), the expansion with a digit past it (just above),
    the expansion lowered in its last place (just below), and the same two past 800 kept digits (decided by a sticky
    digit)."""
    from decimal import Decimal
    e = exact_decimal(m)
    out = [repr(m), e]
    if "." in e:
        above = e + "1"
        below = e[:-1] + str(int(e[-1]) - 1) + "9999"
        long_above = e + "0" * 900 + "1"
    else:
        above = e + ".0000000000000000000000001"
        below = format(Decimal(e) - Decimal("1e-25"), "f")
        long_above = e + "." + "0" * 900 + "1"
    out += [above, below, long_above]
    return out


def f32_midpoints(rng):
    """Binary32 midpoints (as binary64 values): the subnormal ones 2^-150 and 3·2^-150, the first normal's, those above
    1 and 2^24, the overflow threshold f32::MAX + 2^103, and seeded ones over every binade."""
    ms = [math.ldexp(1.0, -150), 3 * math.ldexp(1.0, -150), F32_TINY - math.ldexp(1.0, -150), 1.0 + 2.0 ** -24,
          16777217.0, F32_MAX + 2.0 ** 103, 1152921573326323712.0]
    for _ in range(150):
        b = rng.int(1, 0x7F7FFFFE)
        a = from_bits32(b)
        ms.append((a + from_bits32(b + 1)) / 2)
    return ms


JSON_MALFORMED = [b"", b" ", b"01", b"-01", b"1.", b".5", b"+1", b"-", b"1e", b"1e+", b"1.e5", b"0x10", b"NaN",
                  b"Infinity", b"-Infinity", b"null", b"true", b"\"1\"", b"[1]", b"{}", b"1 2", b"1,", b"--1",
                  b"\xef\xbb\xbf1", b"1\x00", b"\x0c1", b"1e5.5"]
JSON_RANGE = [b"1e39", b"-1e39", b"3.4028235e38", b"3.4028236e38", b"3.4028235677973366e38", b"-3.4028235677973366e38",
              b"3.40282356779733661637539395458142568448e38", b"1e-46", b"-1e-46", b"7e-46", b"7.1e-46", b"1e-45",
              b"1.401298464324817e-45", b"1e308", b"1.7976931348623157e308", b"1.7976931348623158e308",
              b"1.7976931348623159e308", b"-1.7976931348623159e308", b"1e309", b"1e400", b"-1e400", b"1e-400",
              b"-1e-400", b"4.9e-324", b"2.4e-324", b"2.5e-324", b"1e1000000", b"1e-1000000", b"-1e-1000000",
              b"1.5e+0000000000000000001", b"0.000000000000000000000000000000000000000000000001e48", b" 0.5 ",
              b"\t\n\r-0.0\r\n", b"-0", b"-0.0", b"0e0", b"-0e-0", b"0.0e5"]
JSON_INTEGERS = [0, 1, 7, 255, 4294967295, 4294967296, 16777216, 16777217, 16777219, 33554433, 9007199254740992,
                 9007199254740993, 9007199254740995, 1152921573326323711, 1152921573326323712, 1152921573326323713,
                 2**63 - 1, 2**63, 2**63 + 1, 2**64 - 1, 2**64, 2**64 + 1, 10**30, -1, -16777217, -16777219,
                 -9007199254740993, -(2**63), -(2**63) - 1, -(10**30)]


def json_rows():
    """src/json.cyr's helpers (M1 part 3): serde_json's text of every float the writers take (9k+ at each precision),
    the readers' value for each 1.x text of those floats, for texts on and beside every kind of binary32 midpoint,
    integers, the range edges and malformed numbers; Strings both ways; u32, u64 and bool both ways. Class A."""
    m = g.Module("json")
    rng = Rng(0x6A736F6E)  # "json"
    s32, r32 = json_floats32(rng)
    s64, r64 = json_floats64(rng)
    for b in s32 + r32:
        m.row("json::f32::to_json", "A", [g_bits(b)], [g.s(rs.json_float(from_bits32(b), 32))])
    for b in s64 + r64:
        m.row("json::f64::to_json", "A", [f_bits(b)], [g.s(rs.json_float(from_bits(b), 64))])

    def read_row(width, doc, extra=None):
        v = json_read_float(doc, width)
        tok = g.err("Deserialize") if v is None else (g.g(v) if width == 32 else g.f(v))
        m.row(f"json::f{width}::from_json", "A", [g.sb(doc)], [tok], extra)

    texts32 = []
    for b in s32 + r32[:1500]:
        x = from_bits32(b)
        if x == x and not math.isinf(x):
            texts32 += json_layouts(x, 32)
    for t in texts32:
        read_row(32, t.encode())
    for mid in f32_midpoints(rng):
        for t in f32_midpoint_texts(mid):
            read_row(32, t.encode(), "a binary32 midpoint's text")
            read_row(32, ("-" + t).encode(), "a binary32 midpoint's text")
    texts64 = []
    for b in s64[::3] + r64[:1000]:
        x = from_bits(b)
        if x == x and not math.isinf(x):
            texts64 += json_layouts(x, 64)
    for t in texts64:
        read_row(64, t.encode())
    for doc in JSON_MALFORMED + JSON_RANGE + [str(n).encode() for n in JSON_INTEGERS]:
        read_row(32, doc)
        read_row(64, doc)

    for doc in JSON_MALFORMED + JSON_RANGE + [str(n).encode() for n in JSON_INTEGERS] + [b" 7 ", b"1.0", b"1e2"]:
        for width, name in ((32, "u32"), (64, "u64")):
            v = json_read_uint(doc, width)
            tok = g.err("Deserialize") if v is None else g.i(v - (1 << 64) if v >= 1 << 63 else v)
            m.row(f"json::{name}::from_json", "A", [g.sb(doc)], [tok])
    for n in [0, 1, 7, 4294967295, 4294967296, 2**53 + 1, 2**63 - 1, 2**63, 2**64 - 1]:
        word = n - (1 << 64) if n >= 1 << 63 else n
        m.row("json::u64::to_json", "A", [g.i(word)], [g.s(str(n))])
    for b in (0, 1):
        m.row("json::bool::to_json", "A", [g.i(b)], [g.s("true" if b else "false")])
    for doc in [b"true", b"false", b" true ", b"\nfalse\t", b"True", b"1", b"0", b"null", b"\"true\"", b"tru",
                b"truex", b"[true]"]:
        v = json_read_bool(doc)
        m.row("json::bool::from_json", "A", [g.sb(doc)], [g.err("Deserialize") if v is None else g.i(v)])

    raws = [b"", b"a", b"negative hunger", b'say "hi"', b"back\\slash", b"/", b"\x7f", "café é \U0001f600".encode(),
            "  ".encode(), b"tab\there\nnewline\r\x0c\x08"] + [bytes([c]) for c in range(0, 32)]
    raws += [ch.encode() for ch in TEXT_CHARS] + LOSSY
    for raw in raws:
        m.row("json::String::to_json", "A", [g.sb(raw)], [g.s(json_str(rs.from_utf8_lossy(raw)))])
    docs = [json_str(rs.from_utf8_lossy(raw)).encode() for raw in raws]
    docs += [b'"\\u0041\\u00e9\\u4e2d\\ud83d\\ude00"', b'"\\/\\b\\f\\n\\r\\t\\"\\\\"', b'"\\u0000"', b' "x" ',
             b'"\\ud83d"', b'"\\ude00"', b'"\\ud83dx"', b'"\\x"', b'"\\u12"', b'"a\x01b"', b'"a\x7fb"', b'"\xff"',
             b'"\xc0\xaf"', b'"\xed\xa0\x80"', b'"\xf4\x90\x80\x80"', b'"abc', b'abc"', b"'abc'", b'"a" "b"', b"1",
             b"null", b'["a"]', b'{"a":"b"}', b"", b'\xef\xbb\xbf"a"', b'"' + b"x" * 300 + b'"']
    for doc in docs:
        v = json_read_string(doc)
        m.row("json::String::from_json", "A", [g.sb(doc)], [g.err("Deserialize") if v is None else g.sb(v)])
    return m


def error_json_rows(m):
    """JantuError's codec (error.rs's serde derives, M1 part 3): serde_json's externally tagged text of each variant
    over the text rows' payloads, and what serde reads back from those documents and from refused shapes. Class A."""
    texts = [b"unknown instinct", b"negative hunger", b"a", b"b", b"c", b"d", b"", b'say "hi"', b"back\\slash",
             b"tab\there\nnewline", "café é \U0001f600".encode(), b"\x00\x01\x1f\x7f"]
    texts += [ch.encode() for ch in TEXT_CHARS] + LOSSY
    docs = []
    for name in ERROR_VARIANTS:
        for raw in texts:
            doc = json_error_write(name, raw)
            m.row("error::JantuError::to_json", "A", [g.s(name), g.sb(raw)], [g.s(doc)])
            docs.append(doc.encode())
    docs += [b' { "InvalidDrive" : "x" } ', b'{"InvalidDrive":"x"}\n', b'{"Invalid\\u0044rive":"x"}', b'"InvalidDrive"',
             b'{"InvalidDrive":null}', b'{"InvalidDrive":1}', b'{"InvalidDrive":["x"]}', b'{"InvalidDrive":"a","x":1}',
             b'{"InvalidDrive":"a","InvalidDrive":"b"}', b"{}", b"[]", b'["InvalidDrive","a"]', b'{"OutOfMemory":"x"}',
             b'{"Deserialize":"x"}', b'{"invalidDrive":"x"}', b'{"InvalidDrive ":"x"}', b'{"InvalidDrive":"\\ud800"}',
             b'{"InvalidDrive":"a\x01b"}', b'{"InvalidDrive":"a\\u0001b"}', b'{"InvalidDrive":"\xff"}',
             b'{"InvalidDrive":"x"} x', b'{"InvalidDrive":"x"', b"", b'\xef\xbb\xbf{"InvalidDrive":"x"}',
             b'{"InvalidDrive":' + b"[" * 200 + b"]" * 200 + b"}", b'{"ComputationError":"' + b"z" * 1000 + b'"}',
             b'{"InvalidBehavior":"\\u0000"}', b'{"InvalidSocialState":"\\ud83d\\ude00 \xe4\xb8\xad"}', b"null",
             b'{"InvalidDrive":"x","y":{"a":1,"a":2}}']
    for doc in docs:
        r = json_error_read(doc)
        outs = [g.err("Deserialize")] if r is None else [g.e("JantuError", r[0]), g.sb(r[1])]
        m.row("error::JantuError::from_json", "A", [g.sb(doc)], outs)


# ── Debug (M1 part 4, D13, ADR 004 point 5): Rust's `{:?}` of a float and the derived layout ──

def enum_variants(module, name):
    """A unit enum's variant names, in declaration order, read from the spec's text."""
    body = rs.block(rs.module_src(module), rf"pub enum {name}\b[^{{]*\{{")
    return re.findall(r"^\s*(\w+)\s*(?:=\s*\d+\s*)?,", body, re.M)


def instinct_value(kind, d, p, width=32):
    """Instinct's Debug value (instinct.rs: `instinct_type: InstinctType, drive: DriveLevel, priority: f32`)."""
    fk = f"f{width}"
    return ("struct", "Instinct", [("instinct_type", ("unit", kind)), ("drive", ("tuple", "DriveLevel", [(fk, d)])),
                                   ("priority", (fk, p))])


def debug_rows():
    """Rust's `{:?}` of every float the JSON rows write, at each precision, and the derived layout of the shapes
    jantu's types are made of, each row giving `{:?}` then `{:#?}`: Instinct (a unit variant, the DriveLevel newtype, an
    f32), the newtype alone, `[f32; 3]`, `Vec<f32>`, `Vec<[f32; 3]>` and `Vec<Instinct>` (lists nested two deep), a
    struct of an integer, a u64, a bool and a String (soorat's fields), and the f64 tier's float composites. Class A."""
    m = g.Module("debug")
    rng = Rng(0x64656267)  # "debg"
    s32, r32 = json_floats32(rng)
    s64, r64 = json_floats64(rng)
    for b in s32 + r32:
        m.row("f32::debug", "A", [g_bits(b)], [g.s(rs.debug_float(from_bits32(b), 32))])
    for b in s64 + r64:
        m.row("f64::debug", "A", [f_bits(b)], [g.s(rs.debug_float(from_bits(b), 64))])

    def both(fn, ins, v):
        m.row(fn, "A", ins, [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])

    pool32 = s32 + r32
    pool64 = s64 + r64

    def pick32():
        return pool32[rng.int(0, len(pool32) - 1)]

    def pick64():
        return pool64[rng.int(0, len(pool64) - 1)]

    kinds = enum_variants("instinct", "InstinctType")
    if kinds[:3] != ["Hunger", "Thirst", "Fear"] or len(kinds) != 9:
        raise SystemExit(f"gen: InstinctType's variants changed: {kinds}")
    fixed = [(0x3F000000, 0x3F400000), (0x80000000, 0x00000000), (0x7FC00000, 0x7F800000), (0x33D6BF95, 0x5A0E1BCA),
             (0x38D1B717, 0x38D1B716), (0x00000001, 0xFF7FFFFF)]
    for i, (db, pb) in enumerate(fixed + [(pick32(), pick32()) for _ in range(18)]):
        kind = kinds[i % len(kinds)]
        both("Debug<Instinct>", [g.s(kind), g_bits(db), g_bits(pb)],
             instinct_value(kind, from_bits32(db), from_bits32(pb)))
    for b in [0x3F000000, 0x00000000, 0x80000000, 0x3F800000, 0x7F800000, 0xFFC00000] + [pick32() for _ in range(6)]:
        both("Debug<DriveLevel>", [g_bits(b)], ("tuple", "DriveLevel", [("f32", from_bits32(b))]))
    for _ in range(8):
        bs = [pick32() for _ in range(3)]
        both("Debug<[f32; 3]>", [g_bits(b) for b in bs], ("list", [("f32", from_bits32(b)) for b in bs]))
    for n in (0, 1, 2, 5, 12):
        bs = [pick32() for _ in range(n)]
        both("Debug<Vec<f32>>", [g_bits(b) for b in bs], ("list", [("f32", from_bits32(b)) for b in bs]))
    for k in (0, 1, 2, 3):
        groups = [[pick32() for _ in range(3)] for _ in range(k)]
        both("Debug<Vec<[f32; 3]>>", [g_bits(b) for grp in groups for b in grp],
             ("list", [("list", [("f32", from_bits32(b)) for b in grp]) for grp in groups]))
    for k in (0, 1, 2, 3):
        items = [(kinds[rng.int(0, len(kinds) - 1)], pick32(), pick32()) for _ in range(k)]
        ins = [tok for kind, db, pb in items for tok in (g.s(kind), g_bits(db), g_bits(pb))]
        both("Debug<Vec<Instinct>>", ins,
             ("list", [instinct_value(kind, from_bits32(db), from_bits32(pb)) for kind, db, pb in items]))
    labels = [b"", b"Foraging", b'say "hi"', b"tab\there\nnewline", "café é \U0001f600".encode(), b"\x00\x01\x7f",
              b"a\x80b"] + [ch.encode() for ch in TEXT_CHARS[:8]]
    counts = [(0, 0), (1, 1), (4294967295, 2**63 - 1), (7, 2**63), (12, 2**64 - 1)]
    for i, raw in enumerate(labels):
        c, owner = counts[i % len(counts)]
        alive = i % 2
        word = owner - (1 << 64) if owner >= 1 << 63 else owner
        both("Debug<Scalars>", [g.i(c), g.i(word), g.i(alive), g.sb(raw)],
             ("struct", "Scalars", [("count", ("int", c)), ("owner_id", ("int", owner)), ("alive", ("bool", alive)),
                                    ("label", ("str", rs.from_utf8_lossy(raw)))]))
    for i, (db, pb) in enumerate([(0x3FE0000000000000, 0x3FE8000000000000), (0x8000000000000000, 0x7FF8000000000000)]
                                 + [(pick64(), pick64()) for _ in range(6)]):
        kind = kinds[i % len(kinds)]
        both("Debug<Instinct (f64)>", [g.s(kind), f_bits(db), f_bits(pb)],
             instinct_value(kind, from_bits(db), from_bits(pb), 64))
    for n in (0, 1, 3, 7):
        bs = [pick64() for _ in range(n)]
        both("Debug<Vec<f64>>", [f_bits(b) for b in bs], ("list", [("f64", from_bits(b)) for b in bs]))
    return m


# ── stress (M2 part 1) ──
#
# stress.rs read as text and transcribed in its operation order, at a tier's precision: every operation rounded (R),
# every literal the tier's nearest value of its text (L), exp correctly rounded (MPFR), Rust's clamp passing NaN
# through. Probe P11's model (scripts/probes/p11_stress.py), now the module's.

STRESS_FIELDS = ["acute", "chronic", "resilience"]


class StressModel:
    """stress.rs at one precision tier."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def new(self):
        return (0.0, 0.0, 1.0)

    def apply(self, st, i_in):
        R, L = self.R, self.L
        a, c, r = st
        i = rclamp(i_in, 0.0, 1.0)
        a = rclamp(R(a + R(i * L("0.5"))), 0.0, 1.0)
        gain = R(R(i * L("0.05")) * R(L("2.0") - r))
        c = rclamp(R(c + gain), 0.0, 1.0)
        r = rclamp(R(r - R(i * L("0.02"))), 0.0, 1.0)
        return (a, c, r)

    def recover(self, st, dt, s_in):
        R, L = self.R, self.L
        a, c, r = st
        s = rclamp(s_in, 0.0, 1.0)
        acute_rate = R(L("0.1") * R(L("0.5") + R(s * L("0.5"))))
        a = R(a * self.t.exp(R(-acute_rate * dt)))
        if a < L("0.000001"):
            a = 0.0
        chronic_rate = R(R(L("0.005") * s) * r)
        c = R(c * self.t.exp(R(-chronic_rate * dt)))
        if c < L("0.000001"):
            c = 0.0
        gain = R(R(R(L("0.01") * dt) * s) * R(L("1.0") - a))
        r = rclamp(R(r + gain), 0.0, 1.0)
        return (a, c, r)

    def distressed(self, st):
        return 1 if st[0] > self.L("0.7") else 0

    def chronically(self, st):
        return 1 if st[1] > self.L("0.6") else 0

    def impact(self, st):
        R, L = self.R, self.L
        return rclamp(R(R(st[0] * L("0.6")) + R(st[1] * L("0.4"))), 0.0, 1.0)

    def drive_modifier(self, c_in, anxiety):
        R, L = self.R, self.L
        c = rclamp(c_in, 0.0, 1.0)
        return R(L("1.0") + R(c * L("0.5"))) if anxiety else R(L("1.0") - R(c * L("0.6")))

    def immune(self, c_in, r_in):
        R, L = self.R, self.L
        c = rclamp(c_in, 0.0, 1.0)
        r = rclamp(r_in, 0.0, 1.0)
        return R(R(L("1.0") - R(c * L("0.5"))) * R(L("0.5") + R(r * L("0.5"))))


def stress_sessions(rng):
    """[(ops)] of class T: op (0, intensity, 0) is apply_stressor, (1, dt, safety) is recover. 60 seeded sessions of 200
    steps, a quarter of them stressors, at dt from 1/60 to 600, with NaN, ±inf, negative and tiny inputs among them;
    then four short sessions through non-finite and negative inputs."""
    dts = [1.0 / 60.0, 1.0 / 30.0, 0.1, 1.0, 10.0, 100.0, 600.0]
    picks_i = [None, 1.0, 0.0, 0.7, 1e-7, 2.0, -0.5]
    picks_s = [None, 1.0, 0.0, 0.001, 0.0002]
    out = []
    for k in range(60):
        dt = dts[k % len(dts)]
        ops = []
        for _ in range(200):
            if rng.unit() < 0.25:
                x = picks_i[rng.int(0, len(picks_i) - 1)]
                ops.append((0, rng.unit() if x is None else x, 0.0))
            else:
                s = picks_s[rng.int(0, len(picks_s) - 1)]
                ops.append((1, dt, rng.unit() if s is None else s))
        out.append(ops)
    out.append([(0, NAN, 0.0), (1, 1.0, 0.5)])
    out.append([(0, 0.5, 0.0), (1, INF, 0.5), (1, 1.0, 0.5)])
    out.append([(0, 0.9, 0.0), (1, -1.0, 0.5), (1, 1.0, NAN), (1, 1.0, -INF)])
    out.append([(0, INF, 0.0), (0, -INF, 0.0), (1, NAN, 1.0)])
    return out


def allostatic_load_script():
    """McEwen & Stellar's allostatic load (1993; McEwen 1998) as one stress.rs session, a step an hour, ops as
    stress_sessions': (A) one acute stressor of 0.8, then two safe days (safety 0.9), the response that shuts off;
    (B) 'repeated hits', fourteen days of four stressors of 0.7 a day with six unsafe hours (safety 0.1) after each,
    the load that builds as resilience erodes; (C) thirty safe days (safety 1), the load that outlasts its cause."""
    ops = [(0, 0.8, 0.0)] + [(1, 1.0, 0.9)] * 48
    for _ in range(14):
        for _ in range(4):
            ops += [(0, 0.7, 0.0)] + [(1, 1.0, 0.1)] * 6
    ops += [(1, 1.0, 1.0)] * (24 * 30)
    return ops


def stress_rows(T=T32):
    """stress.rs (M2 part 1), the f32 tier (the f64 tier's rows come at M8): StressState::new and default (A);
    apply_stressor (B) and recover (C, exp) one step at a time over the state's and inputs' edges (NaN, ±inf, ±0, the
    1e-6 floors, the 0.7 and 0.6 thresholds) and seeded draws; the predicates (A), behavioral_impact,
    stress_drive_modifier and immune_function (B); 64 sessions (T) in frames of 20 steps, each frame from the state the
    last one reached; StressState's and StressorType's serde codecs and Debug (A)."""
    m = g.Module(T.dir + "stress")
    rng = Rng(0x73747273)  # "strs"
    sm = StressModel(T)
    tok = T.tok
    R, L = sm.R, sm.L

    def st_toks(st):
        return [tok(x) for x in st]

    m.row("stress::StressState::new", "A", [], st_toks(sm.new()))
    m.row("stress::StressState::default", "A", [], st_toks(sm.new()))
    edges = [NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-7, 0.000001, 0.5, 0.6, 0.7, 1.0, 2.0, INF]
    edges32 = [R(x) for x in edges]
    states = [(R(a), R(c), R(r)) for a, c, r in [
        (0.7, 0.6, 1.0), (0.0, 0.0, 1.0), (1.0, 1.0, 0.0), (0.5, 0.5, 0.5), (NAN, 0.5, 0.5), (0.5, NAN, 0.5),
        (0.5, 0.5, NAN), (INF, 0.0, 1.0), (-0.0, -0.0, 0.0), (-0.5, 1.5, 2.0)]]
    one_up = T.from_bits(T.bits(L("0.7")) + 1)
    states += [(L("0.7"), L("0.6"), 1.0), (one_up, T.from_bits(T.bits(L("0.6")) + 1), 0.5)]
    floor = L("0.000001")
    states += [(floor, floor, 1.0), (T.from_bits(T.bits(floor) - 1), T.from_bits(T.bits(floor) - 1), 1.0),
               (T.from_bits(T.bits(floor) + 1), floor, 0.25)]
    states += [(R(rng.uniform(-0.5, 1.5)), R(rng.uniform(-0.5, 1.5)), R(rng.unit())) for _ in range(120)]
    intensities = edges32 + [R(rng.unit()) for _ in range(20)]
    for st in states[:40]:
        for x in intensities:
            m.row("stress::StressState::apply_stressor", "B", st_toks(st) + [tok(x)], st_toks(sm.apply(st, x)))
    for st in states[40:]:
        x = intensities[rng.int(0, len(intensities) - 1)]
        m.row("stress::StressState::apply_stressor", "B", st_toks(st) + [tok(x)], st_toks(sm.apply(st, x)))
    dts = [R(x) for x in (0.0, -0.0, 1.0 / 60.0, 1.0 / 30.0, 0.1, 1.0, 10.0, 100.0, 600.0, -1.0, 1e30, INF, NAN)]
    safeties = edges32 + [R(rng.unit()) for _ in range(6)]
    for st in states[:30]:
        for dt in dts:
            for s in safeties[::3]:
                m.row("stress::StressState::recover", "C", st_toks(st) + [tok(dt), tok(s)],
                      st_toks(sm.recover(st, dt, s)))
    for st in states[30:]:
        dt = dts[rng.int(0, len(dts) - 1)]
        s = safeties[rng.int(0, len(safeties) - 1)]
        m.row("stress::StressState::recover", "C", st_toks(st) + [tok(dt), tok(s)], st_toks(sm.recover(st, dt, s)))
    for st in states:
        m.row("stress::StressState::is_distressed", "A", st_toks(st), [g.i(sm.distressed(st))])
        m.row("stress::StressState::is_chronically_stressed", "A", st_toks(st), [g.i(sm.chronically(st))])
        m.row("stress::StressState::behavioral_impact", "B", st_toks(st), [tok(sm.impact(st))])
    for c in edges32 + [R(rng.uniform(-0.5, 1.5)) for _ in range(60)]:
        for anx in (1, 0):
            m.row("stress::stress_drive_modifier", "B", [tok(c), g.i(anx)], [tok(sm.drive_modifier(c, anx))])
    pairs = [(c, r) for c in edges32 for r in edges32[::2]]
    pairs += [(R(rng.uniform(-0.5, 1.5)), R(rng.uniform(-0.5, 1.5))) for _ in range(60)]
    for c, r in pairs:
        m.row("stress::immune_function", "B", [tok(c), tok(r)], [tok(sm.immune(c, r))])
    for ops in stress_sessions(rng):
        st = sm.new()
        for at in range(0, len(ops), 20):
            frame = ops[at:at + 20]
            ins = st_toks(st)
            for kind, a, b in frame:
                a32, b32 = R(a), R(b)
                ins += [g.i(kind), tok(a32), tok(b32)]
                st = sm.apply(st, a32) if kind == 0 else sm.recover(st, a32, b32)
            m.row("stress::StressState::session", "T", ins, st_toks(st))

    # serde and Debug.
    variants = enum_variants("stress", "StressorType")
    if variants != ["Predation", "ResourceScarcity", "SocialConflict", "Environmental", "Crowding", "Isolation"]:
        raise SystemExit(f"gen: StressorType's variants changed: {variants}")
    if rs.struct_names(rs.module_src("stress"), "StressState") != STRESS_FIELDS:
        raise SystemExit("gen: StressState's fields changed")
    shown = states[:24] + [sm.apply(sm.new(), L("0.5")), sm.recover(sm.apply(sm.new(), L("0.8")), L("10.0"), L("0.9"))]
    docs = []
    for st in shown:
        doc = "{" + ",".join(f'"{k}":{rs.json_float(x, T.width)}' for k, x in zip(STRESS_FIELDS, st)) + "}"
        m.row("stress::StressState::to_json", "A", st_toks(st), [g.s(doc)])
        v = ("struct", "StressState", [(k, (T.ty, x)) for k, x in zip(STRESS_FIELDS, st)])
        m.row("stress::StressState::debug", "A", st_toks(st), [g.s(rs.debug_render(v, False)),
                                                                 g.s(rs.debug_render(v, True))])
        if all(x == x and not math.isinf(x) for x in st):
            docs.append(doc.encode())
    docs += [b'{"resilience":1.0,"acute":0.25,"chronic":0.5}', b'[0.25,0.5,1.0]', b'[0.25,0.5]',
             b'{"acute":0.25,"chronic":0.5}', b'{"acute":0.25,"chronic":0.5,"resilience":1,"mood":"calm"}',
             b'{"acute":"0.25","chronic":0.5,"resilience":1.0}', b'{"acute":null,"chronic":0.5,"resilience":1.0}',
             b'{"acute":1e39,"chronic":-1e-46,"resilience":1.0000000596046448}',
             b'{"acute":1e400,"chronic":0.5,"resilience":1.0}', b'{"acute":0.25,"acute":0.5,"chronic":0,"resilience":1}',
             b'{"acute":-0,"chronic":2,"resilience":-0.5}', b"{}", b"null", b'"StressState"', b"",
             b' { "acute" : 0.1 , "chronic" : 0.2 , "resilience" : 0.3 } ']
    for doc in docs:
        try:
            nodes = serde_struct(json_value(doc), STRESS_FIELDS)
        except JsonRefused:
            nodes = None
        vals = None if nodes is None else [json_node_float(n, T.width) for n in nodes]
        outs = [g.err("Deserialize")] if vals is None or None in vals else [tok(x) for x in vals]
        m.row("stress::StressState::from_json", "A", [g.sb(doc)], outs)
    for name in variants:
        m.row("stress::StressorType::to_json", "A", [g.e("StressorType", name)], [g.s(f'"{name}"')])
        m.row("stress::StressorType::debug", "A", [g.e("StressorType", name)], [g.s(name)])
    vdocs = [f'"{n}"'.encode() for n in variants] + [f'{{"{n}":null}}'.encode() for n in variants]
    vdocs += [b'"predation"', b'"Predation "', b"0", b'{"Predation":1}', b'{"Predation":null,"Crowding":null}',
              b'"Fear"', b"null", b'["Predation"]', b' "Isolation" ', b'"Resource\\u0053carcity"', b'""']
    for doc in vdocs:
        try:
            k = serde_unit(json_value(doc), variants)
        except JsonRefused:
            k = None
        outs = [g.err("Deserialize")] if k is None else [g.e("StressorType", variants[k])]
        m.row("stress::StressorType::from_json", "A", [g.sb(doc)], outs)

    # The reference scenario (port plan §6.2): allostatic load, frame by frame.
    ops = allostatic_load_script()
    st = sm.new()
    for at in range(0, len(ops), 20):
        ins = st_toks(st)
        for kind, a, b in ops[at:at + 20]:
            a32, b32 = R(a), R(b)
            ins += [g.i(kind), tok(a32), tok(b32)]
            st = sm.apply(st, a32) if kind == 0 else sm.recover(st, a32, b32)
        m.row("stress::scenario::allostatic_load", "T", ins, st_toks(st))
    return m


# ── instinct (M2 part 2) ──
#
# instinct.rs read as text: DriveLevel clamps through 1.2.0's `math::clamp01` (NaN to 0, −0 to +0); a priority is the
# drive times its type's weight (the type → field map read from `for_type`'s match), clamped by Rust's clamp. One
# change (ADR 002 row 10): dominant_instinct ranks a NaN priority below every number.


def instinct_spec():
    """(InstinctType's variants, PriorityWeights' fields, {variant: field} from `for_type`'s match), from the spec."""
    src = rs.module_src("instinct")
    kinds = enum_variants("instinct", "InstinctType")
    fields = rs.struct_names(src, "PriorityWeights")
    body = rs.fn_body(rs.block(src, r"impl PriorityWeights \{"), "for_type")
    match = dict(re.findall(r"InstinctType::(\w+)\s*=>\s*self\.(\w+)", body))
    if sorted(match) != sorted(kinds) or sorted(match.values()) != sorted(fields):
        raise SystemExit(f"gen: PriorityWeights::for_type's match changed: {match}")
    if rs.struct_names(src, "Instinct") != ["instinct_type", "drive", "priority"]:
        raise SystemExit("gen: Instinct's fields changed")
    return kinds, fields, match


class InstinctModel:
    """instinct.rs at one precision tier."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width
        self.kinds, self.fields, self.match = instinct_spec()

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def drive_new(self, v):
        return clamp01(v)

    def critical(self, v):
        return 1 if v > self.L("0.8") else 0

    def sated(self, v):
        return 1 if v < self.L("0.2") else 0

    def increase(self, v, a):
        return clamp01(self.R(v + a))

    def decrease(self, v, a):
        return clamp01(self.R(v - a))

    def weights_default(self):
        lits = dict(ctor_literals("instinct", "PriorityWeights", "default"))
        return [self.L(lits[f]) for f in self.fields]

    def for_type(self, w, k):
        if not 0 <= k < len(self.kinds):
            return NAN
        return w[self.fields.index(self.match[self.kinds[k]])]

    def new(self, k):
        lits = dict(ctor_literals("instinct", "Instinct", "new"))
        return (k, clamp01(self.L(lits["drive"])), self.L(lits["priority"]))

    def update_with(self, inst, w):
        k, d, _ = inst
        return (k, d, rclamp(self.R(d * self.for_type(w, k)), 0.0, 1.0))

    def update(self, inst):
        return self.update_with(inst, self.weights_default())


def dominant(prios):
    """dominant_instinct's index (ADR 002 rows 5 and 10): `max_by`'s fold, keeping the earlier only when it compares
    greater, under an order where a NaN is below every number and equal to another NaN; -1 when empty."""
    if not prios:
        return -1
    best = 0
    for i in range(1, len(prios)):
        b, e = prios[best], prios[i]
        if b == b and (e != e or b > e):
            continue
        best = i
    return best


def partial_cmp(a, b):
    if a < b:
        return -1
    if a > b:
        return 1
    if a == b:
        return 0
    return 2


def instinct_rows(T=T32):
    """instinct.rs (M2 part 2), the f32 tier: DriveLevel's constructor, predicates, updates and comparisons over NaN,
    ±inf, ±0 and the 0.2, 0.8 and [0, 1] edges; PriorityWeights' default and for_type; Instinct's new and its two
    priority updates (B); dominant_instinct over ties, ±0, infinities and a NaN at every position (A); the serde codecs
    and Debug of DriveLevel, InstinctType, PriorityWeights and Instinct, the readers clamping a drive (A)."""
    m = g.Module(T.dir + "instinct")
    rng = Rng(0x696E7374)  # "inst"
    im = InstinctModel(T)
    tok, R, L = T.tok, im.R, im.L
    kinds, fields = im.kinds, im.fields

    def ek(k):
        return g.e("InstinctType", kinds[k])

    def up(x):
        return T.from_bits(T.bits(x) + 1) if x > 0 else T.from_bits(T.bits(x) - 1)

    vals = [NAN, T.from_bits(0xFFC00001), -INF, -1.0, -0.5, -0.0, 0.0, F32_SUB, 1e-7, L("0.2"), up(L("0.2")),
            T.from_bits(T.bits(L("0.2")) - 1), 0.5, L("0.8"), up(L("0.8")), T.from_bits(T.bits(L("0.8")) - 1), 1.0,
            up(1.0), 1.5, 2.0, INF]
    vals = [R(x) for x in vals] + [R(rng.uniform(-0.5, 1.5)) for _ in range(30)]
    for v in vals:
        m.row("instinct::DriveLevel::new", "A", [tok(v)], [tok(im.drive_new(v))])
        m.row("instinct::DriveLevel::is_critical", "A", [tok(v)], [g.i(im.critical(v))])
        m.row("instinct::DriveLevel::is_sated", "A", [tok(v)], [g.i(im.sated(v))])
    clamped = sorted({T.bits(im.drive_new(v)) for v in vals})
    amounts = [R(x) for x in (NAN, -INF, -1.0, -0.3, -0.0, 0.0, 1e-7, 0.1, 0.3, 0.5, 1.0, 2.0, INF)]
    for b in clamped[::2]:
        v = T.from_bits(b)
        for a in amounts:
            m.row("instinct::DriveLevel::increase", "B", [tok(v), tok(a)], [tok(im.increase(v, a))])
            m.row("instinct::DriveLevel::decrease", "B", [tok(v), tok(a)], [tok(im.decrease(v, a))])
    for a in vals[:21]:
        for b in vals[:21:3]:
            m.row("instinct::DriveLevel::eq", "A", [tok(a), tok(b)], [g.i(1 if a == b else 0)])
            m.row("instinct::DriveLevel::cmp", "A", [tok(a), tok(b)], [g.i(partial_cmp(a, b))])
    wd = im.weights_default()
    m.row("instinct::PriorityWeights::default", "A", [], [tok(x) for x in wd])
    weight_sets = [wd, [R(rng.uniform(0.0, 3.0)) for _ in fields], [R(x) for x in
                   (NAN, -1.0, 0.0, -0.0, INF, 1e-7, 3.0, 0.5, 1.0)]]
    for w in weight_sets:
        for k in range(len(kinds)):
            m.row("instinct::PriorityWeights::for_type", "A", [tok(x) for x in w] + [ek(k)], [tok(im.for_type(w, k))])
    for k in range(len(kinds)):
        ki, d, p = im.new(k)
        m.row("instinct::Instinct::new", "A", [ek(k)], [ek(ki), tok(d), tok(p)])
    drives = sorted({T.bits(im.drive_new(v)) for v in vals})
    for k in range(len(kinds)):
        for b in drives[::3]:
            inst = (k, T.from_bits(b), R(rng.unit()))
            k2, d2, p2 = im.update(inst)
            m.row("instinct::Instinct::update_priority", "B", [ek(k), tok(inst[1]), tok(inst[2])], [ek(k2), tok(d2),
                                                                                                    tok(p2)])
            for w in weight_sets[1:]:
                k3, d3, p3 = im.update_with(inst, w)
                m.row("instinct::Instinct::update_priority_with", "B", [ek(k), tok(inst[1]), tok(inst[2])]
                      + [tok(x) for x in w], [ek(k3), tok(d3), tok(p3)])
    lists = [[], [0.5], [0.8, 0.3], [0.3, 0.8], [0.5, 0.5], [0.5, 0.5, 0.5], [-0.0, 0.0], [0.0, -0.0], [INF, 1.0],
             [1.0, INF, INF], [-INF, -1.0]]
    base = [0.1, 0.7, 0.4, 0.7, 0.2]
    for at in range(len(base) + 1):
        lists.append(base[:at] + [NAN] + base[at:])
    lists += [[NAN], [NAN, NAN], [NAN, NAN, NAN], [NAN, 0.0], [0.0, NAN], [NAN, -INF, NAN]]
    for n in (2, 3, 9, 16):
        lists.append([R(rng.unit()) for _ in range(n)])
        lists.append([R(float(rng.int(0, 3)) / 4.0) for _ in range(n)])
    for ps in lists:
        ps = [R(x) for x in ps]
        m.row("instinct::dominant_instinct", "A", [tok(x) for x in ps], [g.i(dominant(ps))])

    # serde and Debug.
    for v in clamped:
        x = T.from_bits(v)
        m.row("instinct::DriveLevel::to_json", "A", [tok(x)], [g.s(rs.json_float(x, T.width))])
        dv = ("tuple", "DriveLevel", [(T.ty, x)])
        m.row("instinct::DriveLevel::debug", "A", [tok(x)], [g.s(rs.debug_render(dv, False)),
                                                             g.s(rs.debug_render(dv, True))])
    ddocs = [b"0.75", b"5.0", b"-3.5", b"1", b"0", b"-0", b"-0.0", b"1e39", b"-1e39", b"1e400", b"0.20000000298023224",
             b" 0.5 ", b"[0.5]", b'"0.5"', b"null", b"", b'{"DriveLevel":0.5}', b"0.80000001"]
    for doc in ddocs:
        x = json_read_float(doc, T.width)
        m.row("instinct::DriveLevel::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if x is None else tok(clamp01(x))])
    for k in range(len(kinds)):
        m.row("instinct::InstinctType::to_json", "A", [ek(k)], [g.s(f'"{kinds[k]}"')])
        m.row("instinct::InstinctType::debug", "A", [ek(k)], [g.s(kinds[k])])
    tdocs = [f'"{n}"'.encode() for n in kinds] + [f'{{"{n}":null}}'.encode() for n in kinds]
    tdocs += [b'"fear"', b"2", b'{"Fear":0}', b'"Sleep"', b'["Fear"]', b"null"]
    for doc in tdocs:
        try:
            k = serde_unit(json_value(doc), kinds)
        except JsonRefused:
            k = None
        m.row("instinct::InstinctType::from_json", "A", [g.sb(doc)], [g.err("Deserialize") if k is None else ek(k)])

    def pw_doc(w):
        return "{" + ",".join(f'"{f}":{rs.json_float(x, T.width)}' for f, x in zip(fields, w)) + "}"

    for w in weight_sets + [[R(rng.uniform(0.0, 3.0)) for _ in fields] for _ in range(4)]:
        m.row("instinct::PriorityWeights::to_json", "A", [tok(x) for x in w], [g.s(pw_doc(w))])
        v = ("struct", "PriorityWeights", [(f, (T.ty, x)) for f, x in zip(fields, w)])
        m.row("instinct::PriorityWeights::debug", "A", [tok(x) for x in w], [g.s(rs.debug_render(v, False)),
                                                                            g.s(rs.debug_render(v, True))])
    pdocs = [pw_doc(weight_sets[0]).encode(), pw_doc(weight_sets[1]).encode(),
             b'{"fear":3.0,"hunger":1.5,"thirst":1.8,"aggression":0.7,"reproduction":0.8,"nurturing":1.0,'
             b'"curiosity":0.1,"social":1.0,"rest":1.0}',
             b'{"fear":3.0}', b"[2,1.5,1.8,0.7,0.8,1,0.5,1,1]", b"[2,1.5]", b"{}", b"null",
             b'{"rest":1,"social":1,"curiosity":0.5,"nurturing":1,"reproduction":0.8,"aggression":0.7,"thirst":1.8,'
             b'"hunger":1.5,"fear":-2,"extra":true}']
    for doc in pdocs:
        try:
            nodes = serde_struct(json_value(doc), fields)
        except JsonRefused:
            nodes = None
        xs = None if nodes is None else [json_node_float(n, T.width) for n in nodes]
        m.row("instinct::PriorityWeights::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize")] if xs is None or None in xs else [tok(x) for x in xs])

    def inst_value(k, d, p):
        return ("struct", "Instinct", [("instinct_type", ("unit", kinds[k])),
                                       ("drive", ("tuple", "DriveLevel", [(T.ty, d)])), ("priority", (T.ty, p))])

    insts = [im.new(k) for k in range(len(kinds))]
    insts += [(rng.int(0, len(kinds) - 1), T.from_bits(drives[rng.int(0, len(drives) - 1)]), R(rng.uniform(-0.5, 1.5)))
              for _ in range(12)]
    insts += [(2, 0.0, NAN), (0, 1.0, INF), (8, 0.5, -0.0)]
    for k, d, p in insts:
        ins = [ek(k), tok(d), tok(p)]
        doc = '{"instinct_type":"' + kinds[k] + '","drive":' + rs.json_float(d, T.width) + ',"priority":'             + rs.json_float(p, T.width) + "}"
        m.row("instinct::Instinct::to_json", "A", ins, [g.s(doc)])
        v = inst_value(k, d, p)
        m.row("instinct::Instinct::debug", "A", ins, [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
    idocs = [b'{"instinct_type":"Fear","drive":0.5,"priority":0.75}', b'{"instinct_type":"Fear","drive":9.0,"priority":0.1}',
             b'{"instinct_type":"Hunger","drive":-3,"priority":-0.0}', b'["Thirst",0.25,0.5]',
             b'{"priority":0.2,"drive":0.4,"instinct_type":{"Rest":null},"x":[1]}',
             b'{"instinct_type":"Fear","drive":0.5}', b'{"instinct_type":"fear","drive":0.5,"priority":0.75}',
             b'{"instinct_type":"Fear","drive":null,"priority":0.75}', b'{"instinct_type":"Fear","drive":0.5,"priority":1e39}',
             b'{"instinct_type":"Fear","drive":1e39,"priority":1e400}', b'["Fear",0.5]', b"{}"]
    for doc in idocs:
        try:
            nodes = serde_struct(json_value(doc), ["instinct_type", "drive", "priority"])
        except JsonRefused:
            nodes = None
        out = None
        if nodes is not None:
            k = serde_unit(nodes[0], kinds)
            d = json_node_float(nodes[1], T.width)
            p = json_node_float(nodes[2], T.width)
            if k is not None and d is not None and p is not None:
                out = [ek(k), tok(clamp01(d)), tok(p)]
        m.row("instinct::Instinct::from_json", "A", [g.sb(doc)], out or [g.err("Deserialize")])
    return m


# ── survival (M2 part 3) ──
#
# survival.rs read as text: four scores in its operation order, `(1 − size).max(0)` with Rust's NaN-dropping max, and
# `max_by` with `partial_cmp(…).unwrap_or(Equal)` transcribed exactly (D11 leaves it as it is): the later score wins
# unless the best so far compares greater.


def threat_response(R, L, a, s, rs, sr):
    """select_threat_response's index into [Fight, Flight, Freeze, Fawn], at the tier whose rounding is R."""
    one = L("1.0")
    fight = R(R(R(a * L("0.5")) + R(rs * L("0.3"))) + R(sr * L("0.2")))
    ua = R(one - a)
    flight = R(R(s * L("0.6")) + R(ua * L("0.4")))
    freeze = R(R(R(one - s) * L("0.5")) + R(rmax(R(one - rs), 0.0) * L("0.5")))
    fawn = R(R(R(one - sr) * L("0.6")) + R(ua * L("0.4")))
    scores = [fight, flight, freeze, fawn]
    best = 0
    for i in range(1, 4):
        if scores[best] > scores[i]:
            continue
        best = i
    return best


def survival_rows(T=T32):
    """survival.rs (M2 part 3), the f32 tier: select_threat_response over a grid of quarters (exact ties among the
    scores, which go to the later response), an edge grid (NaN, ±inf, ±0, −1, 2) and seeded draws over the documented
    ranges and past them; SurvivalState's and ThreatResponse's serde codecs and Debug. Class A."""
    m = g.Module(T.dir + "survival")
    rng = Rng(0x73757276)  # "surv"
    tok = T.tok
    R = T.rnd

    def L(text):
        return rs.decimal_to(text, T.width)

    states = enum_variants("survival", "SurvivalState")
    responses = enum_variants("survival", "ThreatResponse")
    if responses != ["Fight", "Flight", "Freeze", "Fawn"] or len(states) != 7:
        raise SystemExit(f"gen: survival's enums changed: {states}, {responses}")

    def row(a, s, rs_, sr):
        k = threat_response(R, L, a, s, rs_, sr)
        m.row("survival::select_threat_response", "A", [tok(a), tok(s), tok(rs_), tok(sr)],
              [g.e("ThreatResponse", responses[k])])

    quarters = [0.0, 0.25, 0.5, 0.75, 1.0]
    for a in quarters:
        for s in quarters:
            for rs_ in quarters + [1.5, 2.0]:
                for sr in quarters:
                    row(a, s, rs_, sr)
    edges = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.3, 1.0, 2.0, INF)]
    for a in edges:
        for s in edges:
            for rs_ in edges:
                for sr in edges[::2]:
                    row(a, s, rs_, sr)
    for _ in range(1500):
        row(R(rng.unit()), R(rng.unit()), R(rng.uniform(0.0, 2.0)), R(rng.unit()))
    for _ in range(300):
        row(R(rng.uniform(-0.5, 1.5)), R(rng.uniform(-0.5, 1.5)), R(rng.uniform(-1.0, 3.0)), R(rng.uniform(-0.5, 1.5)))
    for enum, names in (("SurvivalState", states), ("ThreatResponse", responses)):
        for n in names:
            m.row(f"survival::{enum}::to_json", "A", [g.e(enum, n)], [g.s(f'"{n}"')])
            m.row(f"survival::{enum}::debug", "A", [g.e(enum, n)], [g.s(n)])
        docs = [f'"{n}"'.encode() for n in names] + [f'{{"{n}":null}}'.encode() for n in names]
        docs += [f'"{names[0].lower()}"'.encode(), b"0", b'{"' + names[0].encode() + b'":0}', b'"Thriving "', b"null",
                 b'["' + names[-1].encode() + b'"]', b'"Fear"']
        for doc in docs:
            try:
                k = serde_unit(json_value(doc), names)
            except JsonRefused:
                k = None
            m.row(f"survival::{enum}::from_json", "A", [g.sb(doc)],
                  [g.err("Deserialize") if k is None else g.e(enum, names[k])])
    return m



# ── habituation (M2 part 4) ──
#
# habituation.rs read as text and transcribed in its operation order, at a tier's precision, as stress's model is:
# every operation rounded (R), every literal the tier's nearest value of its text (L), exp correctly rounded (MPFR),
# Rust's clamp passing NaN through. Two port rules: the u32 exposure count is an i64 saturated into u32's range (ADR
# 002 row 7), and `expose`'s clamp by the parameter habituation_max, where Rust panics when the bound is below 0 or
# NaN, runs the clamp's two comparisons without that assertion (ADR 002 row 18). The sensitization ceiling D11 defers
# to 2.3 stays out.

SR_FIELDS = ["habituation", "sensitization", "exposure_count"]
HP_FIELDS = ["habituation_rate", "habituation_max", "habituation_decay", "sensitization_rate", "sensitization_decay"]
U32_MAX = (1 << 32) - 1


def sat_u32(n):
    """A u32 held in an i64 (ADR 002 row 7): a value outside the range saturates into it."""
    return min(max(n, 0), U32_MAX)


class HabituationModel:
    """habituation.rs at one precision tier. A state is (habituation, sensitization, exposure_count), parameters the
    five HabituationParams fields in declaration order."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def new(self):
        lits = dict(ctor_literals("habituation", "StimulusResponse", "new"))
        ints = dict(ctor_ints("habituation", "StimulusResponse", "new"))
        return (self.L(lits["habituation"]), self.L(lits["sensitization"]), int(ints["exposure_count"]))

    def params_default(self):
        lits = dict(ctor_literals("habituation", "HabituationParams", "default"))
        return tuple(self.L(lits[f]) for f in HP_FIELDS)

    def expose(self, st, i_in, p):
        R, L = self.R, self.L
        h, s, n = st
        rate, hmax, _, srate, _ = p
        i = rclamp(i_in, 0.0, 1.0)
        n = min(sat_u32(n) + 1, U32_MAX)
        damp = R(L("1.0") - R(i * L("0.8")))
        room = R(hmax - h)
        h = R(h + R(R(rate * room) * damp))
        h = rclamp(h, 0.0, hmax)  # ADR 002 row 18: Rust asserts 0 <= hmax first
        s = R(s + R(srate * i))
        return (h, s, n)

    def decay(self, st, dt, p):
        R, L = self.R, self.L
        h, s, n = st
        hd, sd = p[2], p[4]
        h = R(h * self.t.exp(R(-hd * dt)))
        s = R(s * self.t.exp(R(-sd * dt)))
        if h < L("1e-6"):
            h = 0.0
        if s < L("1e-6"):
            s = 0.0
        return (h, s, n)

    def multiplier(self, st):
        R, L = self.R, self.L
        return R(R(L("1.0") - st[0]) * R(L("1.0") + st[1]))

    def habituated(self, st):
        return 1 if self.multiplier(st) < self.L("0.2") else 0

    def sensitized(self, st):
        return 1 if self.multiplier(st) > self.L("1.5") else 0

    def boost(self, i_in, p):
        R, L = self.R, self.L
        i = rclamp(i_in, 0.0, 1.0)
        return R(R(p[3] * i) * L("1.5"))

    def generalized(self, src, sim_in):
        R = self.R
        sim = rclamp(sim_in, 0.0, 1.0)
        return R(R(src * sim) * sim)


def json_node_uint(node, bits_):
    """An unsigned integer field's value from a document's node (json_value's), or None: as json_read_uint."""
    if not isinstance(node, JNum):
        return None
    return json_read_uint(node.text.encode(), bits_)


def habituation_sessions(rng, hm):
    """[(params, ops)] of class T: op (0, intensity) is expose, (1, dt) is decay. 56 seeded sessions of 200 steps at dt
    from 1/60 to 600, a third of the steps exposures, under the default parameters or one of three others; the 1.2.0
    tests' exposure runs; then short sessions through NaN, ±inf, negative and zero inputs and parameters."""
    dts = [1.0 / 60.0, 1.0 / 30.0, 0.1, 1.0, 10.0, 100.0, 600.0]
    picks = [None, None, 1.0, 0.0, 0.1, 1e-7, 2.0, -0.5]
    d = hm.params_default()
    others = [(0.5, 1.0, 0.01, 0.5, 0.1), (0.05, 0.6, 0.0005, 0.1, 0.02), (0.3, 0.95, 0.03, 1.0, 0.5)]
    out = []
    for k in range(56):
        dt = dts[k % len(dts)]
        p = d if k % 4 else others[(k // 4) % len(others)]
        ops = []
        for _ in range(200):
            if rng.unit() < 1.0 / 3.0:
                x = picks[rng.int(0, len(picks) - 1)]
                ops.append((0, rng.unit() if x is None else x))
            else:
                ops.append((1, dt))
        out.append((p, ops))
    out.append((d, [(0, 0.1)] * 20))
    out.append((d, [(0, 1.0)] * 5))
    out.append((d, [(0, 0.0)] * 100))
    out.append((d, [(0, 0.0)] * 20 + [(1, 1000.0)]))
    out.append((d, [(0, 0.5), (1, 10.0)]))
    out.append((d, [(0, NAN), (1, 1.0), (0, 0.5)]))
    out.append((d, [(0, 0.5), (1, INF), (0, 0.5), (1, NAN), (0, 0.5)]))
    out.append((d, [(0, 0.9), (1, -1.0), (1, -INF), (0, INF), (0, -INF)]))
    out.append(((0.15, -0.5, 0.003, 0.3, 0.05), [(0, 0.2)] * 6 + [(1, 1.0)] * 4))
    out.append(((0.15, NAN, 0.003, 0.3, 0.05), [(0, 0.2)] * 3 + [(1, 1.0)] * 3))
    out.append(((NAN, 0.9, NAN, INF, -0.05), [(0, 0.2), (1, 1.0), (0, 0.0), (1, 10.0)]))
    out.append(((0.0, 0.0, 0.0, 0.0, 0.0), [(0, 1.0), (1, 1.0)] * 4))
    return out


def dual_process_scripts():
    """Groves & Thompson's dual-process habituation (1970), with Thompson & Spencer's (1966) properties, as
    habituation.rs sessions under the default parameters, a trial every 10 time units. Op (0, i) exposes, (1, dt)
    decays, and (2, i) adds dishabituation_boost(i) to sensitization, as 1.2.0's dishabituation test does. A weak
    stimulus (0.2) for 40 trials, a rest of 500, then 10 trials again (decrement, spontaneous recovery, faster
    re-habituation); a strong one (0.8) for 40 trials (less habituation); the weak series, a strong extraneous stimulus
    (0.9), then 5 trials (dishabituation); five intense exposures (1.0), then 20 units of rest (sensitization, which
    fades faster than habituation)."""
    def trials(i, n):
        return [(0, i), (1, 10.0)] * n
    return [trials(0.2, 40) + [(1, 500.0)] + trials(0.2, 10), trials(0.8, 40),
            trials(0.2, 40) + [(2, 0.9)] + trials(0.2, 5), [(0, 1.0)] * 5 + [(1, 1.0)] * 20]


def habituation_rows(T=T32):
    """habituation.rs (M2 part 4), the f32 tier: StimulusResponse's new and default and HabituationParams' default
    (A); expose (B) and decay (C, exp) one step at a time over each field's edges (NaN, ±inf, ±0, the 1e-6 floors,
    habituation_max, the count at 0 and u32's maximum and past them) under the default and edge parameters (a negative
    or NaN habituation_max among them: ADR 002 row 18), and seeded draws; response_multiplier (B), is_habituated and
    is_sensitized (A) at the 0.2 and 1.5 thresholds; dishabituation_boost and generalized_habituation (B); 68 sessions
    (T) in frames of 20 steps, each frame from the state the last one reached; the serde codecs and Debug of both
    structs (A)."""
    m = g.Module(T.dir + "habituation")
    rng = Rng(0x68616269)  # "habi"
    hm = HabituationModel(T)
    tok, R, L = T.tok, hm.R, hm.L

    if rs.struct_names(rs.module_src("habituation"), "StimulusResponse") != SR_FIELDS:
        raise SystemExit("gen: StimulusResponse's fields changed")
    if rs.struct_names(rs.module_src("habituation"), "HabituationParams") != HP_FIELDS:
        raise SystemExit("gen: HabituationParams' fields changed")

    def st_toks(st):
        return [tok(st[0]), tok(st[1]), g.i(st[2])]

    def p_toks(p):
        return [tok(x) for x in p]

    d = hm.params_default()
    m.row("habituation::StimulusResponse::new", "A", [], st_toks(hm.new()))
    m.row("habituation::StimulusResponse::default", "A", [], st_toks(hm.new()))
    m.row("habituation::HabituationParams::default", "A", [], p_toks(d))

    floor = L("1e-6")
    hmax = d[1]
    vals = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-7, 0.5, 1.0, 2.0, INF)]
    vals += [floor, T.next_down(floor), T.next_up(floor), hmax, T.next_down(hmax), T.next_up(hmax)]
    counts = [0, 1, 7, U32_MAX - 1, U32_MAX, -1, U32_MAX + 1, 1 << 40]
    states = [(h, s, counts[(i + j) % len(counts)]) for i, h in enumerate(vals) for j, s in enumerate(vals[::2])]
    states += [(R(rng.uniform(-0.2, 1.0)), R(rng.uniform(0.0, 3.0)), rng.int(0, 1000)) for _ in range(120)]
    params = [d, (0.5, 1.0, 0.01, 0.5, 0.1), (0.15, 0.0, 0.003, 0.3, 0.05), (0.15, -0.5, 0.003, 0.3, 0.05),
              (0.15, NAN, 0.003, 0.3, 0.05), (0.15, INF, 0.003, 0.3, 0.05), (NAN, 0.9, NAN, NAN, NAN),
              (-0.15, 0.9, -0.003, -0.3, -0.05), (INF, 0.9, INF, INF, INF), (0.0, 0.0, 0.0, 0.0, 0.0),
              (1.0, 1.0, 1.0, 1.0, 1.0)]
    params = [tuple(R(x) for x in p) for p in params]
    intensities = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-7, 0.1, 0.5, 0.8, 1.0, 2.0, INF)]
    intensities += [R(rng.unit()) for _ in range(8)]
    for st in states[:len(vals) * 6]:
        for x in intensities[::2]:
            m.row("habituation::StimulusResponse::expose", "B", st_toks(st) + [tok(x)] + p_toks(d),
                  st_toks(hm.expose(st, x, d)))
    for p in params:
        for st in states[::9]:
            for x in intensities[::3]:
                m.row("habituation::StimulusResponse::expose", "B", st_toks(st) + [tok(x)] + p_toks(p),
                      st_toks(hm.expose(st, x, p)))
    for st in states[-120:]:
        x = R(rng.unit())
        m.row("habituation::StimulusResponse::expose", "B", st_toks(st) + [tok(x)] + p_toks(d),
              st_toks(hm.expose(st, x, d)))
    dts = [R(x) for x in (0.0, -0.0, 1.0 / 60.0, 1.0 / 30.0, 0.1, 1.0, 10.0, 100.0, 600.0, 1000.0, -1.0, 1e30, INF,
                          NAN)]
    for st in states[:len(vals) * 6]:
        for dt in dts:
            m.row("habituation::StimulusResponse::decay", "C", st_toks(st) + [tok(dt)] + p_toks(d),
                  st_toks(hm.decay(st, dt, d)))
    for p in params:
        for st in states[::11]:
            for dt in dts[::2]:
                m.row("habituation::StimulusResponse::decay", "C", st_toks(st) + [tok(dt)] + p_toks(p),
                      st_toks(hm.decay(st, dt, p)))
    for st in states[-120:]:
        dt = R(rng.uniform(0.0, 1000.0))
        m.row("habituation::StimulusResponse::decay", "C", st_toks(st) + [tok(dt)] + p_toks(d),
              st_toks(hm.decay(st, dt, d)))

    # The thresholds: (1 − h)·(1 + s) about 0.2 and 1.5, a few ulps each side.
    shown = list(states)
    h8 = L("0.8")
    for k in range(-3, 4):
        shown.append((T.from_bits(T.bits(h8) + k), 0.0, 0))
    s5 = L("0.5")
    for k in range(-3, 4):
        shown.append((0.0, T.from_bits(T.bits(s5) + k), 0))
    for st in shown:
        m.row("habituation::StimulusResponse::response_multiplier", "B", st_toks(st), [tok(hm.multiplier(st))])
        m.row("habituation::StimulusResponse::is_habituated", "A", st_toks(st), [g.i(hm.habituated(st))])
        m.row("habituation::StimulusResponse::is_sensitized", "A", st_toks(st), [g.i(hm.sensitized(st))])
    for x in intensities:
        for p in params:
            m.row("habituation::dishabituation_boost", "B", [tok(x)] + p_toks(p), [tok(hm.boost(x, p))])
    sources = vals + [R(rng.uniform(0.0, 1.0)) for _ in range(10)]
    sims = intensities + [R(x) for x in (0.2, 0.7)]
    for src in sources:
        for sim in sims:
            m.row("habituation::generalized_habituation", "B", [tok(src), tok(sim)], [tok(hm.generalized(src, sim))])
    for p, ops in habituation_sessions(rng, hm):
        p = tuple(R(x) for x in p)
        st = hm.new()
        for at in range(0, len(ops), 20):
            frame = ops[at:at + 20]
            ins = p_toks(p) + st_toks(st)
            for kind, a in frame:
                a32 = R(a)
                ins += [g.i(kind), tok(a32)]
                st = hm.expose(st, a32, p) if kind == 0 else hm.decay(st, a32, p)
            m.row("habituation::StimulusResponse::session", "T", ins, st_toks(st))

    # serde and Debug.
    def sr_doc(st):
        return ('{"habituation":' + rs.json_float(st[0], T.width) + ',"sensitization":' + rs.json_float(st[1], T.width)
                + f',"exposure_count":{sat_u32(st[2])}}}')

    def sr_value(st):
        return ("struct", "StimulusResponse", [("habituation", (T.ty, st[0])), ("sensitization", (T.ty, st[1])),
                                               ("exposure_count", ("int", sat_u32(st[2])))])

    seen = states[:30] + states[-6:] + [hm.expose(hm.new(), L("0.5"), d), (L("0.5"), L("0.3"), 7)]
    docs = []
    for st in seen:
        doc = sr_doc(st)
        m.row("habituation::StimulusResponse::to_json", "A", st_toks(st), [g.s(doc)])
        v = sr_value(st)
        m.row("habituation::StimulusResponse::debug", "A", st_toks(st),
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(x == x and not math.isinf(x) for x in st[:2]):
            docs.append(doc.encode())
    docs += [b'{"exposure_count":7,"sensitization":0.3,"habituation":0.5}', b'[0.5,0.3,7]', b'[0.5,0.3]',
             b'[0.5,0.3,7,1]', b'{"habituation":0.5,"sensitization":0.3}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":7,"label":"x"}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":7.0}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":-0}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":-1}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":4294967295}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":4294967296}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":18446744073709551616}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":1e2}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":"7"}',
             b'{"habituation":0.5,"sensitization":0.3,"exposure_count":null}',
             b'{"habituation":1,"sensitization":-0,"exposure_count":0}',
             b'{"habituation":1e39,"sensitization":-1e-46,"exposure_count":3}',
             b'{"habituation":"0.5","sensitization":0.3,"exposure_count":7}',
             b'{"habituation":0.5,"habituation":0.6,"sensitization":0.3,"exposure_count":7}',
             b"{}", b"null", b'"StimulusResponse"', b"",
             b' { "habituation" : 0.25 , "sensitization" : 0 , "exposure_count" : 12 } ']
    for doc in docs:
        try:
            nodes = serde_struct(json_value(doc), SR_FIELDS)
        except JsonRefused:
            nodes = None
        out = None
        if nodes is not None:
            h, s = json_node_float(nodes[0], T.width), json_node_float(nodes[1], T.width)
            n = json_node_uint(nodes[2], 32)
            if None not in (h, s, n):
                out = [tok(h), tok(s), g.i(n)]
        m.row("habituation::StimulusResponse::from_json", "A", [g.sb(doc)], out or [g.err("Deserialize")])

    pdocs = []
    for p in params + [(R(rng.unit()), R(rng.unit()), R(rng.unit()), R(rng.unit()), R(rng.unit())) for _ in range(6)]:
        doc = "{" + ",".join(f'"{k}":{rs.json_float(x, T.width)}' for k, x in zip(HP_FIELDS, p)) + "}"
        m.row("habituation::HabituationParams::to_json", "A", p_toks(p), [g.s(doc)])
        v = ("struct", "HabituationParams", [(k, (T.ty, x)) for k, x in zip(HP_FIELDS, p)])
        m.row("habituation::HabituationParams::debug", "A", p_toks(p),
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(x == x and not math.isinf(x) for x in p):
            pdocs.append(doc.encode())
    pdocs += [b'[0.15,0.9,0.003,0.3,0.05]', b'[0.15,0.9,0.003,0.3]',
              b'{"habituation_rate":0.15,"habituation_max":0.9,"habituation_decay":0.003,"sensitization_rate":0.3}',
              b'{"sensitization_decay":0.05,"sensitization_rate":0.3,"habituation_decay":0.003,"habituation_max":0.9,'
              b'"habituation_rate":0.15,"extra":[1,2]}',
              b'{"habituation_rate":1,"habituation_max":-0,"habituation_decay":2e-3,"sensitization_rate":3E-1,'
              b'"sensitization_decay":0.05}',
              b'{"habituation_rate":null,"habituation_max":0.9,"habituation_decay":0.003,"sensitization_rate":0.3,'
              b'"sensitization_decay":0.05}', b"{}", b"[]", b"0.15"]
    for doc in pdocs:
        try:
            nodes = serde_struct(json_value(doc), HP_FIELDS)
        except JsonRefused:
            nodes = None
        xs = None if nodes is None else [json_node_float(n, T.width) for n in nodes]
        outs = [g.err("Deserialize")] if xs is None or None in xs else [tok(x) for x in xs]
        m.row("habituation::HabituationParams::from_json", "A", [g.sb(doc)], outs)

    # The reference scenario (port plan §6.2): dual-process habituation, frame by frame.
    for ops in dual_process_scripts():
        st = hm.new()
        for at in range(0, len(ops), 20):
            ins = p_toks(d) + st_toks(st)
            for kind, a in ops[at:at + 20]:
                a32 = R(a)
                ins += [g.i(kind), tok(a32)]
                if kind == 0:
                    st = hm.expose(st, a32, d)
                elif kind == 1:
                    st = hm.decay(st, a32, d)
                else:
                    st = (st[0], R(st[1] + hm.boost(a32, d)), st[2])
            m.row("habituation::scenario::dual_process", "T", ins, st_toks(st))
    return m


# ── memory (M2 part 5) ──
#
# memory.rs read as text and transcribed in its operation order at a tier's precision, as stress's and habituation's
# models are: `forget` and `social_recognition` take exp correctly rounded (MPFR), a count converts to a float once
# (`as f32`), Rust's clamp passes NaN through and its max drops a NaN. Counts are u32s held in an i64, saturated into
# u32's range (ADR 002 row 7). One D11 change (ADR 002 row 11, ADR 004): MemoryTrace's reader clamps strength and
# valence as `new` does, where 1.2.0's derived reader took any value.

MT_FIELDS = ["memory_type", "strength", "reinforcement_count", "valence"]


class MemoryModel:
    """memory.rs at one precision tier. A trace is (memory_type index, strength, reinforcement_count, valence)."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def new(self, k, s, v):
        ints = dict(ctor_ints("memory", "MemoryTrace", "new"))
        return (k, rclamp(s, 0.0, 1.0), int(ints["reinforcement_count"]), rclamp(v, self.L("-1.0"), 1.0))

    def of_int(self, n):
        return self.R(float(n))  # `n as f32`: exact in binary64 below 2^53, then one rounding

    def reinforce(self, st, a_in):
        R, L = self.R, self.L
        k, s, n, v = st
        a = rclamp(a_in, 0.0, 1.0)
        n = min(sat_u32(n) + 1, U32_MAX)
        room = R(L("1.0") - s)
        s = R(s + R(R(room * a) * L("0.5")))
        s = rclamp(s, 0.0, 1.0)
        return (k, s, n, v)

    def forget(self, st, dt):
        R, L = self.R, self.L
        k, s, n, v = st
        prot = R(L("1.0") / R(L("1.0") + R(self.of_int(sat_u32(n)) * L("0.2"))))
        rate = R(L("0.01") * prot)
        s = R(s * self.t.exp(R(-rate * dt)))
        if s < L("1e-6"):
            s = 0.0
        return (k, s, n, v)

    def accessible(self, st):
        return 1 if st[1] > self.L("0.1") else 0

    def aversive(self, st):
        return 1 if st[3] < self.L("-0.3") else 0

    def appetitive(self, st):
        return 1 if st[3] > self.L("0.3") else 0

    def neophobia(self, f_in):
        R, L = self.R, self.L
        f = rclamp(f_in, 0.0, 1.0)
        return R(L("1.0") - R(f * L("0.7")))

    def spatial(self, m_in, e_in):
        R, L = self.R, self.L
        m = rclamp(m_in, 0.0, 1.0)
        e = rclamp(e_in, 0.0, 1.0)
        return R(m * R(L("0.3") + R(e * L("0.7"))))

    def social(self, enc, t):
        R, L = self.R, self.L
        enc = sat_u32(enc)
        if enc == 0:
            return 0.0
        buildup = R(L("1.0") - self.t.exp(R(L("-0.3") * self.of_int(enc))))
        decay = self.t.exp(R(L("-0.01") * rmax(t, 0.0)))
        return R(buildup * decay)


def memory_sessions(rng, mm, kinds):
    """[(start, ops)] of class T: op (0, amount) is reinforce, (1, dt) is forget. 56 seeded sessions of 200 steps at dt
    from 1/60 to 600, a third of the steps reinforcements, each from a new trace; the 1.2.0 tests' runs; sessions from
    a count either side of 27,958, where binary32's per-step factor at dt 1/60 rounds to 1 (ADR 005); and short
    sessions through NaN, ±inf and negative inputs."""
    dts = [1.0 / 60.0, 1.0 / 30.0, 0.1, 1.0, 10.0, 100.0, 600.0]
    picks = [None, None, 1.0, 0.0, 0.3, 0.6, 1e-7, 2.0, -0.5]
    R = mm.R
    out = []
    for k in range(56):
        dt = dts[k % len(dts)]
        start = mm.new(k % len(kinds), R(rng.unit()), R(rng.uniform(-1.0, 1.0)))
        ops = []
        for _ in range(200):
            if rng.unit() < 1.0 / 3.0:
                x = picks[rng.int(0, len(picks) - 1)]
                ops.append((0, rng.unit() if x is None else x))
            else:
                ops.append((1, dt))
        out.append((start, ops))
    L = mm.L
    out.append((mm.new(0, L("0.8"), L("0.5")), [(1, 50.0)]))
    out.append((mm.new(1, L("0.5"), L("0.3")), [(1, 200.0)]))
    out.append((mm.new(0, L("0.8"), L("0.5")), [(0, 0.3)] * 10 + [(1, 20.0)]))
    out.append((mm.new(2, L("0.9"), L("0.5")), [(0, 0.5)]))
    for n in (27957, 27958, U32_MAX - 1):
        out.append(((3, L("0.8"), n, L("-0.5")), [(1, 1.0 / 60.0)] * 20 + [(0, 0.5), (1, 1.0 / 60.0)] * 10))
    out.append((mm.new(4, NAN, NAN), [(0, 0.5), (1, 1.0), (0, NAN), (1, NAN)]))
    out.append((mm.new(5, L("0.5"), L("0.5")), [(1, INF), (0, 0.5), (1, -1.0), (1, -INF), (0, INF), (0, -INF)]))
    return out


def memory_rows(T=T32):
    """memory.rs (M2 part 5), the f32 tier: MemoryTrace's new over its inputs' edges (A); reinforce (B) and forget (C,
    exp) one step at a time over each field's edges (NaN, ±inf, ±0, the 1e-6 floor, the count at 0, 27,958 and u32's
    maximum and past them) and seeded draws; the three predicates at their thresholds (A); neophobia_modifier and
    spatial_reliability (B); social_recognition (C) over its counts and times; 68 sessions (T) in frames of 20 steps;
    the serde codecs and Debug of MemoryType and MemoryTrace, the reader clamping as `new` does (A, ADR 002 row 11)."""
    m = g.Module(T.dir + "memory")
    rng = Rng(0x6D656D6F)  # "memo"
    mm = MemoryModel(T)
    tok, R, L = T.tok, mm.R, mm.L
    kinds = enum_variants("memory", "MemoryType")
    if kinds != ["FoodSource", "WaterSource", "Shelter", "Threat", "Individual", "Territory", "Waypoint"]:
        raise SystemExit(f"gen: MemoryType's variants changed: {kinds}")
    if rs.struct_names(rs.module_src("memory"), "MemoryTrace") != MT_FIELDS:
        raise SystemExit("gen: MemoryTrace's fields changed")

    def ek(k):
        return g.e("MemoryType", kinds[k])

    def st_toks(st):
        return [ek(st[0]), tok(st[1]), g.i(st[2]), tok(st[3])]

    def nb(x):
        return [T.next_down(x), x, T.next_up(x)]

    strengths = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-7, 0.5, 0.8, 1.0, 2.0, INF)]
    strengths += nb(L("1e-6")) + nb(L("0.1")) + [T.next_down(1.0)]
    valences = [R(x) for x in (NAN, -INF, -2.0, -1.0, -0.0, 0.0, 1.0, 2.0, INF)] + nb(L("-0.3")) + nb(L("0.3"))
    for k in range(len(kinds)):
        for s in strengths:
            for v in valences[k % 3::3]:
                m.row("memory::MemoryTrace::new", "A", [ek(k), tok(s), tok(v)], st_toks(mm.new(k, s, v)))
    counts = [0, 1, 2, 10, 27957, 27958, U32_MAX - 1, U32_MAX, -1, U32_MAX + 1, 1 << 40]
    states = [(i % len(kinds), s, counts[(i + j) % len(counts)], valences[(i * 3 + j) % len(valences)])
              for i, s in enumerate(strengths) for j in range(len(counts))]
    states += [(rng.int(0, len(kinds) - 1), R(rng.uniform(-0.2, 1.2)), rng.int(0, 60), R(rng.uniform(-1.2, 1.2)))
               for _ in range(120)]
    amounts = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-7, 0.3, 0.4, 0.5, 0.6, 1.0, 2.0, INF)]
    amounts += [R(rng.unit()) for _ in range(6)]
    core = states[:len(strengths) * len(counts)]
    for st in core:
        for a in amounts[::2]:
            m.row("memory::MemoryTrace::reinforce", "B", st_toks(st) + [tok(a)], st_toks(mm.reinforce(st, a)))
    for st in states[len(core):]:
        a = amounts[rng.int(0, len(amounts) - 1)]
        m.row("memory::MemoryTrace::reinforce", "B", st_toks(st) + [tok(a)], st_toks(mm.reinforce(st, a)))
    dts = [R(x) for x in (0.0, -0.0, 1.0 / 60.0, 1.0 / 30.0, 0.1, 1.0, 10.0, 20.0, 50.0, 100.0, 200.0, 600.0, -1.0,
                          1e30, INF, NAN)]
    for st in core:
        for dt in dts:
            m.row("memory::MemoryTrace::forget", "C", st_toks(st) + [tok(dt)], st_toks(mm.forget(st, dt)))
    for st in states[len(core):]:
        dt = R(rng.uniform(0.0, 600.0))
        m.row("memory::MemoryTrace::forget", "C", st_toks(st) + [tok(dt)], st_toks(mm.forget(st, dt)))
    for st in states:
        m.row("memory::MemoryTrace::is_accessible", "A", st_toks(st), [g.i(mm.accessible(st))])
        m.row("memory::MemoryTrace::is_aversive", "A", st_toks(st), [g.i(mm.aversive(st))])
        m.row("memory::MemoryTrace::is_appetitive", "A", st_toks(st), [g.i(mm.appetitive(st))])
    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.5, 0.8, 0.9, 1.0, 2.0, INF)]
    unit += [R(rng.unit()) for _ in range(12)]
    for f in unit:
        m.row("memory::neophobia_modifier", "B", [tok(f)], [tok(mm.neophobia(f))])
    for a in unit:
        for b in unit[::2]:
            m.row("memory::spatial_reliability", "B", [tok(a), tok(b)], [tok(mm.spatial(a, b))])
    encs = [0, 1, 2, 5, 8, 10, 100, 27958, 1 << 24, (1 << 24) + 1, U32_MAX, -1, -5, U32_MAX + 1, 1 << 40, 1 << 62]
    encs += [rng.int(1, 200) for _ in range(8)]
    times = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, 1e-7, 1.0, 10.0, 50.0, 100.0, 1000.0, 1e6, INF)]
    times += [R(rng.uniform(0.0, 500.0)) for _ in range(6)]
    for n in encs:
        for t in times:
            m.row("memory::social_recognition", "C", [g.i(n), tok(t)], [tok(mm.social(n, t))])
    for start, ops in memory_sessions(rng, mm, kinds):
        st = tuple(R(x) if isinstance(x, float) else x for x in start)
        for at in range(0, len(ops), 20):
            frame = ops[at:at + 20]
            ins = st_toks(st)
            for kind, a in frame:
                a32 = R(a)
                ins += [g.i(kind), tok(a32)]
                st = mm.reinforce(st, a32) if kind == 0 else mm.forget(st, a32)
            m.row("memory::MemoryTrace::session", "T", ins, st_toks(st))

    # serde and Debug.
    for n in kinds:
        m.row("memory::MemoryType::to_json", "A", [g.e("MemoryType", n)], [g.s(f'"{n}"')])
        m.row("memory::MemoryType::debug", "A", [g.e("MemoryType", n)], [g.s(n)])
    vdocs = [f'"{n}"'.encode() for n in kinds] + [f'{{"{n}":null}}'.encode() for n in kinds]
    vdocs += [b'"foodSource"', b'"Food Source"', b"3", b'{"Threat":0}', b'{"Threat":null,"Shelter":null}', b"null",
              b'["Waypoint"]', b' "Territory" ', b'"Fear"', b'""']
    for doc in vdocs:
        try:
            k = serde_unit(json_value(doc), kinds)
        except JsonRefused:
            k = None
        m.row("memory::MemoryType::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if k is None else g.e("MemoryType", kinds[k])])

    def mt_doc(st):
        return (f'{{"memory_type":"{kinds[st[0]]}","strength":' + rs.json_float(st[1], T.width)
                + f',"reinforcement_count":{sat_u32(st[2])},"valence":' + rs.json_float(st[3], T.width) + "}")

    def mt_value(st):
        fields = [("memory_type", ("unit", kinds[st[0]])), ("strength", (T.ty, st[1])),
                  ("reinforcement_count", ("int", sat_u32(st[2]))), ("valence", (T.ty, st[3]))]
        return ("struct", "MemoryTrace", fields)

    seen = states[:40] + states[-6:]
    seen += [mm.new(3, L("0.7"), L("-0.5")), mm.reinforce(mm.new(0, L("0.8"), L("0.5")), L("0.4"))]
    docs = []
    for st in seen:
        doc = mt_doc(st)
        m.row("memory::MemoryTrace::to_json", "A", st_toks(st), [g.s(doc)])
        v = mt_value(st)
        m.row("memory::MemoryTrace::debug", "A", st_toks(st),
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(x == x and not math.isinf(x) for x in (st[1], st[3])):
            docs.append(doc.encode())
    docs += [b'{"valence":-0.5,"reinforcement_count":1,"strength":0.7,"memory_type":"Threat"}',
             b'["Shelter",0.5,3,0.2]', b'["Shelter",0.5,3]',
             b'{"memory_type":{"Waypoint":null},"strength":0.25,"reinforcement_count":0,"valence":0,"x":[1]}',
             b'{"memory_type":"Threat","strength":1.5,"reinforcement_count":1,"valence":-3}',
             b'{"memory_type":"Threat","strength":-0.5,"reinforcement_count":1,"valence":2.5}',
             b'{"memory_type":"Threat","strength":-0,"reinforcement_count":1,"valence":-0.0}',
             b'{"memory_type":"Threat","strength":1e39,"reinforcement_count":1,"valence":-1e39}',
             b'{"memory_type":"Threat","strength":1e400,"reinforcement_count":1,"valence":0}',
             b'{"memory_type":"Threat","strength":1.0000000596046448,"reinforcement_count":1,'
             b'"valence":-1.0000000596046448}',
             b'{"memory_type":"Threat","strength":0.5,"reinforcement_count":4294967295,"valence":0}',
             b'{"memory_type":"Threat","strength":0.5,"reinforcement_count":4294967296,"valence":0}',
             b'{"memory_type":"Threat","strength":0.5,"reinforcement_count":1.0,"valence":0}',
             b'{"memory_type":"Threat","strength":0.5,"reinforcement_count":-1,"valence":0}',
             b'{"memory_type":"threat","strength":0.5,"reinforcement_count":1,"valence":0}',
             b'{"memory_type":"Threat","strength":null,"reinforcement_count":1,"valence":0}',
             b'{"memory_type":"Threat","strength":0.5,"reinforcement_count":1}', b"{}", b"null", b'"Threat"',
             b' { "memory_type" : "Individual" , "strength" : 0.3 , "reinforcement_count" : 2 , "valence" : 0.9 } ']
    for doc in docs:
        try:
            nodes = serde_struct(json_value(doc), MT_FIELDS)
        except JsonRefused:
            nodes = None
        out = None
        if nodes is not None:
            k = serde_unit(nodes[0], kinds)
            s = json_node_float(nodes[1], T.width)
            n = json_node_uint(nodes[2], 32)
            v = json_node_float(nodes[3], T.width)
            if None not in (k, s, n, v):
                out = [ek(k), tok(rclamp(s, 0.0, 1.0)), g.i(n), tok(rclamp(v, L("-1.0"), 1.0))]
        m.row("memory::MemoryTrace::from_json", "A", [g.sb(doc)], out or [g.err("Deserialize")])
    return m


# ── social (M3 part 1) ──
#
# social.rs read as text: HierarchyPosition clamps through 1.2.0's `math::clamp01` (NaN to 0, −0 to +0) in its
# constructor and its validating reader; `contest` compares two rounded products; group_cohesion sums the distances
# left to right from the −0.0 seed of Rust's float `Sum` (P1), divides by the count `as f32` and then by the maximum,
# and clamps with Rust's clamp (a NaN passes through). No D11 change: nothing in social.rs panics or depends on order
# beyond the sum's, which is transcribed.

SOCIAL_ROLES = ["Alpha", "Beta", "Subordinate", "Omega", "Sentinel", "Scout", "Worker", "Queen", "Drone", "Solitary"]


class SocialModel:
    """social.rs at one precision tier."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def dominant(self, v):
        return 1 if v > self.L("0.7") else 0

    def subordinate(self, v):
        return 1 if v < self.L("0.3") else 0

    def contest(self, a, b, sa, oa):
        """`(self.0 * self_aggression) > (opponent.0 * opponent_aggression)`."""
        return 1 if self.R(a * sa) > self.R(b * oa) else 0

    def cohesion(self, ds, mx):
        """group_cohesion: 0 for no distances or a maximum ≤ 0; else `(1 − avg / max).clamp(0, 1)`, the average the
        left-to-right sum from −0.0 over `len() as f32`."""
        R, L = self.R, self.L
        if not ds or mx <= 0.0:
            return 0.0
        total = -0.0
        for d in ds:
            total = R(total + d)
        avg = R(total / R(float(len(ds))))
        return rclamp(R(L("1.0") - R(avg / mx)), 0.0, 1.0)


def social_rows(T=T32):
    """social.rs (M3 part 1), the f32 tier: HierarchyPosition's constructor and predicates over NaN, ±inf, ±0 and the
    0.3, 0.7 and [0, 1] edges (A); contest over a grid of positions and aggressions (NaN, ±inf, ±0, negatives, past
    1), draws, and near ties where the two products round together or apart (B); eq and cmp (A); group_cohesion over
    empty, single, tied and long slices, NaN, ±inf, ±0 and negative distances, sums whose order shows, and maxima at
    their edges (B); the serde codecs and Debug of SocialRole and HierarchyPosition, the reader clamping (A)."""
    m = g.Module(T.dir + "social")
    rng = Rng(0x736F6369)  # "soci"
    sm = SocialModel(T)
    tok, R, L = T.tok, sm.R, sm.L
    roles = enum_variants("social", "SocialRole")
    if roles != SOCIAL_ROLES:
        raise SystemExit(f"gen: SocialRole's variants changed: {roles}")

    def nb(x):
        return [T.next_down(x), x, T.next_up(x)]

    vals = [R(x) for x in (NAN, T.from_bits(0xFFC00001), -INF, -1.0, -0.5, -0.0, 0.0, F32_SUB, 1e-7, 0.5, 1.0, 1.5,
                           2.0, INF)]
    vals += nb(L("0.3")) + nb(L("0.7")) + [T.next_down(1.0), T.next_up(1.0)]
    vals += [R(rng.uniform(-0.5, 1.5)) for _ in range(30)]
    for v in vals:
        m.row("social::HierarchyPosition::new", "A", [tok(v)], [tok(clamp01(v))])
        m.row("social::HierarchyPosition::is_dominant", "A", [tok(v)], [g.i(sm.dominant(v))])
        m.row("social::HierarchyPosition::is_subordinate", "A", [tok(v)], [g.i(sm.subordinate(v))])
    for a in vals[:22]:
        for b in vals[:22:3]:
            m.row("social::HierarchyPosition::eq", "A", [tok(a), tok(b)], [g.i(1 if a == b else 0)])
            m.row("social::HierarchyPosition::cmp", "A", [tok(a), tok(b)], [g.i(partial_cmp(a, b))])

    # contest: a position grid against itself under an aggression grid, then draws and near ties.
    pos = [R(x) for x in (0.0, F32_SUB, 0.1, 0.3, 0.4, 0.5, 0.6, 0.7, 0.9, 1.0)]
    aggr = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.3, 0.5, 0.7, 0.8, 1.0, 2.0, INF)]

    def contest_row(a, b, sa, oa):
        m.row("social::HierarchyPosition::contest", "B", [tok(a), tok(b), tok(sa), tok(oa)],
              [g.i(sm.contest(a, b, sa, oa))])

    for i, a in enumerate(pos):
        for j, b in enumerate(pos):
            for s, sa in enumerate(aggr):
                for oa in aggr[(i + j + s) % 4::4]:
                    contest_row(a, b, sa, oa)
    for _ in range(200):
        contest_row(R(rng.unit()), R(rng.unit()), R(rng.uniform(0.0, 1.5)), R(rng.uniform(0.0, 1.5)))
    for _ in range(150):
        a, sa, b = R(rng.unit()), R(rng.unit()), R(rng.uniform(0.05, 1.0))
        oa = R(R(a * sa) / b)
        for x in nb(oa):
            contest_row(a, b, sa, x)
    for a, b, sa, oa in ((0.9, 0.6, 0.8, 0.8), (0.4, 0.6, 1.0, 0.3), (0.9, 0.4, 0.8, 0.8), (0.9, 0.6, 0.8, 0.7)):
        contest_row(R(a), R(b), R(sa), R(oa))

    # group_cohesion: input 0 is the maximum, the rest the distances.
    slices = [[], [0.0], [-0.0], [1.0], [50.0], [100.0], [150.0], [NAN], [INF], [-INF], [-1.0], [F32_SUB],
              [1.0, 2.0, 1.5], [2.0, 3.0, 1.5], [80.0, 90.0, 95.0], [-0.0, -0.0], [0.0, -0.0], [-0.0, 0.0], [5.0] * 7,
              [INF, -INF], [INF, 1.0], [NAN, 1.0], [1.0, NAN], [16777216.0, 1.0, 1.0], [1.0, 1.0, 16777216.0],
              [1e30, 1.0, -1e30], [-1e30, 1e30, 1.0], [3e38, 3e38, -3e38], [-3e38, 3e38, 3e38], [0.1] * 10,
              [0.1] * 100, [i * 0.5 for i in range(100)], [100.0, 0.0], [-50.0, 250.0], [1e-7] * 3]
    for n in (2, 3, 5, 16, 33, 100, 257, 1000):
        slices.append([rng.uniform(0.0, 120.0) for _ in range(n)])
        slices.append([rng.uniform(-10.0, 10.0) for _ in range(n)])
    maxes = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-7, 1.0, 2.5, 50.0, 100.0, 1e30, INF)]
    for k, ds in enumerate(slices):
        ds = [R(x) for x in ds]
        for mx in (maxes if len(ds) <= 100 else maxes[k % 2::2]):
            m.row("social::group_cohesion", "B", [tok(mx)] + [tok(x) for x in ds], [tok(sm.cohesion(ds, mx))])
    for _ in range(60):
        ds = [R(rng.uniform(0.0, 150.0)) for _ in range(rng.int(1, 12))]
        mx = R(rng.uniform(1.0, 200.0))
        m.row("social::group_cohesion", "B", [tok(mx)] + [tok(x) for x in ds], [tok(sm.cohesion(ds, mx))])

    # serde and Debug.
    for n in roles:
        m.row("social::SocialRole::to_json", "A", [g.e("SocialRole", n)], [g.s(f'"{n}"')])
        m.row("social::SocialRole::debug", "A", [g.e("SocialRole", n)], [g.s(n)])
    rdocs = [f'"{n}"'.encode() for n in roles] + [f'{{"{n}":null}}'.encode() for n in roles]
    rdocs += [b'"alpha"', b'"ALPHA"', b"0", b'{"Alpha":0}', b'{"Alpha":null,"Beta":null}', b"null", b'["Queen"]',
              b' "Drone" ', b'"Leader"', b'""']
    for doc in rdocs:
        try:
            k = serde_unit(json_value(doc), roles)
        except JsonRefused:
            k = None
        m.row("social::SocialRole::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if k is None else g.e("SocialRole", roles[k])])
    clamped = sorted({T.bits(clamp01(v)) for v in vals})
    for b in clamped:
        x = T.from_bits(b)
        m.row("social::HierarchyPosition::to_json", "A", [tok(x)], [g.s(rs.json_float(x, T.width))])
        hv = ("tuple", "HierarchyPosition", [(T.ty, x)])
        m.row("social::HierarchyPosition::debug", "A", [tok(x)], [g.s(rs.debug_render(hv, False)),
                                                                  g.s(rs.debug_render(hv, True))])
    hdocs = [b"0.85", b"0.5", b"42.0", b"-1.0", b"5.0", b"-3.5", b"1", b"0", b"-0", b"-0.0", b"1e39", b"-1e39",
             b"1e400", b"0.69999998807907104", b"0.70000001", b" 0.3 ", b"[0.5]", b'"0.5"', b"null", b"",
             b'{"HierarchyPosition":0.5}', b"NaN", b"true"]
    for doc in hdocs:
        x = json_read_float(doc, T.width)
        m.row("social::HierarchyPosition::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if x is None else tok(clamp01(x))])
    return m


# ── contagion (M3 part 2) ──
#
# contagion.rs read as text: Susceptibility's `new` clamps each field with Rust's clamp (a NaN passes through) and
# `effective` scales the base by the rank and arousal factors in the source's order; emotional_influence returns 0 at
# or past the range or for a range ≤ 0, else the quadratic falloff times the rank boost, clamped; aggregate_pressure sums
# each state's magnitudes from +0 (`0.0_f32`, not `Sum`'s seed) and takes `max_by` over the four totals in declaration
# order, the last of equals and a NaN compared Equal (ADR 002 row 5: no D11 change); contagion_transfer scales by 1.5
# on a match. One D11 change (ADR 002 row 11): Susceptibility's reader clamps every field to [0, 1], as `new` does.

CONTAGION_STATES = ["Fear", "Aggression", "Calm", "Excitement"]
SUSC_FIELDS = ["base", "rank", "arousal"]


class ContagionModel:
    """contagion.rs at one precision tier. A susceptibility is (base, rank, arousal); an influence (magnitude, state
    index)."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def susc_new(self, b, r, a):
        return tuple(rclamp(x, 0.0, 1.0) for x in (b, r, a))

    def effective(self, s):
        """`(base * (1 − rank·0.5) * (1 + arousal·0.5)).clamp(0, 1)`."""
        R, L = self.R, self.L
        b, r, a = s
        rank_factor = R(L("1.0") - R(r * L("0.5")))
        return rclamp(R(R(b * rank_factor) * R(L("1.0") + R(a * L("0.5")))), 0.0, 1.0)

    def influence(self, i, rk, d, mx):
        R, L = self.R, self.L
        if d >= mx or mx <= 0.0:
            return 0.0
        i = rclamp(i, 0.0, 1.0)
        rk = rclamp(rk, 0.0, 1.0)
        nd = R(d / mx)
        proximity = R(R(L("1.0") - nd) * R(L("1.0") - nd))
        boost = R(L("0.5") + R(rk * L("0.5")))
        return rclamp(R(R(i * proximity) * boost), 0.0, 1.0)

    def aggregate(self, infl):
        """None for no influences, else (state index, total): `max_by` over the four totals, a later one taken unless
        the kept one compares greater."""
        if not infl:
            return None
        tot = [0.0, 0.0, 0.0, 0.0]
        for mag, k in infl:
            tot[k] = self.R(tot[k] + mag)
        best = 0
        for j in range(1, 4):
            if tot[best] > tot[j]:
                continue
            best = j
        return best, tot[best]

    def transfer(self, inf, s, match):
        R, L = self.R, self.L
        bonus = L("1.5") if match else L("1.0")
        return rclamp(R(R(inf * s) * bonus), 0.0, 1.0)


def contagion_rows(T=T32):
    """contagion.rs (M3 part 2), the f32 tier: Susceptibility's new (A) and effective (B) over a grid of each field's
    edges (NaN, ±inf, ±0, the smallest subnormal, past [0, 1]) and draws; emotional_influence (B) over intensities,
    ranks, distances and ranges at their edges, at and beside the range, and draws; aggregate_pressure (B: presence,
    state and total) over empty, single, tied, NaN, ±inf, ±0, negative and cancelling slices, the bench's 20 and draws;
    contagion_transfer (B) matched and not; the serde codecs and Debug of EmotionalState and Susceptibility, the reader
    clamping (A, ADR 002 row 11)."""
    m = g.Module(T.dir + "contagion")
    rng = Rng(0x636F6E74)  # "cont"
    cm = ContagionModel(T)
    tok, R, L = T.tok, cm.R, cm.L
    states = enum_variants("contagion", "EmotionalState")
    if states != CONTAGION_STATES:
        raise SystemExit(f"gen: EmotionalState's variants changed: {states}")
    if rs.struct_names(rs.module_src("contagion"), "Susceptibility") != SUSC_FIELDS:
        raise SystemExit("gen: Susceptibility's fields changed")

    def es(k):
        return g.e("EmotionalState", states[k])

    def nb(x):
        return [T.next_down(x), x, T.next_up(x)]

    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0, 1.5, INF)]
    grid = [(b, r, a) for i, b in enumerate(unit) for j, r in enumerate(unit) for a in unit[(i + j) % 4::4]]
    for st in grid:
        m.row("contagion::Susceptibility::new", "A", [tok(x) for x in st], [tok(x) for x in cm.susc_new(*st)])
    draws = [(R(rng.unit()), R(rng.unit()), R(rng.unit())) for _ in range(100)]
    for st in grid + draws:
        m.row("contagion::Susceptibility::effective", "B", [tok(x) for x in st], [tok(cm.effective(st))])

    ints = [R(x) for x in (NAN, -1.0, -0.0, 0.0, 0.5, 0.7, 0.8, 1.0, 2.0, INF)]
    dists = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, 1.0, 5.0, 15.0, 50.0, 80.0, 101.0, INF)]
    ranges = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1.0, 100.0, 1e30, INF)]
    pairs = [(ints[i], ints[(i * 3 + s) % len(ints)]) for i in range(len(ints)) for s in range(2)]

    def influence_row(i, rk, d, mx):
        m.row("contagion::emotional_influence", "B", [tok(i), tok(rk), tok(d), tok(mx)],
              [tok(cm.influence(i, rk, d, mx))])

    for d in dists:
        for mx in ranges:
            for i, rk in pairs:
                influence_row(i, rk, d, mx)
    for mx in (R(1.0), R(7.3), R(100.0)):
        for d in nb(mx) + nb(R(mx * 0.5)) + [T.next_up(0.0)]:
            for i, rk in ((R(0.8), R(0.7)), (R(1.0), R(1.0)), (R(0.5), R(0.0))):
                influence_row(i, rk, d, mx)
    for _ in range(300):
        influence_row(R(rng.unit()), R(rng.unit()), R(rng.uniform(0.0, 120.0)), R(rng.uniform(1.0, 110.0)))
    for i, rk, d, mx in ((0.8, 0.5, 1.0, 100.0), (0.8, 0.5, 80.0, 100.0), (1.0, 1.0, 101.0, 100.0),
                         (0.8, 0.9, 10.0, 100.0), (0.8, 0.1, 10.0, 100.0), (0.8, 0.7, 5.0, 100.0),
                         (0.8, 0.7, 80.0, 100.0), (0.8, 0.7, 15.0, 100.0)):
        influence_row(R(i), R(rk), R(d), R(mx))

    # aggregate_pressure: inputs (state, magnitude) pairs; outputs presence, then the state and total.
    slices = [[]] + [[(R(x), k)] for k in range(4) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.5, 1.0, INF)]
    slices += [[(0.5, 0), (0.5, 1)], [(0.5, 1), (0.5, 0)], [(0.5, k) for k in range(4)], [(0.5, k) for k in (3, 2, 1, 0)],
               [(0.25, 0), (0.25, 0), (0.5, 2)], [(0.8, 0), (0.6, 0), (0.5, 2)], [(0.8, 0), (0.5, 2)],
               [(NAN, 0), (0.5, 2)], [(0.5, 2), (NAN, 0)], [(NAN, 1)], [(NAN, 3), (0.1, 0)], [(0.1, 0), (NAN, 3)],
               [(-0.0, 0), (-0.0, 1)], [(0.0, 0), (-1.0, 1), (-1.0, 2), (-1.0, 3)], [(-1.0, k) for k in range(4)],
               [(INF, 0), (INF, 1)], [(INF, 0), (-INF, 0)], [(INF, 2), (-INF, 2), (0.5, 3)],
               [(1e30, 0), (1.0, 0), (-1e30, 0)], [(1e30, 0), (-1e30, 0), (1.0, 0)],
               [(16777216.0, 1), (1.0, 1), (1.0, 1), (16777217.0, 2)], [(0.1, k % 4) for k in range(40)]]
    bench = []
    for i in range(20):
        bench.append((R(L("0.5") + R(R(float(i)) * L("0.02"))), 0 if i % 3 == 0 else 2))
    slices.append(bench)
    for n in (1, 2, 3, 5, 8, 13, 21, 40):
        for _ in range(4):
            slices.append([(R(rng.uniform(-0.2, 1.2)), rng.int(0, 3)) for _ in range(n)])
        slices.append([(R(rng.int(0, 4) / 4.0), rng.int(0, 3)) for _ in range(n)])
    for sl in slices:
        sl = [(R(x), k) for x, k in sl]
        ins = [t for x, k in sl for t in (es(k), tok(x))]
        got = cm.aggregate(sl)
        m.row("contagion::aggregate_pressure", "B", ins,
              [g.i(0)] if got is None else [g.i(1), es(got[0]), tok(got[1])])

    for i, a in enumerate(unit):
        for b in unit[i % 2::2]:
            for match in (0, 1):
                m.row("contagion::contagion_transfer", "B", [tok(a), tok(b), g.i(match)],
                      [tok(cm.transfer(a, b, match))])
    for _ in range(100):
        a, b, match = R(rng.unit()), R(rng.unit()), rng.int(0, 1)
        m.row("contagion::contagion_transfer", "B", [tok(a), tok(b), g.i(match)], [tok(cm.transfer(a, b, match))])
    for a, b in ((0.5, 0.8), (1.0, 1.0)):
        for match in (0, 1):
            m.row("contagion::contagion_transfer", "B", [tok(R(a)), tok(R(b)), g.i(match)],
                  [tok(cm.transfer(R(a), R(b), match))])

    # serde and Debug.
    for n in states:
        m.row("contagion::EmotionalState::to_json", "A", [g.e("EmotionalState", n)], [g.s(f'"{n}"')])
        m.row("contagion::EmotionalState::debug", "A", [g.e("EmotionalState", n)], [g.s(n)])
    edocs = [f'"{n}"'.encode() for n in states] + [f'{{"{n}":null}}'.encode() for n in states]
    edocs += [b'"fear"', b'"FEAR"', b"0", b'{"Fear":0}', b'{"Fear":null,"Calm":null}', b"null", b'["Calm"]',
              b' "Excitement" ', b'"Joy"', b'""']
    for doc in edocs:
        try:
            k = serde_unit(json_value(doc), states)
        except JsonRefused:
            k = None
        m.row("contagion::EmotionalState::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if k is None else es(k)])

    def s_doc(st):
        return "{" + ",".join(f'"{f}":{rs.json_float(x, T.width)}' for f, x in zip(SUSC_FIELDS, st)) + "}"

    seen = grid[::23] + draws[:12] + [cm.susc_new(L("0.7"), L("0.3"), L("0.5"))]
    docs = []
    for st in seen:
        m.row("contagion::Susceptibility::to_json", "A", [tok(x) for x in st], [g.s(s_doc(st))])
        v = ("struct", "Susceptibility", [(f, (T.ty, x)) for f, x in zip(SUSC_FIELDS, st)])
        m.row("contagion::Susceptibility::debug", "A", [tok(x) for x in st],
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(x == x and not math.isinf(x) for x in st):
            docs.append(s_doc(st).encode())
    docs += [b'{"arousal":0.5,"rank":0.3,"base":0.7}', b"[0.7,0.3,0.5]", b"[0.7,0.3]", b'{"base":0.7,"rank":0.3}',
             b'{"base":1.5,"rank":-0.5,"arousal":2}', b'{"base":-0,"rank":-0.0,"arousal":0}',
             b'{"base":1e39,"rank":-1e39,"arousal":0.5}', b'{"base":1e400,"rank":0,"arousal":0}',
             b'{"base":1.0000000596046448,"rank":0.5,"arousal":0.5}', b'{"base":null,"rank":0,"arousal":0}',
             b'{"base":"0.5","rank":0,"arousal":0}', b'{"base":0.5,"rank":0.5,"arousal":0.5,"x":[1,{}]}', b"{}",
             b"null", b'"Fear"', b' { "base" : 0.25 , "rank" : 1 , "arousal" : 0.75 } ']
    for doc in docs:
        try:
            nodes = serde_struct(json_value(doc), SUSC_FIELDS)
        except JsonRefused:
            nodes = None
        xs = None if nodes is None else [json_node_float(n, T.width) for n in nodes]
        m.row("contagion::Susceptibility::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize")] if xs is None or None in xs else [tok(rclamp(x, 0.0, 1.0)) for x in xs])

    # The M3 exit's scenario: emotional contagion through a group (T), one tick a frame. Inputs: the range, then each
    # creature's position, rank, base susceptibility, state and intensity; outputs: each one's state and intensity.
    scripts = [(16.0, hatfield_line(0.5, 0, 1.0, (2, 0.02), 0.5), 40),
               (16.0, hatfield_line(0.9, 0, 1.0, (2, 0.02), 0.5), 40),
               (16.0, hatfield_line(0.1, 0, 1.0, (2, 0.02), 0.5), 40),
               (16.0, hatfield_line(0.2, 0, 0.4, (2, 0.9), 0.8), 20),
               (12.0, hatfield_line(0.5, 0, 1.0, (2, 0.1), 0.5), 20)]
    for _ in range(4):
        n = rng.int(5, 10)
        group = [(rng.uniform(0.0, 40.0), rng.unit(), rng.unit(), rng.int(0, 3), rng.unit()) for _ in range(n)]
        scripts.append((rng.uniform(8.0, 20.0), group, 25))
    for rng_, group, ticks in scripts:
        rr = R(rng_)
        grp = [(R(x), R(rk), R(b), st, R(i)) for x, rk, b, st, i in group]
        for _ in range(ticks):
            ins = [tok(rr)] + [t for x, rk, b, st, i in grp for t in (tok(x), tok(rk), tok(b), es(st), tok(i))]
            grp = hatfield_tick(cm, grp, rr)
            m.row("contagion::scenario::hatfield", "T", ins, [t for _, _, _, st, i in grp for t in (es(st), tok(i))])
    return m


# ── kin (M3 part 3) ──
#
# kin.rs read as text: Hamilton's rule compares the rounded product `relatedness * benefit` with the cost;
# inclusive_fitness is `direct + indirect * r.clamp(0, 1)`, rounded twice (Rust contracts nothing into a fused
# multiply-add); should_alarm_call clamps the survival reduction and the lethality, takes the cost and the benefit per
# member (0.8 of the reduction), scales it by the group size `as f32` and applies Hamilton's rule. The group size is a
# u32 held in an i64, saturated into u32's range (ADR 002 row 7). Relatedness is a unit struct: serde writes `null` and
# reads only `null`, and Debug writes its name; its eight coefficients are the constants module's rows. No D11 change.


class KinModel:
    """kin.rs at one precision tier."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def hamilton(self, r, b, c):
        return 1 if self.R(r * b) > c else 0

    def inclusive(self, d, i, r):
        return self.R(d + self.R(i * rclamp(r, 0.0, 1.0)))

    def alarm(self, r, n, sr, pl):
        R, L = self.R, self.L
        sr = rclamp(sr, 0.0, 1.0)
        cost = R(sr * rclamp(pl, 0.0, 1.0))
        per_member = R(sr * L("0.8"))
        total = R(per_member * R(float(sat_u32(n))))
        return self.hamilton(r, total, cost)


def kin_rows(T=T32):
    """kin.rs (M3 part 3), the f32 tier: hamiltons_rule (B) over relatedness, benefit and cost at their edges (NaN,
    ±inf, ±0, −1, the smallest subnormal, the eight coefficients) and near ties where the product rounds onto, below or
    above the cost; inclusive_fitness (B) over its three inputs' edges and draws; should_alarm_call (B) over group sizes
    0 to u32's maximum and past it (saturated), the clamped inputs' edges, draws and near ties; Relatedness's serde codec
    and Debug, a unit struct's `null` (A)."""
    m = g.Module(T.dir + "kin")
    rng = Rng(0x6B696E21)  # "kin!"
    km = KinModel(T)
    tok, R, L = T.tok, km.R, km.L
    if "pub struct Relatedness;" not in rs.module_src("kin"):
        raise SystemExit("gen: Relatedness is no longer a unit struct")

    def nb(x):
        return [T.next_down(x), x, T.next_up(x)]

    coef = [L(t) for t in ("1.0", "0.5", "0.25", "0.125", "0.0", "0.75")]
    rels = [R(x) for x in (NAN, -INF, -1.0, -0.0, F32_SUB, 2.0, INF)] + coef
    vals = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.01, 1.0, 2.5, 3.0, 10.0, 100.0, 1e30, INF)]

    def ham_row(r, b, c):
        m.row("kin::hamiltons_rule", "B", [tok(r), tok(b), tok(c)], [g.i(km.hamilton(r, b, c))])

    for i, r in enumerate(rels):
        for j, b in enumerate(vals):
            for c in vals[(i + j) % 3::3]:
                ham_row(r, b, c)
    for _ in range(150):
        r, b = R(rng.unit()), R(rng.uniform(0.0, 20.0))
        for c in nb(R(r * b)):
            ham_row(r, b, c)
    for r, b, c in ((0.5, 10.0, 3.0), (0.5, 10.0, 6.0), (0.0, 100.0, 0.01), (0.75, 4.0, 2.5), (0.5, 4.0, 2.5),
                    (0.125, 10.0, 3.0), (0.5, 10.0, 5.0), (0.5, 3.0, 1.0)):
        ham_row(R(r), R(b), R(c))

    def inc_row(d, i, r):
        m.row("kin::inclusive_fitness", "B", [tok(d), tok(i), tok(r)], [tok(km.inclusive(d, i, r))])

    for j, d in enumerate(vals):
        for k, i in enumerate(vals):
            for r in rels[(j + k) % 4::4]:
                inc_row(d, i, r)
    for _ in range(200):
        inc_row(R(rng.uniform(0.0, 20.0)), R(rng.uniform(0.0, 40.0)), R(rng.uniform(-0.2, 1.2)))
    for d, i, r in ((5.0, 8.0, 0.5), (5.0, 100.0, 0.0), (1e30, 1.0, 1.0), (-1e30, 1e30, 1.0)):
        inc_row(R(d), R(i), R(r))

    def alarm_row(r, n, sr, pl):
        m.row("kin::should_alarm_call", "B", [tok(r), g.i(n), tok(sr), tok(pl)], [g.i(km.alarm(r, n, sr, pl))])

    sizes = [0, 1, 2, 5, 8, 100, 1 << 24, (1 << 24) + 1, U32_MAX, -1, U32_MAX + 1, 1 << 40]
    srs = [R(x) for x in (NAN, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.3, 0.5, 1.0, 2.0, INF)]
    pls = [R(x) for x in (NAN, -1.0, 0.0, 0.5, 0.8, 1.0, 2.0, INF)]
    ars = [R(x) for x in (NAN, -1.0, 0.0, F32_SUB, 2.0, INF)] + coef
    for i, n in enumerate(sizes):
        for j, sr in enumerate(srs):
            for pl in pls[(i + j) % 4::4]:
                for r in ars[(i + 2 * j) % 4::4]:
                    alarm_row(r, n, sr, pl)
    for _ in range(300):
        alarm_row(R(rng.unit()), rng.int(0, 30), R(rng.unit()), R(rng.unit()))
    for _ in range(150):
        n, sr, pl = rng.int(1, 30), R(rng.unit()), R(rng.unit())
        cost = R(sr * pl)
        total = R(R(sr * L("0.8")) * R(float(n)))
        if total > 0.0:
            for r in nb(R(cost / total)):
                alarm_row(r, n, sr, pl)
    for r, n, sr, pl in ((0.5, 5, 0.1, 0.5), (0.0, 5, 0.3, 0.8), (0.5, 8, 0.3, 0.6)):
        alarm_row(R(r), n, R(sr), R(pl))

    # serde and Debug of the unit struct.
    m.row("kin::Relatedness::to_json", "A", [], [g.s("null")])
    m.row("kin::Relatedness::debug", "A", [], [g.s("Relatedness"), g.s("Relatedness")])
    docs = [b"null", b" null ", b"\tnull\n", b"nul", b"nulll", b"Null", b"NULL", b"{}", b"[]", b"0", b"false",
            b'"Relatedness"', b'{"Relatedness":null}', b"[null]", b"", b"null null", b"null,"]
    for doc in docs:
        try:
            ok = json_value(doc) is None
        except JsonRefused:
            ok = False
        m.row("kin::Relatedness::from_json", "A", [g.sb(doc)], [g.i(0) if ok else g.err("Deserialize")])

    # The M3 exit's scenario: Haldane's thresholds and Sherman's alarm calls (B).
    for r in coef:
        for c in (L("0.5"), 1.0, 2.0, L("2.5"), 3.0, 10.0):
            m.row("kin::scenario::haldane", "B", [tok(r), tok(c)], [g.i(haldane_threshold(km, r, c))])
    for r in coef:
        for sr in (L("0.1"), L("0.3"), L("0.5"), 1.0):
            for pl in (L("0.2"), L("0.5"), L("0.8"), 1.0):
                m.row("kin::scenario::alarm_threshold", "B", [tok(r), tok(sr), tok(pl)],
                      [g.i(alarm_threshold(km, r, sr, pl))])
    return m


# ── pack (M3 part 4) ──
#
# pack.rs read as text: hunt_success_probability's size factor is `1 − exp(−0.3 · n)` (the literal −0.3 is a negated
# 0.3; exp correctly rounded, MPFR), divided by the difficulty floored at 0 with Rust's NaN-dropping max plus 0.01, and
# clamped to [0, 0.95]; food_share is 1.2.0's closed form `(rank + 0.1) / ((n − 1)·0.5 + 0.1·n)`, 0 for an empty
# pack. Both pack sizes are u32s held in an i64, saturated into u32's range (ADR 002 row 7), and convert once (`as
# f32`). No D11 change.

HUNT_PHASES = ["Searching", "Stalking", "Chasing", "Encircling", "Attack", "Feeding"]


class PackModel:
    """pack.rs at one precision tier."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def hunt(self, n, d):
        R, L = self.R, self.L
        nf = R(float(sat_u32(n)))
        size_factor = R(L("1.0") - self.t.exp(R(-L("0.3") * nf)))
        den = R(rmax(d, 0.0) + L("0.01"))
        return rclamp(R(size_factor / den), 0.0, L("0.95"))

    def share(self, rank, n):
        R, L = self.R, self.L
        n = sat_u32(n)
        if n == 0:
            return 0.0
        nf = R(float(n))
        total_weight = R(R(R(nf - L("1.0")) * L("0.5")) + R(L("0.1") * nf))
        return R(R(rank + L("0.1")) / total_weight)


def pack_rows(T=T32):
    """pack.rs (M3 part 4), the f32 tier: hunt_success_probability (C, exp) over pack sizes 0 to u32's maximum and past
    it (saturated) and difficulties at their edges (NaN, ±inf, negative, ±0, the smallest subnormal), and draws;
    food_share (B) over ranks at their edges and the same sizes, every size 1 to 500 at the test's three ranks, and
    draws; HuntPhase's serde codec and Debug (A)."""
    m = g.Module(T.dir + "pack")
    rng = Rng(0x7061636B)  # "pack"
    pm = PackModel(T)
    tok, R, L = T.tok, pm.R, pm.L
    phases = enum_variants("pack", "HuntPhase")
    if phases != HUNT_PHASES:
        raise SystemExit(f"gen: HuntPhase's variants changed: {phases}")

    sizes = [0, 1, 2, 3, 5, 8, 10, 20, 50, 100, 1000, 10000, 1 << 24, (1 << 24) + 1, U32_MAX, -1, U32_MAX + 1, 1 << 40]
    diffs = [R(x) for x in (NAN, -INF, -1.0, -0.01, -0.0, 0.0, F32_SUB, 0.01, 0.1, 0.5, 1.0, 1.5, 2.0, 10.0, 1e30, INF)]
    for n in sizes:
        for d in diffs:
            m.row("pack::hunt_success_probability", "C", [g.i(n), tok(d)], [tok(pm.hunt(n, d))])
    for _ in range(300):
        n, d = rng.int(0, 40), R(rng.uniform(0.0, 3.0))
        m.row("pack::hunt_success_probability", "C", [g.i(n), tok(d)], [tok(pm.hunt(n, d))])
    for n, d in ((2, 1.0), (8, 1.0), (100, 0.1), (5, 0.5), (5, 2.0), (5, -0.01), (5, 0.0), (8, 1.5)):
        m.row("pack::hunt_success_probability", "C", [g.i(n), tok(R(d))], [tok(pm.hunt(n, R(d)))])

    ranks = [R(x) for x in (NAN, -INF, -1.0, -0.1, -0.0, 0.0, F32_SUB, 0.1, 0.3, 0.5, 0.8, 0.9, 1.0, 2.0, INF)]
    for r in ranks:
        for n in sizes:
            m.row("pack::food_share", "B", [tok(r), g.i(n)], [tok(pm.share(r, n))])
    for n in range(1, 501):
        for r in (0.0, L("0.3"), 1.0):
            m.row("pack::food_share", "B", [tok(r), g.i(n)], [tok(pm.share(r, n))])
    for _ in range(200):
        r, n = R(rng.unit()), rng.int(1, 100000)
        m.row("pack::food_share", "B", [tok(r), g.i(n)], [tok(pm.share(r, n))])

    for n in phases:
        m.row("pack::HuntPhase::to_json", "A", [g.e("HuntPhase", n)], [g.s(f'"{n}"')])
        m.row("pack::HuntPhase::debug", "A", [g.e("HuntPhase", n)], [g.s(n)])
    docs = [f'"{n}"'.encode() for n in phases] + [f'{{"{n}":null}}'.encode() for n in phases]
    docs += [b'"stalking"', b'"STALKING"', b"1", b'{"Attack":0}', b'{"Attack":null,"Feeding":null}', b"null",
             b'["Chasing"]', b' "Encircling" ', b'"Resting"', b'""']
    for doc in docs:
        try:
            k = serde_unit(json_value(doc), phases)
        except JsonRefused:
            k = None
        m.row("pack::HuntPhase::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if k is None else g.e("HuntPhase", phases[k])])
    return m


# ── swarm (M3 part 5) ──
#
# swarm.rs read as text: `evaporate` is `strength *= 1 − rate.clamp(0, 1)` (one product, rounded); `is_detectable` is
# `strength > 0.01`; path_selection_probability sums the pheromones left to right from the −0.0 seed of Rust's float
# `Sum` (P1), returns 0 for a total ≤ 0 (a NaN total passes that test) and else the path's share; quorum_reached is
# false for no voters and else `votes as f32 / total as f32 >= threshold`, both counts u32s held in an i64, saturated
# into u32's range (ADR 002 row 7). Pheromone's `[f32; 3]` position is a JSON array of exactly three numbers and a Debug
# list. No D11 change.

SWARM_BEHAVIORS = ["Foraging", "Nesting", "Swarming", "Defense", "Recruitment"]
PHEROMONE_TYPES = ["Food", "Alarm", "Trail", "Home"]
PH_FIELDS = ["position", "strength", "pheromone_type"]


class SwarmModel:
    """swarm.rs at one precision tier."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def evaporate(self, s, rate):
        return self.R(s * self.R(self.L("1.0") - rclamp(rate, 0.0, 1.0)))

    def detectable(self, s):
        return 1 if s > self.L("0.01") else 0

    def path(self, x, ps):
        total = -0.0
        for a in ps:
            total = self.R(total + a)
        if total <= 0.0:
            return 0.0
        return self.R(x / total)

    def quorum(self, v, t, th):
        v, t = sat_u32(v), sat_u32(t)
        if t == 0:
            return 0
        return 1 if self.R(self.R(float(v)) / self.R(float(t))) >= th else 0


def swarm_rows(T=T32):
    """swarm.rs (M3 part 5), the f32 tier: Pheromone's evaporate (B) over strengths and rates at their edges, and in
    sessions of repeated evaporation (T, frames of 20 steps, down to the subnormals and 0); is_detectable (A) at 0.01
    and its neighbours; path_selection_probability (B) over empty, single, tied, cancelling, absorbing, NaN and ±inf
    slices and draws; quorum_reached (B) over vote and voter counts to u32's maximum and past it (saturated) and
    thresholds at their edges, with near ties at the rounded share; the serde codecs and Debug of SwarmBehavior,
    PheromoneType and Pheromone (A)."""
    m = g.Module(T.dir + "swarm")
    rng = Rng(0x7377726D)  # "swrm"
    sm = SwarmModel(T)
    tok, R, L = T.tok, sm.R, sm.L
    behaviors = enum_variants("swarm", "SwarmBehavior")
    ptypes = enum_variants("swarm", "PheromoneType")
    if behaviors != SWARM_BEHAVIORS or ptypes != PHEROMONE_TYPES:
        raise SystemExit(f"gen: swarm's enums changed: {behaviors} {ptypes}")
    if rs.struct_names(rs.module_src("swarm"), "Pheromone") != PH_FIELDS:
        raise SystemExit("gen: Pheromone's fields changed")

    def nb(x):
        return [T.next_down(x), x, T.next_up(x)]

    def ph_toks(ph):
        x, y, z, st, k = ph
        return [tok(x), tok(y), tok(z), tok(st), g.e("PheromoneType", ptypes[k])]

    strengths = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.5, 0.7, 1.0, 2.0, INF)] + nb(L("0.01"))
    rates = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.05, 0.3, 0.5, 0.95, 1.0, 2.0, INF)]
    for i, st in enumerate(strengths):
        for rate in rates:
            ph = (R(float(i)), 0.0, -1.0, st, i % 4)
            m.row("swarm::Pheromone::evaporate", "B", ph_toks(ph) + [tok(rate)],
                  ph_toks(ph[:3] + (sm.evaporate(st, rate), ph[4])))
    for _ in range(150):
        st, rate = R(rng.uniform(0.0, 1.5)), R(rng.unit())
        ph = (R(rng.uniform(-50.0, 50.0)), R(rng.uniform(-50.0, 50.0)), R(rng.uniform(-50.0, 50.0)), st, rng.int(0, 3))
        m.row("swarm::Pheromone::evaporate", "B", ph_toks(ph) + [tok(rate)],
              ph_toks(ph[:3] + (sm.evaporate(st, rate), ph[4])))
    for st in strengths + [R(rng.unit()) for _ in range(10)]:
        ph = (1.0, 2.0, 3.0, st, 2)
        m.row("swarm::Pheromone::is_detectable", "A", ph_toks(ph), [g.i(sm.detectable(st))])

    # Sessions: a deposit evaporating step by step, frames of 20 steps (T).
    sess = [(1.0, [L("0.3")] * 20), (1.0, [L("0.05")] * 400), (1.0, [L("0.5")] * 200), (0.75, [L("0.95")] * 60),
            (1.0, [L("0.001")] * 200)]
    for _ in range(12):
        sess.append((R(rng.uniform(0.0, 1.0)), [R(rng.uniform(0.0, 0.6)) for _ in range(100)]))
    sess.append((1.0, [NAN, L("0.3"), -1.0, 2.0, INF, -INF, L("0.3")] + [L("0.2")] * 13))
    for k, (st, ops) in enumerate(sess):
        ph = (R(float(k)), R(0.5), R(-2.0), R(st), k % 4)
        for at in range(0, len(ops), 20):
            ins = ph_toks(ph)
            s2 = ph[3]
            for rate in ops[at:at + 20]:
                ins.append(tok(R(rate)))
                s2 = sm.evaporate(s2, R(rate))
            ph = ph[:3] + (s2, ph[4])
            m.row("swarm::Pheromone::session", "T", ins, ph_toks(ph))

    # path_selection_probability: input 0 is the path's pheromone, the rest the slice.
    slices = [[], [0.0], [-0.0], [1.0], [3.0, 7.0], [1.0, 2.0, 3.0, 4.0, 5.0], [1.0, 2.0, 5.0, 2.0], [2.0, 2.0],
              [-1.0, 1.0], [-1.0, 0.5], [-0.0, -0.0], [NAN, 1.0], [1.0, NAN], [INF, 1.0], [INF, -INF], [-INF],
              [F32_SUB], [16777216.0, 1.0, 1.0], [1.0, 1.0, 16777216.0], [1e30, 1.0, -1e30], [1e30, -1e30, 1.0],
              [3e38, 3e38], [0.1] * 10, [0.1] * 100]
    for n in (2, 3, 5, 8, 20, 100, 1000):
        slices.append([rng.uniform(0.0, 10.0) for _ in range(n)])
    paths = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1.0, 3.0, 5.0, 10.0, 1e30, INF)]
    for k, sl in enumerate(slices):
        sl = [R(x) for x in sl]
        for x in (paths if len(sl) <= 100 else paths[k % 2::2]):
            m.row("swarm::path_selection_probability", "B", [tok(x)] + [tok(a) for a in sl], [tok(sm.path(x, sl))])
    for _ in range(100):
        sl = [R(rng.uniform(0.0, 10.0)) for _ in range(rng.int(1, 8))]
        x = sl[rng.int(0, len(sl) - 1)]
        m.row("swarm::path_selection_probability", "B", [tok(x)] + [tok(a) for a in sl], [tok(sm.path(x, sl))])

    votes = [0, 1, 3, 4, 6, 7, 10, 1 << 24, (1 << 24) + 1, U32_MAX, -1, U32_MAX + 1]
    totals = [0, 1, 3, 10, (1 << 24) + 1, U32_MAX, -1, 1 << 40]
    ths = [R(x) for x in (NAN, -INF, -1.0, 0.0, F32_SUB, 0.3, 0.5, 0.6, 1.0, 1.5, INF)]

    def quorum_row(v, t, th):
        m.row("swarm::quorum_reached", "B", [g.i(v), g.i(t), tok(th)], [g.i(sm.quorum(v, t, th))])

    for v in votes:
        for t in totals:
            for th in ths:
                quorum_row(v, t, th)
    for _ in range(150):
        t = rng.int(1, 1000)
        v = rng.int(0, t)
        for th in nb(R(R(float(v)) / R(float(t)))):
            quorum_row(v, t, th)
    for v, t, th in ((7, 10, 0.6), (4, 10, 0.6), (0, 0, 0.5), (3, 10, 0.5), (6, 10, 0.5), (6, 10, 0.6)):
        quorum_row(v, t, R(th))

    # serde and Debug.
    for name, values in (("SwarmBehavior", behaviors), ("PheromoneType", ptypes)):
        for n in values:
            m.row(f"swarm::{name}::to_json", "A", [g.e(name, n)], [g.s(f'"{n}"')])
            m.row(f"swarm::{name}::debug", "A", [g.e(name, n)], [g.s(n)])
        docs = [f'"{n}"'.encode() for n in values] + [f'{{"{n}":null}}'.encode() for n in values]
        docs += [f'"{values[0].lower()}"'.encode(), b"0", f'{{"{values[1]}":0}}'.encode(), b"null",
                 f'["{values[2]}"]'.encode(), f' "{values[-1]}" '.encode(), b'"Unknown"', b'""']
        for doc in docs:
            try:
                k = serde_unit(json_value(doc), values)
            except JsonRefused:
                k = None
            m.row(f"swarm::{name}::from_json", "A", [g.sb(doc)],
                  [g.err("Deserialize") if k is None else g.e(name, values[k])])

    def ph_doc(ph):
        x, y, z, st, k = ph
        pos = ",".join(rs.json_float(a, T.width) for a in (x, y, z))
        return f'{{"position":[{pos}],"strength":{rs.json_float(st, T.width)},"pheromone_type":"{ptypes[k]}"}}'

    def ph_value(ph):
        x, y, z, st, k = ph
        return ("struct", "Pheromone", [("position", ("list", [(T.ty, a) for a in (x, y, z)])),
                                        ("strength", (T.ty, st)), ("pheromone_type", ("unit", ptypes[k]))])

    seen = [(1.0, 2.0, 3.0, 0.75, 0), (0.0, 0.0, 0.0, 1.0, 2), (-0.0, NAN, INF, -1.0, 1), (0.1, 1e-7, 3e38, F32_SUB, 3)]
    seen += [(rng.uniform(-100.0, 100.0), rng.uniform(-100.0, 100.0), rng.uniform(-100.0, 100.0), rng.unit(),
              rng.int(0, 3)) for _ in range(16)]
    seen = [(R(x), R(y), R(z), R(st), k) for x, y, z, st, k in seen]
    docs = []
    for ph in seen:
        doc = ph_doc(ph)
        m.row("swarm::Pheromone::to_json", "A", ph_toks(ph), [g.s(doc)])
        v = ph_value(ph)
        m.row("swarm::Pheromone::debug", "A", ph_toks(ph), [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(a == a and not math.isinf(a) for a in ph[:4]):
            docs.append(doc.encode())
    docs += [b'{"pheromone_type":"Home","strength":0.5,"position":[1,2,3]}', b'[[1,2,3],0.25,"Alarm"]',
             b'{"position":[1,2],"strength":0.5,"pheromone_type":"Food"}',
             b'{"position":[1,2,3,4],"strength":0.5,"pheromone_type":"Food"}',
             b'{"position":{"x":1},"strength":0.5,"pheromone_type":"Food"}',
             b'{"position":[1,2,3],"strength":0.5,"pheromone_type":"food"}',
             b'{"position":[1,2,3],"strength":null,"pheromone_type":"Food"}',
             b'{"position":[1,null,3],"strength":0.5,"pheromone_type":"Food"}',
             b'{"position":[1,2,3],"strength":5,"pheromone_type":{"Trail":null}}',
             b'{"position":[1e39,-1e39,0],"strength":-2.5,"pheromone_type":"Trail"}',
             b'{"position":[1,2,3],"strength":1e400,"pheromone_type":"Trail"}',
             b'{"position":[1,2,3],"strength":0.5}', b'{"position":[1,2,3],"strength":0.5,"pheromone_type":"Food","x":1}',
             b"{}", b"null", b'"Food"', b' { "position" : [ 0.5 , -0.5 , 0 ] , "strength" : 1 , "pheromone_type" : "Home" } ']
    for doc in docs:
        try:
            nodes = serde_struct(json_value(doc), PH_FIELDS)
        except JsonRefused:
            nodes = None
        out = None
        if nodes is not None:
            pos = nodes[0]
            xs = [json_node_float(a, T.width) for a in pos] if isinstance(pos, list) and len(pos) == 3 else None
            st = json_node_float(nodes[1], T.width)
            k = serde_unit(nodes[2], ptypes)
            if xs is not None and None not in xs and st is not None and k is not None:
                out = ph_toks((xs[0], xs[1], xs[2], st, k))
        m.row("swarm::Pheromone::from_json", "A", [g.sb(doc)], out or [g.err("Deserialize")])

    # The M3 exit's scenarios: the double bridge (T, frames of 10 ticks; inputs the deposit, the two lengths, the
    # evaporation rate and the two trails; outputs the trails and the last tick's share) and the quorum's decision
    # tick (B).
    bridges = [(10.0, 1.0, 2.0, 0.1, 1.0, 1.0, 100), (10.0, 1.0, 1.0, 0.1, 1.0, 1.0, 100),
               (10.0, 1.0, 2.0, 0.01, 1.0, 20.0, 200), (10.0, 1.0, 2.0, 0.1, 1.0, 20.0, 200),
               (10.0, 1.0, 2.0, 0.3, 1.0, 20.0, 200), (10.0, 2.0, 1.0, 0.1, 1.0, 1.0, 100)]
    for _ in range(3):
        bridges.append((rng.uniform(1.0, 20.0), rng.uniform(0.5, 3.0), rng.uniform(0.5, 3.0), rng.uniform(0.0, 0.5),
                        rng.uniform(0.1, 5.0), rng.uniform(0.1, 5.0), 100))
    for q, ls, ll, rate, s0, l0, ticks in bridges:
        q, ls, ll, rate = R(q), R(ls), R(ll), R(rate)
        st = (R(s0), R(l0))
        for _ in range(0, ticks, 10):
            ins = [tok(q), tok(ls), tok(ll), tok(rate), tok(st[0]), tok(st[1])]
            for _ in range(10):
                s1, l1, share = bridge_tick(sm, st, q, ls, ll, rate)
                st = (s1, l1)
            m.row("swarm::scenario::double_bridge", "T", ins, [tok(st[0]), tok(st[1]), tok(share)])
    for total in (10, 100, 500):
        for start in (1, 2, 10):
            for a, b in ((1, 4), (1, 2), (1, 10)):
                for th in [R(x) for x in (NAN, 0.0, 0.02, 0.1, 0.2, 0.3, 0.5, 0.8, 1.0, 1.5)]:
                    m.row("swarm::scenario::quorum", "B", [g.i(total), g.i(start), g.i(a), g.i(b), tok(th)],
                          [g.i(quorum_time(sm, total, start, a, b, th))])
    return m


# ── territory (M3 part 6) ──
#
# territory.rs read as text: `decay` is `(strength − rate).max(0.0)` with Rust's NaN-dropping max (a NaN strength or
# rate decays to 0); `is_active` is `strength > 0.05`; territorial_response is `own.max(0) / (intruder.max(0) + 0.01)`
# times the aggression. TerritoryMark's `[f32; 3]` position is serde's three-number array, and its owner id a u64,
# held in the port as its 64-bit word (a value at or past 2^63 is a negative word) and written unsigned. No D11 change
# here: ADR 002 row 8 makes soorat's TerritoryRegion's owner a u64 like this one at M6.

TM_FIELDS = ["position", "strength", "owner_id"]


class TerritoryModel:
    """territory.rs at one precision tier. A mark is (x, y, z, strength, owner word)."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def decay(self, s, rate):
        return rmax(self.R(s - rate), 0.0)

    def active(self, s):
        return 1 if s > self.L("0.05") else 0

    def response(self, own, intruder, aggression):
        R, L = self.R, self.L
        dominance = R(rmax(own, 0.0) / R(rmax(intruder, 0.0) + L("0.01")))
        return R(dominance * aggression)


def u64_word(n):
    """A u64's value as the port's i64 word."""
    return n - (1 << 64) if n >= 1 << 63 else n


def territory_rows(T=T32):
    """territory.rs (M3 part 6), the f32 tier: TerritoryMark's decay (B) over strengths and rates at their edges and in
    sessions of repeated decay (T); is_active (A) at 0.05 and its neighbours; territorial_response (B) over the three
    inputs' edges (NaN, ±inf, negative, ±0, the smallest subnormal) and draws; TerritoryMark's serde codec and Debug,
    its owner id over u64's whole range (A)."""
    m = g.Module(T.dir + "territory")
    rng = Rng(0x74657272)  # "terr"
    tm = TerritoryModel(T)
    tok, R, L = T.tok, tm.R, tm.L
    if rs.struct_names(rs.module_src("territory"), "TerritoryMark") != TM_FIELDS:
        raise SystemExit("gen: TerritoryMark's fields changed")

    def nb(x):
        return [T.next_down(x), x, T.next_up(x)]

    def mk_toks(mk):
        x, y, z, st, owner = mk
        return [tok(x), tok(y), tok(z), tok(st), g.i(owner)]

    owners = [0, 1, 42, (1 << 63) - 1, u64_word(1 << 63), u64_word((1 << 64) - 1)]
    strengths = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.3, 0.5, 0.7, 1.0, 2.0, INF)] + nb(L("0.05"))
    rates = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.05, 0.3, 0.5, 0.96, 1.0, 2.0, INF)]
    for i, st in enumerate(strengths):
        for rate in rates:
            mk = (R(float(i)), 0.0, -1.0, st, owners[i % len(owners)])
            m.row("territory::TerritoryMark::decay", "B", mk_toks(mk) + [tok(rate)],
                  mk_toks(mk[:3] + (tm.decay(st, rate), mk[4])))
    for _ in range(150):
        st, rate = R(rng.uniform(0.0, 1.2)), R(rng.uniform(0.0, 0.5))
        mk = (R(rng.uniform(-50.0, 50.0)), R(rng.uniform(-50.0, 50.0)), R(rng.uniform(-50.0, 50.0)), st, rng.int(0, 999))
        m.row("territory::TerritoryMark::decay", "B", mk_toks(mk) + [tok(rate)],
              mk_toks(mk[:3] + (tm.decay(st, rate), mk[4])))
    for st in strengths + [R(rng.unit()) for _ in range(10)]:
        mk = (1.0, 2.0, 3.0, st, 7)
        m.row("territory::TerritoryMark::is_active", "A", mk_toks(mk), [g.i(tm.active(st))])

    # Sessions: a mark decaying tick by tick, frames of 20 steps (T).
    sess = [(1.0, [L("0.05")] * 40), (1.0, [L("0.3")] * 20), (L("0.1"), [L("0.5")] * 20), (1.0, [L("0.001")] * 1200),
            (1.0, [L("0.96")] * 20)]
    for _ in range(10):
        sess.append((R(rng.uniform(0.0, 1.0)), [R(rng.uniform(0.0, 0.1)) for _ in range(60)]))
    sess.append((1.0, [L("0.1"), NAN, L("0.2"), -1.0, INF, -INF, L("0.05")] + [L("0.01")] * 13))
    for k, (st, ops) in enumerate(sess):
        mk = (R(10.0), 0.0, R(10.0), R(st), owners[k % len(owners)])
        for at in range(0, len(ops), 20):
            ins = mk_toks(mk)
            s2 = mk[3]
            for rate in ops[at:at + 20]:
                ins.append(tok(R(rate)))
                s2 = tm.decay(s2, R(rate))
            mk = mk[:3] + (s2, mk[4])
            m.row("territory::TerritoryMark::session", "T", ins, mk_toks(mk))

    owns = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.3, 0.5, 0.8, 1.0, 2.0, INF)]
    intrs = [R(x) for x in (NAN, -INF, -1.0, -0.01, -0.0, 0.0, F32_SUB, 0.3, 0.5, 1.0, 2.0, INF)]
    aggs = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, 0.7, 0.8, 1.0, 2.0, INF)]

    def resp_row(a, b, c):
        m.row("territory::territorial_response", "B", [tok(a), tok(b), tok(c)], [tok(tm.response(a, b, c))])

    for i, a in enumerate(owns):
        for j, b in enumerate(intrs):
            for c in aggs[(i + j) % 2::2]:
                resp_row(a, b, c)
    for _ in range(300):
        resp_row(R(rng.uniform(0.0, 1.5)), R(rng.uniform(0.0, 1.5)), R(rng.unit()))
    for a, b, c in ((1.0, 0.5, 0.8), (0.5, 1.0, 0.8), (1.0, 0.3, 0.8), (0.3, 1.0, 0.8), (0.8, 0.5, 0.7)):
        resp_row(R(a), R(b), R(c))

    # serde and Debug.
    def mk_doc(mk):
        x, y, z, st, owner = mk
        pos = ",".join(rs.json_float(a, T.width) for a in (x, y, z))
        return f'{{"position":[{pos}],"strength":{rs.json_float(st, T.width)},"owner_id":{owner % (1 << 64)}}}'

    def mk_value(mk):
        x, y, z, st, owner = mk
        return ("struct", "TerritoryMark", [("position", ("list", [(T.ty, a) for a in (x, y, z)])),
                                            ("strength", (T.ty, st)), ("owner_id", ("int", owner % (1 << 64)))])

    seen = [(1.0, 2.0, 3.0, 0.8, 42), (10.0, 0.0, 10.0, 1.0, 1), (-0.0, NAN, INF, -1.0, 0), (0.1, 1e-7, 3e38, F32_SUB, 7)]
    seen += [(x, 0.5, -0.5, 0.25, w) for x, w in zip((1.0, 2.0, 3.0, 4.0), owners[2:])]
    seen += [(rng.uniform(-100.0, 100.0), rng.uniform(-100.0, 100.0), rng.uniform(-100.0, 100.0), rng.unit(),
              rng.int(0, 1 << 40)) for _ in range(12)]
    seen = [(R(x), R(y), R(z), R(st), w) for x, y, z, st, w in seen]
    docs = []
    for mk in seen:
        doc = mk_doc(mk)
        m.row("territory::TerritoryMark::to_json", "A", mk_toks(mk), [g.s(doc)])
        v = mk_value(mk)
        m.row("territory::TerritoryMark::debug", "A", mk_toks(mk), [g.s(rs.debug_render(v, False)),
                                                                    g.s(rs.debug_render(v, True))])
        if all(a == a and not math.isinf(a) for a in mk[:4]):
            docs.append(doc.encode())
    docs += [b'{"owner_id":5,"strength":0.5,"position":[1,2,3]}', b"[[1,2,3],0.25,9]",
             b'{"position":[1,2],"strength":0.5,"owner_id":1}', b'{"position":[1,2,3,4],"strength":0.5,"owner_id":1}',
             b'{"position":[1,2,3],"strength":0.5,"owner_id":1.0}', b'{"position":[1,2,3],"strength":0.5,"owner_id":-1}',
             b'{"position":[1,2,3],"strength":0.5,"owner_id":-0}',
             b'{"position":[1,2,3],"strength":0.5,"owner_id":18446744073709551615}',
             b'{"position":[1,2,3],"strength":0.5,"owner_id":18446744073709551616}',
             b'{"position":[1,2,3],"strength":0.5,"owner_id":9223372036854775808}',
             b'{"position":[1,2,3],"strength":0.5,"owner_id":"1"}', b'{"position":[1,2,3],"strength":null,"owner_id":1}',
             b'{"position":[1e39,-1e39,0],"strength":-2.5,"owner_id":3}', b'{"position":[1,2,3],"strength":0.5}',
             b'{"position":[1,2,3],"strength":0.5,"owner_id":1,"x":[{}]}', b"{}", b"null",
             b' { "position" : [ 0.5 , -0.5 , 0 ] , "strength" : 1 , "owner_id" : 0 } ']
    for doc in docs:
        try:
            nodes = serde_struct(json_value(doc), TM_FIELDS)
        except JsonRefused:
            nodes = None
        out = None
        if nodes is not None:
            pos = nodes[0]
            xs = [json_node_float(a, T.width) for a in pos] if isinstance(pos, list) and len(pos) == 3 else None
            st = json_node_float(nodes[1], T.width)
            owner = json_node_uint(nodes[2], 64)
            if xs is not None and None not in xs and st is not None and owner is not None:
                out = mk_toks((xs[0], xs[1], xs[2], st, u64_word(owner)))
        m.row("territory::TerritoryMark::from_json", "A", [g.sb(doc)], out or [g.err("Deserialize")])
    return m


# ── signals (M3 part 7) ──
#
# signals.rs read as text: Signal::new clamps the intensity with Rust's clamp (a NaN passes through) and sets honesty
# from its literal (generated, src/signals_data.cyr); signal_range is the modality's factor (read from the spec's match
# arms) times the clamped intensity; signal_cost is `i · i · (0.3 + h · 0.7)`; detection_probability is 0 at or past
# the range or for a range ≤ 0, else the sigmoid `1 / (1 + exp(−6 · (snr − 0.5)))` of the signal-to-noise ratio
# (the −6 a negated literal; exp correctly rounded, MPFR), clamped; receiver_response is `h · (0.4 + f · 0.6) · m`,
# clamped. One D11 change (ADR 002 row 11): Signal's reader clamps intensity and honesty to [0, 1].

SIGNAL_MODALITIES = ["Acoustic", "Visual", "Chemical", "Tactile", "Vibrational", "Electric"]
SIGNAL_FUNCTIONS = ["Alarm", "MatingCall", "TerritorialDisplay", "Begging", "Contact", "Submission", "Threat", "FoodCall"]
SIG_FIELDS = ["modality", "function", "intensity", "honesty"]


def signals_spec():
    """{modality: factor text} from signal_range's match, checked against SignalModality's variants."""
    body = rs.fn_body(rs.module_src("signals"), "signal_range")
    arms = dict(re.findall(r"SignalModality::(\w+)\s*=>\s*(\d[\d.]*)", body))
    if sorted(arms) != sorted(SIGNAL_MODALITIES):
        raise SystemExit(f"gen: signal_range's match changed: {arms}")
    return arms


class SignalsModel:
    """signals.rs at one precision tier. A signal is (modality, function, intensity, honesty)."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width
        self.factors = signals_spec()

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def new(self, mo, fu, i):
        lits = dict(ctor_literals("signals", "Signal", "new"))
        return (mo, fu, rclamp(i, 0.0, 1.0), self.L(lits["honesty"]))

    def range(self, mo, i):
        return self.R(self.L(self.factors[SIGNAL_MODALITIES[mo]]) * rclamp(i, 0.0, 1.0))

    def cost(self, i, h):
        R, L = self.R, self.L
        i, h = rclamp(i, 0.0, 1.0), rclamp(h, 0.0, 1.0)
        return R(R(i * i) * R(L("0.3") + R(h * L("0.7"))))

    def detection(self, si, d, mx, noise):
        R, L = self.R, self.L
        if d >= mx or mx <= 0.0:
            return 0.0
        si, noise = rclamp(si, 0.0, 1.0), rclamp(noise, 0.0, 1.0)
        nd = R(d / mx)
        attenuation = R(R(L("1.0") - nd) * R(L("1.0") - nd))
        snr = R(R(si * attenuation) / R(noise + L("0.01")))
        e = self.t.exp(R(-L("6.0") * R(snr - L("0.5"))))
        return rclamp(R(L("1.0") / R(L("1.0") + e)), 0.0, 1.0)

    def response(self, h, f, m):
        R, L = self.R, self.L
        h, f, m = (rclamp(x, 0.0, 1.0) for x in (h, f, m))
        trust = R(h * R(L("0.4") + R(f * L("0.6"))))
        return rclamp(R(trust * m), 0.0, 1.0)


def signals_rows(T=T32):
    """signals.rs (M3 part 7), the f32 tier: Signal::new (A) over every modality and function at intensity edges;
    signal_range and signal_cost (B) over their inputs' edges (NaN, ±inf, ±0, past [0, 1]) and draws;
    detection_probability (C, exp) over distances and ranges at their edges, intensity and noise pairs, the sigmoid's
    middle (snr near 0.5) and draws; receiver_response (B); the serde codecs and Debug of SignalModality,
    SignalFunction and Signal, the reader clamping (A, ADR 002 row 11)."""
    m = g.Module(T.dir + "signals")
    rng = Rng(0x7369676E)  # "sign"
    sm = SignalsModel(T)
    tok, R, L = T.tok, sm.R, sm.L
    mods = enum_variants("signals", "SignalModality")
    funs = enum_variants("signals", "SignalFunction")
    if mods != SIGNAL_MODALITIES or funs != SIGNAL_FUNCTIONS:
        raise SystemExit(f"gen: signals' enums changed: {mods} {funs}")
    if rs.struct_names(rs.module_src("signals"), "Signal") != SIG_FIELDS:
        raise SystemExit("gen: Signal's fields changed")

    def sig_toks(sg):
        mo, fu, i, h = sg
        return [g.e("SignalModality", mods[mo]), g.e("SignalFunction", funs[fu]), tok(i), tok(h)]

    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.2, 0.5, 0.7, 0.8, 0.9, 1.0, 2.0, INF)]
    for mo in range(len(mods)):
        for fu in range(len(funs)):
            for i in unit[(mo + fu) % 2::2]:
                m.row("signals::Signal::new", "A", [g.e("SignalModality", mods[mo]), g.e("SignalFunction", funs[fu]),
                                                    tok(i)], sig_toks(sm.new(mo, fu, i)))
    for mo in range(len(mods)):
        for i in unit + [T.next_down(1.0), R(rng.unit()), R(rng.unit())]:
            m.row("signals::signal_range", "B", [g.e("SignalModality", mods[mo]), tok(i)], [tok(sm.range(mo, i))])
    for i in unit:
        for h in unit:
            m.row("signals::signal_cost", "B", [tok(i), tok(h)], [tok(sm.cost(i, h))])
    for _ in range(100):
        i, h = R(rng.unit()), R(rng.unit())
        m.row("signals::signal_cost", "B", [tok(i), tok(h)], [tok(sm.cost(i, h))])

    sis = [R(x) for x in (NAN, -1.0, -0.0, 0.0, 0.5, 0.7, 0.8, 1.0, 2.0, INF)]
    noises = [R(x) for x in (NAN, -1.0, 0.0, 0.05, 0.1, 0.2, 0.8, 1.0, 2.0, INF)]
    dists = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, 5.0, 30.0, 90.0, 100.0, 101.0, INF)]
    ranges = [R(x) for x in (NAN, -1.0, -0.0, 0.0, F32_SUB, 1.0, 100.0, 1e30, INF)]
    pairs = [(sis[i], noises[(i * 3 + k) % len(noises)]) for i in range(len(sis)) for k in range(2)]

    def det_row(si, d, mx, noise):
        m.row("signals::detection_probability", "C", [tok(si), tok(d), tok(mx), tok(noise)],
              [tok(sm.detection(si, d, mx, noise))])

    for d in dists:
        for mx in ranges:
            for si, noise in pairs:
                det_row(si, d, mx, noise)
    for mx in (R(1.0), R(100.0)):
        for d in T.nb(mx) + T.nb(R(mx * 0.5)):
            det_row(R(0.8), d, mx, R(0.1))
    for _ in range(200):
        noise = R(rng.uniform(0.0, 0.5))
        si = R(R(0.5) * R(noise + L("0.01")) * R(rng.uniform(0.8, 1.2)))
        det_row(si, R(0.0), R(100.0), noise)
    for _ in range(300):
        det_row(R(rng.unit()), R(rng.uniform(0.0, 110.0)), R(rng.uniform(1.0, 120.0)), R(rng.unit()))
    for si, d, mx, noise in ((0.8, 5.0, 100.0, 0.1), (0.8, 90.0, 100.0, 0.1), (0.8, 80.0, 100.0, 0.1),
                             (0.5, 30.0, 100.0, 0.05), (0.5, 30.0, 100.0, 0.8), (1.0, 101.0, 100.0, 0.0),
                             (0.7, 30.0, 100.0, 0.2)):
        det_row(R(si), R(d), R(mx), R(noise))

    def resp_row(h, f, mt):
        m.row("signals::receiver_response", "B", [tok(h), tok(f), tok(mt)], [tok(sm.response(h, f, mt))])

    for a, h in enumerate(unit):
        for b, f in enumerate(unit):
            for mt in unit[(a + b) % 4::4]:
                resp_row(h, f, mt)
    for _ in range(200):
        resp_row(R(rng.unit()), R(rng.unit()), R(rng.unit()))
    for h, f, mt in ((0.9, 0.8, 0.9), (0.2, 0.1, 0.8), (0.9, 0.9, 0.1), (1.0, 0.9, 0.8), (0.2, 0.0, 0.8)):
        resp_row(R(h), R(f), R(mt))

    # serde and Debug.
    for name, values in (("SignalModality", mods), ("SignalFunction", funs)):
        for n in values:
            m.row(f"signals::{name}::to_json", "A", [g.e(name, n)], [g.s(f'"{n}"')])
            m.row(f"signals::{name}::debug", "A", [g.e(name, n)], [g.s(n)])
        docs = [f'"{n}"'.encode() for n in values] + [f'{{"{n}":null}}'.encode() for n in values]
        docs += [f'"{values[0].lower()}"'.encode(), b"0", f'{{"{values[1]}":0}}'.encode(), b"null",
                 f'["{values[2]}"]'.encode(), f' "{values[-1]}" '.encode(), b'"Unknown"', b'""']
        for doc in docs:
            try:
                k = serde_unit(json_value(doc), values)
            except JsonRefused:
                k = None
            m.row(f"signals::{name}::from_json", "A", [g.sb(doc)],
                  [g.err("Deserialize") if k is None else g.e(name, values[k])])

    def sig_doc(sg):
        mo, fu, i, h = sg
        return (f'{{"modality":"{mods[mo]}","function":"{funs[fu]}","intensity":{rs.json_float(i, T.width)},'
                f'"honesty":{rs.json_float(h, T.width)}}}')

    def sig_value(sg):
        mo, fu, i, h = sg
        return ("struct", "Signal", [("modality", ("unit", mods[mo])), ("function", ("unit", funs[fu])),
                                     ("intensity", (T.ty, i)), ("honesty", (T.ty, h))])

    seen = [sm.new(0, 0, L("0.9")), sm.new(3, 4, L("0.7")), (1, 5, L("0.8"), L("0.1")), (2, 7, NAN, -1.0),
            (4, 6, INF, F32_SUB), (5, 3, -0.0, 2.0)]
    seen += [(rng.int(0, 5), rng.int(0, 7), R(rng.unit()), R(rng.unit())) for _ in range(14)]
    docs = []
    for sg in seen:
        doc = sig_doc(sg)
        m.row("signals::Signal::to_json", "A", sig_toks(sg), [g.s(doc)])
        v = sig_value(sg)
        m.row("signals::Signal::debug", "A", sig_toks(sg), [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(a == a and not math.isinf(a) for a in sg[2:]):
            docs.append(doc.encode())
    docs += [b'{"honesty":1,"intensity":0.5,"function":"Threat","modality":"Visual"}', b'["Chemical","Begging",0.25,0.75]',
             b'{"modality":"Acoustic","function":"Alarm","intensity":1.5,"honesty":-0.5}',
             b'{"modality":"Acoustic","function":"Alarm","intensity":-0,"honesty":-0.0}',
             b'{"modality":"Acoustic","function":"Alarm","intensity":1e39,"honesty":-1e39}',
             b'{"modality":"Acoustic","function":"Alarm","intensity":1e400,"honesty":1}',
             b'{"modality":"Acoustic","function":"Alarm","intensity":1.0000000596046448,"honesty":1}',
             b'{"modality":"acoustic","function":"Alarm","intensity":0.5,"honesty":1}',
             b'{"modality":"Acoustic","function":"Warning","intensity":0.5,"honesty":1}',
             b'{"modality":"Acoustic","function":"Alarm","intensity":null,"honesty":1}',
             b'{"modality":"Acoustic","function":"Alarm","intensity":0.5}',
             b'{"modality":{"Electric":null},"function":{"FoodCall":null},"intensity":0.5,"honesty":0.5,"x":[1]}',
             b"{}", b"null", b'"Alarm"']
    for doc in docs:
        try:
            nodes = serde_struct(json_value(doc), SIG_FIELDS)
        except JsonRefused:
            nodes = None
        out = None
        if nodes is not None:
            mo = serde_unit(nodes[0], mods)
            fu = serde_unit(nodes[1], funs)
            i = json_node_float(nodes[2], T.width)
            h = json_node_float(nodes[3], T.width)
            if None not in (mo, fu, i, h):
                out = sig_toks((mo, fu, rclamp(i, 0.0, 1.0), rclamp(h, 0.0, 1.0)))
        m.row("signals::Signal::from_json", "A", [g.sb(doc)], out or [g.err("Deserialize")])
    return m


def nb32(x):
    """x and its binary32 neighbours."""
    return [T32.next_down(x), x, T32.next_up(x)]


# ── foraging (M4 part 1) ──
#
# foraging.rs read as text: PreyItem's profitability is `energy / handling_time`, 0 for a handling time ≤ 0 (a NaN
# passes that test); should_pursue is `profitability > rate`; should_leave_patch is `current <= average`;
# giving_up_density is `quality · cost / (1 + cost)` with the risk and metabolic cost clamped and summed;
# vigilance_fraction is `(risk·0.8) · (1 − hunger·0.6) · (1 / sqrt(n))`, clamped, its group size a u32 held in an i64,
# saturated into u32's range (ADR 002 row 7) and floored at 1 (`max(1)`), the square root correctly rounded. No D11
# change.

PREY_FIELDS = ["energy", "handling_time"]


class ForagingModel:
    """foraging.rs at one precision tier. A prey item is (energy, handling_time)."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def profitability(self, e, h):
        if h <= 0.0:
            return 0.0
        return self.R(e / h)

    def pursue(self, e, h, rate):
        return 1 if self.profitability(e, h) > rate else 0

    def leave(self, cur, avg):
        return 1 if cur <= avg else 0

    def gud(self, risk, cost, q):
        R, L = self.R, self.L
        c = R(rclamp(risk, 0.0, 1.0) + rclamp(cost, 0.0, 1.0))
        return R(R(q * c) / R(L("1.0") + c))

    def vigilance(self, risk, hunger, n):
        R, L = self.R, self.L
        risk, hunger = rclamp(risk, 0.0, 1.0), rclamp(hunger, 0.0, 1.0)
        n = max(sat_u32(n), 1)
        base = R(risk * L("0.8"))
        suppression = R(L("1.0") - R(hunger * L("0.6")))
        dilution = R(L("1.0") / R(math.sqrt(R(float(n)))))
        return rclamp(R(R(base * suppression) * dilution), 0.0, 1.0)


def foraging_rows(T=T32):
    """foraging.rs (M4 part 1), the f32 tier: PreyItem's profitability (B) over energies and handling times at their
    edges (NaN, ±inf, ±0, the smallest subnormal); should_pursue (B) with near ties at the profitability;
    should_leave_patch (A); giving_up_density (B) over its inputs' edges; vigilance_fraction (B, the correctly rounded
    sqrt) over group sizes 0 to u32's maximum and past it (saturated, floored at 1); PreyItem's serde codec and Debug
    (A)."""
    m = g.Module(T.dir + "foraging")
    rng = Rng(0x666F7261)  # "fora"
    fm = ForagingModel(T)
    tok, R, L = T.tok, fm.R, fm.L
    if rs.struct_names(rs.module_src("foraging"), "PreyItem") != PREY_FIELDS:
        raise SystemExit("gen: PreyItem's fields changed")

    def nb(x):
        return [T.next_down(x), x, T.next_up(x)]

    vals = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.5, 1.0, 2.0, 4.0, 5.0, 10.0, 120.0, 1e30, INF)]
    for e in vals:
        for h in vals:
            m.row("foraging::PreyItem::profitability", "B", [tok(e), tok(h)], [tok(fm.profitability(e, h))])
    for _ in range(100):
        e, h = R(rng.uniform(0.0, 200.0)), R(rng.uniform(0.0, 10.0))
        m.row("foraging::PreyItem::profitability", "B", [tok(e), tok(h)], [tok(fm.profitability(e, h))])

    def pursue_row(e, h, rate):
        m.row("foraging::should_pursue", "B", [tok(e), tok(h), tok(rate)], [g.i(fm.pursue(e, h, rate))])

    rates = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.2, 2.5, 5.0, 10.0, 25.0, INF)]
    for i, e in enumerate(vals):
        for j, h in enumerate(vals):
            for rate in rates[(i + j) % 3::3]:
                pursue_row(e, h, rate)
    for _ in range(150):
        e, h = R(rng.uniform(0.0, 200.0)), R(rng.uniform(0.1, 10.0))
        for rate in nb(fm.profitability(e, h)):
            pursue_row(e, h, rate)
    for e, h, rate in ((10.0, 1.0, 5.0), (1.0, 5.0, 5.0), (120.0, 4.0, 25.0), (5.0, 0.0, -1.0)):
        pursue_row(R(e), R(h), R(rate))

    pr = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.5, 1.0, 2.0, INF)] + nb(1.0)
    for a in pr:
        for b in pr:
            m.row("foraging::should_leave_patch", "A", [tok(a), tok(b)], [g.i(fm.leave(a, b))])

    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.2, 0.5, 0.8, 1.0, 2.0, INF)]
    quals = [R(x) for x in (NAN, -INF, -10.0, -0.0, 0.0, 1.0, 10.0, 1e30, INF)]
    for i, risk in enumerate(unit):
        for j, cost in enumerate(unit):
            for q in quals[(i + j) % 3::3]:
                m.row("foraging::giving_up_density", "B", [tok(risk), tok(cost), tok(q)], [tok(fm.gud(risk, cost, q))])
    for _ in range(200):
        risk, cost, q = R(rng.unit()), R(rng.unit()), R(rng.uniform(0.0, 20.0))
        m.row("foraging::giving_up_density", "B", [tok(risk), tok(cost), tok(q)], [tok(fm.gud(risk, cost, q))])

    sizes = [0, 1, 2, 3, 4, 9, 10, 12, 16, 100, 1 << 24, (1 << 24) + 1, U32_MAX, -1, U32_MAX + 1, 1 << 40]
    for i, risk in enumerate(unit):
        for j, hunger in enumerate(unit):
            for n in sizes[(i + j) % 4::4]:
                m.row("foraging::vigilance_fraction", "B", [tok(risk), tok(hunger), g.i(n)],
                      [tok(fm.vigilance(risk, hunger, n))])
    for _ in range(200):
        risk, hunger, n = R(rng.unit()), R(rng.unit()), rng.int(1, 1000)
        m.row("foraging::vigilance_fraction", "B", [tok(risk), tok(hunger), g.i(n)],
              [tok(fm.vigilance(risk, hunger, n))])
    for n in range(1, 101):
        m.row("foraging::vigilance_fraction", "B", [tok(R(0.6)), tok(R(0.3)), g.i(n)],
              [tok(fm.vigilance(R(0.6), R(0.3), n))])

    # serde and Debug.
    seen = [(5.0, 2.0), (10.0, 1.0), (1.0, 5.0), (120.0, 4.0), (-0.0, NAN), (INF, F32_SUB), (0.1, 1e-7)]
    seen += [(rng.uniform(0.0, 200.0), rng.uniform(0.0, 10.0)) for _ in range(12)]
    seen = [(R(e), R(h)) for e, h in seen]

    def prey_doc(pi):
        return "{" + ",".join(f'"{f}":{rs.json_float(x, T.width)}' for f, x in zip(PREY_FIELDS, pi)) + "}"

    docs = []
    for pi in seen:
        m.row("foraging::PreyItem::to_json", "A", [tok(x) for x in pi], [g.s(prey_doc(pi))])
        v = ("struct", "PreyItem", [(f, (T.ty, x)) for f, x in zip(PREY_FIELDS, pi)])
        m.row("foraging::PreyItem::debug", "A", [tok(x) for x in pi],
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(x == x and not math.isinf(x) for x in pi):
            docs.append(prey_doc(pi).encode())
    docs += [b'{"handling_time":2,"energy":5}', b"[5.0,2.0]", b"[5.0]", b'{"energy":5.0}', b'{"energy":-3,"handling_time":-0}',
             b'{"energy":1e39,"handling_time":1e-46}', b'{"energy":1e400,"handling_time":1}',
             b'{"energy":null,"handling_time":1}', b'{"energy":"5","handling_time":1}',
             b'{"energy":5,"handling_time":2,"x":{}}', b"{}", b"null"]
    for doc in docs:
        try:
            nodes = serde_struct(json_value(doc), PREY_FIELDS)
        except JsonRefused:
            nodes = None
        xs = None if nodes is None else [json_node_float(n, T.width) for n in nodes]
        m.row("foraging::PreyItem::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize")] if xs is None or None in xs else [tok(x) for x in xs])

    # The M4 exit's scenarios: optimal diet (B; inputs each type's energy, handling time and encounter rate; outputs
    # the diet's size and rate) and the marginal value theorem (B; inputs the patch's first rate, its depletion and the
    # travel time; outputs the leaving tick and the average rate then).
    base = [(2.0, 1.0, "0.5"), (10.0, 1.0, None), (6.0, 1.0, "0.1")]
    diets = []
    for l1 in ("0.01", "0.05", "0.1", "0.2", "0.5", "1.0", "2.0", "5.0"):
        diets.append([(R(e), R(h), L(l1) if lam is None else L(lam)) for e, h, lam in base])
    for l3 in ("0.01", "1.0", "100.0"):
        diets.append([(R(2.0), R(1.0), L(l3)), (R(10.0), R(1.0), L("1.0")), (R(6.0), R(1.0), L("0.1"))])
    for _ in range(25):
        diets.append([(R(rng.uniform(1.0, 20.0)), R(rng.uniform(0.2, 5.0)), R(rng.uniform(0.01, 2.0)))
                      for _ in range(rng.int(2, 5))])
    for types in diets:
        k, rate = diet_scenario(fm, types)
        m.row("foraging::scenario::diet", "B", [tok(x) for t in types for x in t], [g.i(k), tok(rate)])
    patches = [(r0, d, tau) for r0 in (1.0, 10.0) for d in ("0.02", "0.05", "0.1", "0.2", "0.5")
               for tau in (0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0)]
    patches = [(R(r0), L(d), R(tau)) for r0, d, tau in patches]
    patches += [(R(rng.uniform(0.5, 50.0)), R(rng.uniform(0.01, 0.6)), R(rng.uniform(0.1, 100.0))) for _ in range(20)]
    for r0, d, tau in patches:
        t, avg = mvt_scenario(fm, r0, d, tau)
        m.row("foraging::scenario::mvt", "B", [tok(r0), tok(d), tok(tau)], [g.i(t), tok(avg)])
    return m


# ── landscape (M4 part 2) ──
#
# landscape.rs read as text: perceived_risk floors the predator density and the refuge distance at 0 with Rust's
# NaN-dropping max, clamps the cover, takes `density · (1 − cover·0.8) + ln_1p(distance)·0.3` (ln_1p correctly
# rounded, MPFR) and compresses it as `base / (1 + base)`, clamped; fear_foraging_efficiency is
# `(1 − risk·0.8) · (1 + hunger·risk·0.4)`, clamped; group_dilution is `activity / sqrt(n)`, its group size a u32 held
# in an i64, saturated (ADR 002 row 7) and floored at 1; net_habitat_value is `quality − risk·0.8`. No D11 change.

HABITAT_TYPES = ["DenseForest", "Woodland", "OpenGrassland", "Waterhole", "RockyRefuge"]


class LandscapeModel:
    """landscape.rs at one precision tier."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def risk(self, pd, cover, dist):
        R, L = self.R, self.L
        pd, dist = rmax(pd, 0.0), rmax(dist, 0.0)
        cover = rclamp(cover, 0.0, 1.0)
        exposure = R(L("1.0") - R(cover * L("0.8")))
        penalty = R(self.t.log1p(dist) * L("0.3"))
        base = R(R(pd * exposure) + penalty)
        return rclamp(R(base / R(L("1.0") + base)), 0.0, 1.0)

    def efficiency(self, risk, hunger):
        R, L = self.R, self.L
        risk, hunger = rclamp(risk, 0.0, 1.0), rclamp(hunger, 0.0, 1.0)
        fear = R(L("1.0") - R(risk * L("0.8")))
        override = R(L("1.0") + R(R(hunger * risk) * L("0.4")))
        return rclamp(R(fear * override), 0.0, 1.0)

    def dilution(self, n, activity):
        R = self.R
        n = max(sat_u32(n), 1)
        return R(rclamp(activity, 0.0, 1.0) / R(math.sqrt(R(float(n)))))

    def value(self, q, risk):
        R, L = self.R, self.L
        return R(rclamp(q, 0.0, 1.0) - R(rclamp(risk, 0.0, 1.0) * L("0.8")))


def landscape_rows(T=T32):
    """landscape.rs (M4 part 2), the f32 tier: perceived_risk (C, ln_1p) over densities, covers and refuge distances at
    their edges (NaN, ±inf, negative, ±0, the smallest subnormal) and draws; fear_foraging_efficiency,
    net_habitat_value (B) over their inputs' edges; group_dilution (B, the correctly rounded square root) over group
    sizes 0 to u32's maximum and past it (saturated, floored at 1); HabitatType's serde codec and Debug (A)."""
    m = g.Module(T.dir + "landscape")
    rng = Rng(0x6C616E64)  # "land"
    lm = LandscapeModel(T)
    tok, R, L = T.tok, lm.R, lm.L
    kinds = enum_variants("landscape", "HabitatType")
    if kinds != HABITAT_TYPES:
        raise SystemExit(f"gen: HabitatType's variants changed: {kinds}")

    dens = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.5, 0.8, 1.0, 5.0, 1e30, INF)]
    covers = [R(x) for x in (NAN, -1.0, -0.0, 0.0, 0.1, 0.4, 0.5, 0.9, 1.0, 2.0, INF)]
    dists = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-7, 1.0, 5.0, 10.0, 25.0, 50.0, 1e30, INF)]
    for i, pd in enumerate(dens):
        for j, cv in enumerate(covers):
            for d in dists[(i + j) % 3::3]:
                m.row("landscape::perceived_risk", "C", [tok(pd), tok(cv), tok(d)], [tok(lm.risk(pd, cv, d))])
    for _ in range(300):
        pd, cv, d = R(rng.uniform(0.0, 2.0)), R(rng.unit()), R(rng.uniform(0.0, 100.0))
        m.row("landscape::perceived_risk", "C", [tok(pd), tok(cv), tok(d)], [tok(lm.risk(pd, cv, d))])
    for pd, cv, d in ((0.5, 0.1, 50.0), (0.5, 0.9, 5.0), (0.0, 0.5, 10.0), (0.8, 0.4, 25.0)):
        m.row("landscape::perceived_risk", "C", [tok(R(pd)), tok(R(cv)), tok(R(d))],
              [tok(lm.risk(R(pd), R(cv), R(d)))])

    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.2, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 2.0, INF)]
    for a in unit:
        for b in unit:
            m.row("landscape::fear_foraging_efficiency", "B", [tok(a), tok(b)], [tok(lm.efficiency(a, b))])
            m.row("landscape::net_habitat_value", "B", [tok(a), tok(b)], [tok(lm.value(a, b))])
    for _ in range(100):
        a, b = R(rng.unit()), R(rng.unit())
        m.row("landscape::fear_foraging_efficiency", "B", [tok(a), tok(b)], [tok(lm.efficiency(a, b))])
        m.row("landscape::net_habitat_value", "B", [tok(a), tok(b)], [tok(lm.value(a, b))])
    sizes = [0, 1, 2, 4, 9, 10, 16, 50, 100, 1 << 24, (1 << 24) + 1, U32_MAX, -1, U32_MAX + 1, 1 << 40]
    for n in sizes:
        for a in unit:
            m.row("landscape::group_dilution", "B", [g.i(n), tok(a)], [tok(lm.dilution(n, a))])
    for n in range(1, 101):
        m.row("landscape::group_dilution", "B", [g.i(n), tok(R(0.5))], [tok(lm.dilution(n, R(0.5)))])

    for n in kinds:
        m.row("landscape::HabitatType::to_json", "A", [g.e("HabitatType", n)], [g.s(f'"{n}"')])
        m.row("landscape::HabitatType::debug", "A", [g.e("HabitatType", n)], [g.s(n)])
    docs = [f'"{n}"'.encode() for n in kinds] + [f'{{"{n}":null}}'.encode() for n in kinds]
    docs += [b'"denseForest"', b'"Dense Forest"', b"0", b'{"Woodland":0}', b"null", b'["Waterhole"]', b' "RockyRefuge" ',
             b'"Desert"', b'""']
    for doc in docs:
        try:
            k = serde_unit(json_value(doc), kinds)
        except JsonRefused:
            k = None
        m.row("landscape::HabitatType::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if k is None else g.e("HabitatType", kinds[k])])

    # The M4 exit's scenario: giving-up densities on the landscape of fear (C, perceived_risk's ln_1p; inputs the
    # predator density, the cover, the distance to refuge and the hunger; outputs the risk, the giving-up density and
    # the foraging efficiency).
    fm4 = ForagingModel(T)
    for pd in (0.2, 1.0, 3.0):
        for cv in ("0.0", "0.25", "0.5", "0.75", "1.0"):
            for dist in (0.0, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0):
                for hunger in (0.0, 1.0):
                    ins = [R(pd), L(cv), R(dist), R(hunger)]
                    m.row("landscape::scenario::fear", "C", [tok(x) for x in ins],
                          [tok(x) for x in fear_scenario(fm4, lm, *ins)])
    return m


# ── gametheory (M4 part 3) ──
#
# gametheory.rs read as text: hawk_dove_ess is 1 for a cost ≤ 0 or a value ≥ the cost (a NaN passes both tests) and
# else `V / C`, clamped; hawk_dove_payoff is `(V − C)·0.5`, V, 0 or `V·0.5` by the two strategies; bourgeois_payoff is V
# for an owner and 0 for an intruder; war_of_attrition_duration is `V · min(own, opponent)`, both clamped, Rust's min
# dropping a NaN; producer_payoff is `1 − (1 − share)·(n/(n + 1))`, clamped, with n the group size (a u32 held in an
# i64, saturated and floored at 1) times the scrounger fraction, floored at 0 by Rust's max. One D11 change (ADR 002
# row 9): bourgeois_payoff drops 1.2.0's unused `_contest_cost`.

CONTEST_STRATEGIES = ["Hawk", "Dove", "Bourgeois"]


class GameTheoryModel:
    """gametheory.rs at one precision tier."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def ess(self, v, c):
        if c <= 0.0 or v >= c:
            return 1.0
        return rclamp(self.R(v / c), 0.0, 1.0)

    def payoff(self, hawk, opp, v, c):
        R, L = self.R, self.L
        if hawk and opp:
            return R(R(v - c) * L("0.5"))
        if hawk:
            return v
        if opp:
            return 0.0
        return R(v * L("0.5"))

    def bourgeois(self, owner, v):
        return v if owner else 0.0

    def attrition(self, v, own, opp):
        return self.R(v * rmin(rclamp(own, 0.0, 1.0), rclamp(opp, 0.0, 1.0)))

    def producer(self, share, n, frac):
        R, L = self.R, self.L
        share, frac = rclamp(share, 0.0, 1.0), rclamp(frac, 0.0, 1.0)
        n = max(sat_u32(n), 1)
        ns = rmax(R(R(float(n)) * frac), 0.0)
        tax = R(R(L("1.0") - share) * R(ns / R(ns + L("1.0"))))
        return rclamp(R(L("1.0") - tax), 0.0, 1.0)


def gametheory_rows(T=T32):
    """gametheory.rs (M4 part 3), the f32 tier: hawk_dove_ess (B) over values and costs at their edges (NaN, ±inf, ±0,
    negative, the smallest subnormal) with the value at, below and above the cost; hawk_dove_payoff (B) for the four
    strategy pairs; bourgeois_payoff (A, D11's two parameters); war_of_attrition_duration and producer_payoff (B), the
    latter over group sizes 0 to u32's maximum and past it (saturated, floored at 1); ContestStrategy's serde codec and
    Debug (A)."""
    m = g.Module(T.dir + "gametheory")
    rng = Rng(0x67616D65)  # "game"
    gm = GameTheoryModel(T)
    tok, R, L = T.tok, gm.R, gm.L
    kinds = enum_variants("gametheory", "ContestStrategy")
    if kinds != CONTEST_STRATEGIES:
        raise SystemExit(f"gen: ContestStrategy's variants changed: {kinds}")
    if "_contest_cost: f32" not in rs.module_src("gametheory"):
        raise SystemExit("gen: bourgeois_payoff's unused parameter changed (ADR 002 row 9)")

    def nb(x):
        return [T.next_down(x), x, T.next_up(x)]

    vals = [R(x) for x in (NAN, -INF, -10.0, -1.0, -0.0, 0.0, F32_SUB, 0.5, 2.0, 5.0, 10.0, 20.0, 1e30, INF)]
    for v in vals:
        for c in vals:
            m.row("gametheory::hawk_dove_ess", "B", [tok(v), tok(c)], [tok(gm.ess(v, c))])
    for _ in range(100):
        c = R(rng.uniform(0.1, 20.0))
        for v in nb(c) + [R(rng.uniform(0.0, 20.0))]:
            m.row("gametheory::hawk_dove_ess", "B", [tok(v), tok(c)], [tok(gm.ess(v, c))])
    for hawk in (0, 1):
        for opp in (0, 1):
            for i, v in enumerate(vals):
                for c in vals[i % 2::2]:
                    m.row("gametheory::hawk_dove_payoff", "B", [g.i(hawk), g.i(opp), tok(v), tok(c)],
                          [tok(gm.payoff(hawk, opp, v, c))])
    for owner in (0, 1):
        for v in vals:
            m.row("gametheory::bourgeois_payoff", "A", [g.i(owner), tok(v)], [tok(gm.bourgeois(owner, v))])
    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.2, 0.4, 0.5, 0.7, 0.9, 1.0, 2.0, INF)]
    for i, v in enumerate(vals):
        for j, own in enumerate(unit):
            for opp in unit[(i + j) % 3::3]:
                m.row("gametheory::war_of_attrition_duration", "B", [tok(v), tok(own), tok(opp)],
                      [tok(gm.attrition(v, own, opp))])
    for _ in range(150):
        v, own, opp = R(rng.uniform(0.0, 20.0)), R(rng.unit()), R(rng.unit())
        m.row("gametheory::war_of_attrition_duration", "B", [tok(v), tok(own), tok(opp)],
              [tok(gm.attrition(v, own, opp))])
    sizes = [0, 1, 2, 5, 10, 20, 100, 1 << 24, (1 << 24) + 1, U32_MAX, -1, U32_MAX + 1, 1 << 40]
    for i, share in enumerate(unit):
        for j, n in enumerate(sizes):
            for frac in unit[(i + j) % 3::3]:
                m.row("gametheory::producer_payoff", "B", [tok(share), g.i(n), tok(frac)],
                      [tok(gm.producer(share, n, frac))])
    for _ in range(200):
        share, n, frac = R(rng.unit()), rng.int(1, 50), R(rng.unit())
        m.row("gametheory::producer_payoff", "B", [tok(share), g.i(n), tok(frac)], [tok(gm.producer(share, n, frac))])
    for share, n, frac in ((0.6, 5, 0.0), (0.6, 5, 0.8), (0.6, 10, 0.2), (0.6, 10, 0.8), (0.6, 20, 0.4)):
        m.row("gametheory::producer_payoff", "B", [tok(R(share)), g.i(n), tok(R(frac))],
              [tok(gm.producer(R(share), n, R(frac)))])

    for n in kinds:
        m.row("gametheory::ContestStrategy::to_json", "A", [g.e("ContestStrategy", n)], [g.s(f'"{n}"')])
        m.row("gametheory::ContestStrategy::debug", "A", [g.e("ContestStrategy", n)], [g.s(n)])
    docs = [f'"{n}"'.encode() for n in kinds] + [f'{{"{n}":null}}'.encode() for n in kinds]
    docs += [b'"hawk"', b'"HAWK"', b"0", b'{"Dove":0}', b"null", b'["Bourgeois"]', b' "Hawk" ', b'"Retaliator"', b'""']
    for doc in docs:
        try:
            k = serde_unit(json_value(doc), kinds)
        except JsonRefused:
            k = None
        m.row("gametheory::ContestStrategy::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if k is None else g.e("ContestStrategy", kinds[k])])

    # The M4 exit's scenarios: the hawk–dove replicator (T, frames of 10 ticks: inputs V, C, dt and the share; outputs
    # the share and the last w_H − w_D), the bourgeois ESS (B), the war of attrition's asymmetry (B) and the
    # producer–scrounger equilibrium (B).
    runs = [(2.0, 10.0, "0.05"), (2.0, 10.0, "0.95"), (4.0, 10.0, "0.05"), (4.0, 10.0, "0.95"), (8.0, 10.0, "0.5"),
            (10.0, 5.0, "0.05"), (10.0, 10.0, "0.5"), (1.0, 100.0, "0.5"), (50.0, 60.0, "0.05")]
    runs += [(rng.uniform(0.5, 20.0), rng.uniform(1.0, 40.0), rng.unit()) for _ in range(3)]
    dt = L("0.1")
    for v, c, p0 in runs:
        v, c = R(v), R(c)
        p = L(p0) if isinstance(p0, str) else R(p0)
        for _ in range(20):
            ins = [tok(v), tok(c), tok(dt), tok(p)]
            for _ in range(10):
                p, diff = hd_tick(gm, p, v, c, dt)
            m.row("gametheory::scenario::hawk_dove", "T", ins, [tok(p), tok(diff)])
    for v in (0.5, 1.0, 2.0, 4.0, 8.0, 10.0, 12.0, 20.0):
        for c in (1.0, 5.0, 10.0, 20.0, 100.0):
            m.row("gametheory::scenario::bourgeois", "B", [tok(R(v)), tok(R(c))],
                  [tok(x) for x in bourgeois_scenario(gm, R(v), R(c))])
    for _ in range(20):
        v, c = R(rng.uniform(0.0, 30.0)), R(rng.uniform(0.0, 30.0))
        m.row("gametheory::scenario::bourgeois", "B", [tok(v), tok(c)], [tok(x) for x in bourgeois_scenario(gm, v, c)])
    for v in (0.5, 1.0, 10.0, 20.0):
        for k in range(11):
            m.row("gametheory::scenario::attrition", "B", [tok(R(v)), g.i(k)], [tok(attrition_scenario(gm, R(v), k))])
    for share in ("0.0", "0.1", "0.2", "0.3", "0.4", "0.5", "0.6", "0.8", "1.0"):
        for group in (1, 2, 3, 5, 10, 20, 50, 100):
            m.row("gametheory::scenario::producer_scrounger", "B", [tok(L(share)), g.i(group)],
                  [g.i(scrounger_equilibrium(gm, L(share), group))])
    return m


# ── coevolution (M4 part 4) ──
#
# coevolution.rs read as text: TraitMatchup's `new` clamps both traits with Rust's clamp (a NaN passes through) and its
# advantages are the differences floored at 0 by Rust's NaN-dropping max; trait_pressure is
# `max(opp − own, 0)·intensity·(1 − own·0.5)`, every input clamped; red_queen_balance is `pred − prey`; encounter_rate is
# 0 for a density ≤ 0 and else `pred · prey · efficiency`; functional_response_type2 (Holling's type II) is 0 for a prey
# density or attack rate ≤ 0 and else `a·n / (1 + a·h·n)` with the handling time floored at 0. One D11 change (ADR 002
# row 11): TraitMatchup's reader clamps both traits to [0, 1], as `new` does.

ECOLOGICAL_ROLES = ["ApexPredator", "Mesopredator", "Prey", "Parasite"]
ARMS_RACE_TRAITS = ["Speed", "Detection", "Toxicity", "Armor", "Endurance", "GroupDefense"]
TM_MATCHUP_FIELDS = ["predator_trait", "prey_trait", "trait_type"]


class CoevolutionModel:
    """coevolution.rs at one precision tier."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def new(self, pred, prey):
        return rclamp(pred, 0.0, 1.0), rclamp(prey, 0.0, 1.0)

    def advantage(self, a, b):
        return rmax(self.R(a - b), 0.0)

    def pressure(self, own, opp, intensity):
        R, L = self.R, self.L
        own, opp, intensity = (rclamp(x, 0.0, 1.0) for x in (own, opp, intensity))
        deficit = rmax(R(opp - own), 0.0)
        return R(R(deficit * intensity) * R(L("1.0") - R(own * L("0.5"))))

    def red_queen(self, pred, prey):
        return self.R(pred - prey)

    def encounter(self, pd, qd, eff):
        if pd <= 0.0 or qd <= 0.0:
            return 0.0
        return self.R(self.R(pd * qd) * rclamp(eff, 0.0, 1.0))

    def holling(self, n, a, h):
        R, L = self.R, self.L
        if n <= 0.0 or a <= 0.0:
            return 0.0
        h = rmax(h, 0.0)
        return R(R(a * n) / R(L("1.0") + R(R(a * h) * n)))


def coevolution_rows(T=T32):
    """coevolution.rs (M4 part 4), the f32 tier: TraitMatchup's new (A) and its two advantages (B) over traits at their
    edges (NaN, ±inf, ±0, past [0, 1]); trait_pressure, red_queen_balance, encounter_rate and
    functional_response_type2 (B) over their inputs' edges and draws, Holling's curve up to saturation; the serde
    codecs and Debug of EcologicalRole, ArmsRaceTrait and TraitMatchup, the reader clamping (A, ADR 002 row 11)."""
    m = g.Module(T.dir + "coevolution")
    rng = Rng(0x636F6576)  # "coev"
    cm = CoevolutionModel(T)
    tok, R, L = T.tok, cm.R, cm.L
    roles = enum_variants("coevolution", "EcologicalRole")
    traits = enum_variants("coevolution", "ArmsRaceTrait")
    if roles != ECOLOGICAL_ROLES or traits != ARMS_RACE_TRAITS:
        raise SystemExit(f"gen: coevolution's enums changed: {roles} {traits}")
    if rs.struct_names(rs.module_src("coevolution"), "TraitMatchup") != TM_MATCHUP_FIELDS:
        raise SystemExit("gen: TraitMatchup's fields changed")

    def mt_toks(mt):
        pred, prey, k = mt
        return [tok(pred), tok(prey), g.e("ArmsRaceTrait", traits[k])]

    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 2.0, INF)]
    for i, pred in enumerate(unit):
        for j, prey in enumerate(unit):
            k = (i + j) % len(traits)
            mt = cm.new(pred, prey) + (k,)
            m.row("coevolution::TraitMatchup::new", "A", [g.e("ArmsRaceTrait", traits[k]), tok(pred), tok(prey)],
                  mt_toks(mt))
            raw = (pred, prey, k)
            m.row("coevolution::TraitMatchup::predator_advantage", "B", mt_toks(raw), [tok(cm.advantage(pred, prey))])
            m.row("coevolution::TraitMatchup::prey_advantage", "B", mt_toks(raw), [tok(cm.advantage(prey, pred))])
    for i, own in enumerate(unit):
        for j, opp in enumerate(unit):
            for inten in unit[(i + j) % 3::3]:
                m.row("coevolution::trait_pressure", "B", [tok(own), tok(opp), tok(inten)],
                      [tok(cm.pressure(own, opp, inten))])
    for _ in range(150):
        own, opp, inten = R(rng.unit()), R(rng.unit()), R(rng.unit())
        m.row("coevolution::trait_pressure", "B", [tok(own), tok(opp), tok(inten)], [tok(cm.pressure(own, opp, inten))])
    rates = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.03, 0.05, 0.08, 0.3, 1.0, 3e38, INF)]
    for a in rates:
        for b in rates:
            m.row("coevolution::red_queen_balance", "B", [tok(a), tok(b)], [tok(cm.red_queen(a, b))])
    dens = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.5, 5.0, 10.0, 20.0, 50.0, 1e20, 1e30, INF)]
    for i, pd in enumerate(dens):
        for j, qd in enumerate(dens):
            for eff in unit[(i + j) % 3::3]:
                m.row("coevolution::encounter_rate", "B", [tok(pd), tok(qd), tok(eff)], [tok(cm.encounter(pd, qd, eff))])
    for _ in range(150):
        pd, qd, eff = R(rng.uniform(0.0, 50.0)), R(rng.uniform(0.0, 100.0)), R(rng.unit())
        m.row("coevolution::encounter_rate", "B", [tok(pd), tok(qd), tok(eff)], [tok(cm.encounter(pd, qd, eff))])
    ns = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1.0, 50.0, 100.0, 10000.0, 1e20, 1e30, INF)]
    attacks = [R(x) for x in (NAN, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.5, 2.0, INF)]
    handles = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.2, 1.0, 1e30, INF)]
    for i, n in enumerate(ns):
        for j, a in enumerate(attacks):
            for h in handles[(i + j) % 3::3]:
                m.row("coevolution::functional_response_type2", "B", [tok(n), tok(a), tok(h)], [tok(cm.holling(n, a, h))])
    for k in range(0, 60):
        n = R(2.0 ** (k / 3.0 - 4.0))
        m.row("coevolution::functional_response_type2", "B", [tok(n), tok(R(0.5)), tok(R(0.2))],
              [tok(cm.holling(n, R(0.5), R(0.2)))])
    for _ in range(150):
        n, a, h = R(rng.uniform(0.0, 200.0)), R(rng.uniform(0.0, 2.0)), R(rng.uniform(0.0, 1.0))
        m.row("coevolution::functional_response_type2", "B", [tok(n), tok(a), tok(h)], [tok(cm.holling(n, a, h))])

    # serde and Debug.
    for name, values in (("EcologicalRole", roles), ("ArmsRaceTrait", traits)):
        for n in values:
            m.row(f"coevolution::{name}::to_json", "A", [g.e(name, n)], [g.s(f'"{n}"')])
            m.row(f"coevolution::{name}::debug", "A", [g.e(name, n)], [g.s(n)])
        docs = [f'"{n}"'.encode() for n in values] + [f'{{"{n}":null}}'.encode() for n in values]
        docs += [f'"{values[0].lower()}"'.encode(), b"0", f'{{"{values[1]}":0}}'.encode(), b"null",
                 f'["{values[2]}"]'.encode(), f' "{values[-1]}" '.encode(), b'"Unknown"', b'""']
        for doc in docs:
            try:
                k = serde_unit(json_value(doc), values)
            except JsonRefused:
                k = None
            m.row(f"coevolution::{name}::from_json", "A", [g.sb(doc)],
                  [g.err("Deserialize") if k is None else g.e(name, values[k])])

    def mt_doc(mt):
        pred, prey, k = mt
        return (f'{{"predator_trait":{rs.json_float(pred, T.width)},"prey_trait":{rs.json_float(prey, T.width)},'
                f'"trait_type":"{traits[k]}"}}')

    def mt_value(mt):
        pred, prey, k = mt
        return ("struct", "TraitMatchup", [("predator_trait", (T.ty, pred)), ("prey_trait", (T.ty, prey)),
                                           ("trait_type", ("unit", traits[k]))])

    seen = [cm.new(L("0.8"), L("0.5")) + (0,), cm.new(L("0.7"), L("0.6")) + (0,), (NAN, -1.0, 2), (INF, F32_SUB, 5),
            (-0.0, 2.0, 3)]
    seen += [(R(rng.unit()), R(rng.unit()), rng.int(0, 5)) for _ in range(14)]
    docs = []
    for mt in seen:
        doc = mt_doc(mt)
        m.row("coevolution::TraitMatchup::to_json", "A", mt_toks(mt), [g.s(doc)])
        v = mt_value(mt)
        m.row("coevolution::TraitMatchup::debug", "A", mt_toks(mt),
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(x == x and not math.isinf(x) for x in mt[:2]):
            docs.append(doc.encode())
    docs += [b'{"trait_type":"Armor","prey_trait":0.25,"predator_trait":0.5}', b'[0.5,0.25,"Toxicity"]',
             b'{"predator_trait":1.5,"prey_trait":-0.5,"trait_type":"Speed"}',
             b'{"predator_trait":1e39,"prey_trait":-1e39,"trait_type":"Speed"}',
             b'{"predator_trait":1e400,"prey_trait":0,"trait_type":"Speed"}',
             b'{"predator_trait":-0,"prey_trait":-0.0,"trait_type":{"Endurance":null}}',
             b'{"predator_trait":0.5,"prey_trait":0.5,"trait_type":"speed"}',
             b'{"predator_trait":null,"prey_trait":0.5,"trait_type":"Speed"}',
             b'{"predator_trait":0.5,"prey_trait":0.5}', b'{"predator_trait":0.5,"prey_trait":0.5,"trait_type":"Armor","x":1}',
             b"{}", b"null", b'"Speed"']
    for doc in docs:
        try:
            nodes = serde_struct(json_value(doc), TM_MATCHUP_FIELDS)
        except JsonRefused:
            nodes = None
        out = None
        if nodes is not None:
            pred = json_node_float(nodes[0], T.width)
            prey = json_node_float(nodes[1], T.width)
            k = serde_unit(nodes[2], traits)
            if None not in (pred, prey, k):
                out = mt_toks((rclamp(pred, 0.0, 1.0), rclamp(prey, 0.0, 1.0), k))
        m.row("coevolution::TraitMatchup::from_json", "A", [g.sb(doc)], out or [g.err("Deserialize")])

    # The M4 exit's scenario: Holling's type II at half-saturation, saturation and low density (B; inputs the attack
    # rate and handling time; outputs n½ = 1/(a·h), f(n½)·h, f(1000·n½)·h and f(n½/1000)/(a·n½/1000)).
    hol = [(R(a), R(h)) for a in (0.1, 0.5, 1.0, 2.0, 10.0) for h in (0.05, 0.2, 1.0, 3.0)]
    hol += [(R(rng.uniform(0.05, 5.0)), R(rng.uniform(0.01, 5.0))) for _ in range(10)]
    for a, h in hol:
        m.row("coevolution::scenario::holling", "B", [tok(a), tok(h)], [tok(x) for x in holling_scenario(cm, a, h)])
    return m


# ── mating (M4 part 5) ──
#
# mating.rs read as text: FitnessTraits::attractiveness is `display·0.30 + condition·0.25 + territory·0.20 +
# genetic·0.15 + vigor·0.10`, summed left to right, then clamped (Rust's clamp: a NaN passes); mate_acceptance clamps the
# threshold, raises it by `1 + ln_1p(competition as f32)·0.15` (ln_1p correctly rounded, MPFR; the competition a u32
# held in an i64 and saturated, ADR 002 row 7), clamps that, and gives 0 below it, 1 when nothing is left above it, else
# the excess over the room, clamped; display_cost is `intensity² · (1 + (1 − condition)·0.5)`, both clamped and the
# result clamped; selection_pressure is 1 for a ratio ≤ 0 (a NaN passes) and else `1 + ln_1p(ratio)·0.5`. FitnessTraits
# has no constructor, and its reader takes the fields as written (it is not among ADR 002 row 11's types). No D11
# change.

MATING_SYSTEMS = ["Monogamous", "Polygynous", "Polyandrous", "Promiscuous", "Lek"]
COURTSHIP_PHASES = ["Searching", "Displaying", "Courting", "Assessment", "Bonded", "Rejected"]
FITNESS_FIELDS = ["condition", "display_quality", "territory_quality", "genetic_quality", "vigor"]


class MatingModel:
    """mating.rs at one precision tier. FitnessTraits is (condition, display, territory, genetic, vigor)."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def attractiveness(self, ft):
        R, L = self.R, self.L
        c, d, t, gq, v = ft
        s = R(d * L("0.30"))
        s = R(s + R(c * L("0.25")))
        s = R(s + R(t * L("0.20")))
        s = R(s + R(gq * L("0.15")))
        s = R(s + R(v * L("0.10")))
        return rclamp(s, 0.0, 1.0)

    def acceptance(self, ft, threshold, competition):
        R, L = self.R, self.L
        a = self.attractiveness(ft)
        th = rclamp(threshold, 0.0, 1.0)
        n = R(float(sat_u32(competition)))
        factor = R(L("1.0") + R(self.t.log1p(n) * L("0.15")))
        eff = rclamp(R(th * factor), 0.0, 1.0)
        if a < eff:
            return 0.0
        excess = R(a - eff)
        room = R(L("1.0") - eff)
        if room <= 0.0:
            return 1.0
        return rclamp(R(excess / room), 0.0, 1.0)

    def display_cost(self, intensity, condition):
        R, L = self.R, self.L
        i, c = rclamp(intensity, 0.0, 1.0), rclamp(condition, 0.0, 1.0)
        base = R(i * i)
        penalty = R(L("1.0") + R(R(L("1.0") - c) * L("0.5")))
        return rclamp(R(base * penalty), 0.0, 1.0)

    def selection(self, ratio):
        R, L = self.R, self.L
        if ratio <= 0.0:
            return L("1.0")
        return R(L("1.0") + R(self.t.log1p(ratio) * L("0.5")))


def mating_rows(T=T32):
    """mating.rs (M4 part 5), the f32 tier: FitnessTraits::attractiveness (B) with each field at its edges (NaN, ±inf,
    ±0, past [0, 1]) and draws; mate_acceptance (C, ln_1p) over traits, thresholds and competitions 0 to u32's maximum
    and past it, with the threshold at, beside and above the attractiveness; display_cost (B); selection_pressure (C,
    ln_1p) over ratios at their edges and a sweep through both of the log1p's paths; the serde codecs and Debug of
    MatingSystem, CourtshipPhase and FitnessTraits (A)."""
    m = g.Module(T.dir + "mating")
    rng = Rng(0x6D617469)  # "mati"
    mm = MatingModel(T)
    tok, R, L = T.tok, mm.R, mm.L
    systems = enum_variants("mating", "MatingSystem")
    phases = enum_variants("mating", "CourtshipPhase")
    if systems != MATING_SYSTEMS or phases != COURTSHIP_PHASES:
        raise SystemExit(f"gen: mating's enums changed: {systems} {phases}")
    if rs.struct_names(rs.module_src("mating"), "FitnessTraits") != FITNESS_FIELDS:
        raise SystemExit("gen: FitnessTraits' fields changed")

    def ft_of(*xs):
        return tuple(L(x) if isinstance(x, str) else R(x) for x in xs)

    def nb(x):
        return [T.next_down(x), x, T.next_up(x)]

    good = ft_of("0.9", "0.85", "0.8", "0.7", "0.8")
    poor = ft_of("0.2", "0.1", "0.1", "0.3", "0.2")
    bench = ft_of("0.8", "0.7", "0.6", "0.7", "0.8")
    doc_ex = ft_of("0.9", "0.8", "0.7", "0.6", "0.8")
    ones = ft_of(1.0, 1.0, 1.0, 1.0, 1.0)
    zeros = ft_of(0.0, 0.0, 0.0, 0.0, 0.0)
    half = ft_of(0.5, 0.5, 0.5, 0.5, 0.5)

    def attr_row(ft):
        m.row("mating::FitnessTraits::attractiveness", "B", [tok(x) for x in ft], [tok(mm.attractiveness(ft))])

    edges = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0, 2.0, 1e30, INF)]
    for k in range(5):
        for x in edges:
            ft = list(half)
            ft[k] = x
            attr_row(tuple(ft))
    for ft in (good, poor, bench, doc_ex, ones, zeros, half, ft_of(-0.0, -0.0, -0.0, -0.0, -0.0),
               ft_of(INF, -INF, 0.5, 0.5, 0.5), ft_of(2.0, 2.0, 2.0, 2.0, 2.0), ft_of(-1.0, 1.0, 1.0, 1.0, 1.0)):
        attr_row(ft)
    for _ in range(200):
        attr_row(tuple(R(rng.unit()) for _ in range(5)))
    for _ in range(100):
        attr_row(tuple(R(rng.uniform(-0.5, 1.5)) for _ in range(5)))

    def accept_row(ft, th, n):
        m.row("mating::mate_acceptance", "C", [tok(x) for x in ft] + [tok(th), g.i(n)],
              [tok(mm.acceptance(ft, th, n))])

    mates = [good, poor, bench, doc_ex, ones, zeros, half, ft_of(NAN, 0.5, 0.5, 0.5, 0.5), ft_of(INF, 0.5, 0.5, 0.5, 0.5),
             ft_of(-1.0, -1.0, -1.0, -1.0, -1.0)]
    mates += [tuple(R(rng.unit()) for _ in range(5)) for _ in range(4)]
    ths = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.3, 0.4, 0.5, 0.8, 0.95, 1.0, 2.0, INF)]
    comps = [0, 1, 2, 5, 20, 100, 1 << 24, (1 << 24) + 1, U32_MAX, -1, U32_MAX + 1, 1 << 40]
    for i, ft in enumerate(mates):
        for j, th in enumerate(ths):
            for n in comps[(i + j) % 3::3]:
                accept_row(ft, th, n)
    for _ in range(300):
        ft = tuple(R(rng.unit()) for _ in range(5))
        accept_row(ft, R(rng.unit()), rng.int(0, 50))
    # The threshold at, just below and just above the attractiveness with no competition (a factor of exactly 1), and
    # a threshold of 1 for a candidate of 1: nothing left above it.
    for ft in [good, poor, bench, doc_ex, half] + [tuple(R(rng.unit()) for _ in range(5)) for _ in range(10)]:
        for th in nb(mm.attractiveness(ft)):
            accept_row(ft, th, 0)
    for n in (0, 1, 5):
        accept_row(ones, R(1.0), n)
        accept_row(ones, R(0.99), n)
    for ft, th, n in ((good, "0.3", 2), (poor, "0.5", 5), (good, "0.5", 1), (good, "0.5", 20), (bench, "0.4", 5)):
        accept_row(ft, L(th), n)

    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.2, 0.3, 0.5, 0.7, 0.8, 0.9, 1.0, 2.0, INF)]
    for a in unit:
        for b in unit:
            m.row("mating::display_cost", "B", [tok(a), tok(b)], [tok(mm.display_cost(a, b))])
    for _ in range(100):
        a, b = R(rng.unit()), R(rng.unit())
        m.row("mating::display_cost", "B", [tok(a), tok(b)], [tok(mm.display_cost(a, b))])

    def sel_row(x):
        m.row("mating::selection_pressure", "C", [tok(x)], [tok(mm.selection(x))])

    for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-30, 1e-7, 0.001, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 100.0, 1e30,
              3e38, INF):
        sel_row(R(x))
    for k in range(160):
        sel_row(R(2.0 ** (k / 4.0 - 20.0)))
    for _ in range(200):
        sel_row(R(rng.uniform(0.0, 20.0)))

    # serde and Debug.
    for name, values in (("MatingSystem", systems), ("CourtshipPhase", phases)):
        for n in values:
            m.row(f"mating::{name}::to_json", "A", [g.e(name, n)], [g.s(f'"{n}"')])
            m.row(f"mating::{name}::debug", "A", [g.e(name, n)], [g.s(n)])
        docs = [f'"{n}"'.encode() for n in values] + [f'{{"{n}":null}}'.encode() for n in values]
        docs += [f'"{values[0].lower()}"'.encode(), b"0", f'{{"{values[1]}":0}}'.encode(), b"null",
                 f'["{values[2]}"]'.encode(), f' "{values[-1]}" '.encode(), b'"Unknown"', b'""']
        for doc in docs:
            try:
                k = serde_unit(json_value(doc), values)
            except JsonRefused:
                k = None
            m.row(f"mating::{name}::from_json", "A", [g.sb(doc)],
                  [g.err("Deserialize") if k is None else g.e(name, values[k])])

    def ft_doc(ft):
        return "{" + ",".join(f'"{f}":{rs.json_float(x, T.width)}' for f, x in zip(FITNESS_FIELDS, ft)) + "}"

    seen = [good, poor, bench, doc_ex, ones, zeros, ft_of(-0.0, NAN, INF, -INF, F32_SUB), ft_of(0.1, 1e-7, 3e38, -2.5, 1e30)]
    seen += [tuple(R(rng.unit()) for _ in range(5)) for _ in range(11)]
    docs = []
    for ft in seen:
        m.row("mating::FitnessTraits::to_json", "A", [tok(x) for x in ft], [g.s(ft_doc(ft))])
        v = ("struct", "FitnessTraits", [(f, (T.ty, x)) for f, x in zip(FITNESS_FIELDS, ft)])
        m.row("mating::FitnessTraits::debug", "A", [tok(x) for x in ft],
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(x == x and not math.isinf(x) for x in ft):
            docs.append(ft_doc(ft).encode())
    docs += [b'{"vigor":0.8,"genetic_quality":0.7,"territory_quality":0.6,"display_quality":0.7,"condition":0.8}',
             b"[0.9,0.85,0.8,0.7,0.8]", b"[0.9,0.85,0.8,0.7]", b'{"condition":0.9}',
             b'{"condition":1.5,"display_quality":-0.5,"territory_quality":-0,"genetic_quality":2,"vigor":1e39}',
             b'{"condition":1e400,"display_quality":0,"territory_quality":0,"genetic_quality":0,"vigor":0}',
             b'{"condition":null,"display_quality":0,"territory_quality":0,"genetic_quality":0,"vigor":0}',
             b'{"condition":"0.5","display_quality":0,"territory_quality":0,"genetic_quality":0,"vigor":0}',
             b'{"condition":0,"display_quality":0,"territory_quality":0,"genetic_quality":0,"vigor":0,"x":[1]}',
             b"{}", b"null"]
    for d in docs:
        try:
            nodes = serde_struct(json_value(d), FITNESS_FIELDS)
        except JsonRefused:
            nodes = None
        xs = None if nodes is None else [json_node_float(n, T.width) for n in nodes]
        m.row("mating::FitnessTraits::from_json", "A", [g.sb(d)],
              [g.err("Deserialize")] if xs is None or None in xs else [tok(x) for x in xs])

    # The M4 exit's scenario: Zahavi's handicap (B), the best display at each condition k/10 and weight 1, 2 or 4, and
    # at ten drawn ones.
    hc = [(R(R(float(k)) / L("10.0")), R(w)) for w in (1.0, 2.0, 4.0) for k in range(11)]
    hc += [(R(rng.unit()), R(rng.uniform(0.5, 5.0))) for _ in range(10)]
    for c, w in hc:
        k, net = handicap_scenario(mm, c, w)
        m.row("mating::scenario::handicap", "B", [tok(c), tok(w)], [g.i(k), tok(net)])
    return m


# ── genetics (M4 part 6) ──
#
# genetics.rs read as text: HeritableTrait::new clamps both fields (Rust's clamp, a NaN passing); phenotype clamps the
# environment, then is `genotype·h + environment·(1 − h)`, clamped; inherit_trait is `((a + b)·0.5 + mutation)`,
# clamped; BehavioralGenome::default_genome is five HeritableTrait::new literals (generated, src/genetics_data.cyr);
# crossover gives each trait `new(inherit_trait(a.g, b.g, mutations[i]), (a.h + b.h)·0.5)`; genome_fitness sums the
# weights, then the weighted phenotypes, each left to right from the −0.0 seed of Rust's float `Sum` (P1), gives 0 for a
# total ≤ 0 (a NaN passes) and else the clamped quotient. The D11 change (ADR 002 row 11): HeritableTrait's reader, and
# so BehavioralGenome's, clamps both fields as `new` does.

HERITABLE_FIELDS = ["genotype", "heritability"]
GENOME_FIELDS = ["aggression", "boldness", "sociability", "activity", "exploration"]


class GeneticsModel:
    """genetics.rs at one precision tier. A trait is (genotype, heritability); a genome is five traits."""

    def __init__(self, tier):
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def new(self, gt, h):
        return rclamp(gt, 0.0, 1.0), rclamp(h, 0.0, 1.0)

    def phenotype(self, t, env):
        R, L = self.R, self.L
        gt, h = t
        env = rclamp(env, 0.0, 1.0)
        gc = R(gt * h)
        ec = R(env * R(L("1.0") - h))
        return rclamp(R(gc + ec), 0.0, 1.0)

    def inherit(self, a, b, mutation):
        R, L = self.R, self.L
        mid = R(R(a + b) * L("0.5"))
        return rclamp(R(mid + mutation), 0.0, 1.0)

    def default_genome(self):
        lits = dict(ctor_literals("genetics", "BehavioralGenome", "default_genome"))
        return [self.new(self.L(lits[f + "_genotype"]), self.L(lits[f + "_heritability"])) for f in GENOME_FIELDS]

    def crossover(self, ga, gb, mutations):
        R, L = self.R, self.L
        return [self.new(self.inherit(ta[0], tb[0], mu), R(R(ta[1] + tb[1]) * L("0.5")))
                for ta, tb, mu in zip(ga, gb, mutations)]

    def fitness(self, genome, weights, env):
        R = self.R
        total = -0.0
        for w in weights:
            total = R(total + w)
        if total <= 0.0:
            return 0.0
        acc = -0.0
        for t, w, e in zip(genome, weights, env):
            acc = R(acc + R(self.phenotype(t, e) * w))
        return rclamp(R(acc / total), 0.0, 1.0)


def genetics_rows(T=T32):
    """genetics.rs (M4 part 6), the f32 tier: HeritableTrait's new (A) and phenotype (B, on raw states) over their
    inputs' edges (NaN, ±inf, ±0, past [0, 1]) and draws; inherit_trait (B); BehavioralGenome's default_genome and
    Default (A); crossover (B) over default, drawn and edge parents with mutation sets; genome_fitness (B) over genomes,
    weights (the −0.0 sum seed, totals ≤ 0, NaN and inf among them) and environments; the serde codecs and Debug of
    HeritableTrait and BehavioralGenome, the readers clamping (A, ADR 002 row 11)."""
    m = g.Module(T.dir + "genetics")
    rng = Rng(0x67656E65)  # "gene"
    gm = GeneticsModel(T)
    tok, R, L = T.tok, gm.R, gm.L
    src = rs.module_src("genetics")
    if rs.struct_names(src, "HeritableTrait") != HERITABLE_FIELDS:
        raise SystemExit("gen: HeritableTrait's fields changed")
    if rs.struct_names(src, "BehavioralGenome") != GENOME_FIELDS:
        raise SystemExit("gen: BehavioralGenome's fields changed")

    def gtoks(genome):
        return [tok(x) for t in genome for x in t]

    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 2.0, INF)]
    for gt in unit:
        for h in unit:
            m.row("genetics::HeritableTrait::new", "A", [tok(gt), tok(h)], [tok(x) for x in gm.new(gt, h)])
    for i, gt in enumerate(unit):
        for j, h in enumerate(unit):
            for env in unit[(i + j) % 3::3]:
                m.row("genetics::HeritableTrait::phenotype", "B", [tok(gt), tok(h), tok(env)],
                      [tok(gm.phenotype((gt, h), env))])
    for _ in range(200):
        gt, h, env = R(rng.unit()), R(rng.unit()), R(rng.unit())
        m.row("genetics::HeritableTrait::phenotype", "B", [tok(gt), tok(h), tok(env)], [tok(gm.phenotype((gt, h), env))])
    for gt, h, env in (("0.8", "0.6", "0.2"), ("0.9", "1.0", "0.1"), ("0.9", "0.0", "0.3")):
        gt, h, env = L(gt), L(h), L(env)
        m.row("genetics::HeritableTrait::phenotype", "B", [tok(gt), tok(h), tok(env)], [tok(gm.phenotype((gt, h), env))])

    muts = [R(x) for x in (NAN, -INF, -1.0, -0.5, -0.1, -0.0, 0.0, F32_SUB, 0.01, 0.1, 0.5, 1.0, INF)]
    for i, a in enumerate(unit):
        for j, b in enumerate(unit):
            for mu in muts[(i + j) % 3::3]:
                m.row("genetics::inherit_trait", "B", [tok(a), tok(b), tok(mu)], [tok(gm.inherit(a, b, mu))])
    for _ in range(200):
        a, b, mu = R(rng.unit()), R(rng.unit()), R(rng.uniform(-0.2, 0.2))
        m.row("genetics::inherit_trait", "B", [tok(a), tok(b), tok(mu)], [tok(gm.inherit(a, b, mu))])
    for a, b, mu in (("0.8", "0.4", "0.0"), ("0.5", "0.5", "0.1"), ("0.9", "0.9", "0.5"), ("0.1", "0.1", "-0.5")):
        a, b, mu = L(a), L(b), L(mu)
        m.row("genetics::inherit_trait", "B", [tok(a), tok(b), tok(mu)], [tok(gm.inherit(a, b, mu))])

    dg = gm.default_genome()
    m.row("genetics::BehavioralGenome::default_genome", "A", [], gtoks(dg))
    m.row("genetics::BehavioralGenome::default", "A", [], gtoks(dg))

    def drawn_genome(lo=0.0, hi=1.0):
        return [(R(rng.uniform(lo, hi)), R(rng.uniform(lo, hi))) for _ in range(5)]

    def edge_genome():
        return [(unit[rng.int(0, len(unit) - 1)], unit[rng.int(0, len(unit) - 1)]) for _ in range(5)]

    def cross_row(ga, gb, ms):
        m.row("genetics::crossover", "B", gtoks(ga) + gtoks(gb) + [tok(x) for x in ms],
              gtoks(gm.crossover(ga, gb, ms)))

    zero5 = [0.0] * 5
    for ms in (zero5, [R(0.01)] * 5, [R(0.5)] * 5, [R(-0.5)] * 5, [NAN, INF, -INF, -0.0, F32_SUB],
               [R(x) for x in (0.1, -0.1, 0.2, -0.2, 0.0)]):
        cross_row(dg, dg, ms)
    for _ in range(100):
        cross_row(drawn_genome(), drawn_genome(), [R(rng.uniform(-0.2, 0.2)) for _ in range(5)])
    for _ in range(60):
        cross_row(edge_genome(), edge_genome(), [muts[rng.int(0, len(muts) - 1)] for _ in range(5)])
    for _ in range(40):
        cross_row(drawn_genome(-0.5, 1.5), dg, [R(rng.uniform(-1.0, 1.0)) for _ in range(5)])

    def fit_row(genome, ws, es):
        m.row("genetics::genome_fitness", "B", gtoks(genome) + [tok(x) for x in ws] + [tok(x) for x in es],
              [tok(gm.fitness(genome, ws, es))])

    one5 = [1.0] * 5
    weight_sets = [one5, zero5, [-0.0] * 5, [R(x) for x in (2.0, -1.0, 0.0, 0.0, 0.0)], [R(x) for x in (1.0, -1.0, 0, 0, 0)],
                   [NAN, 1.0, 1.0, 1.0, 1.0], [INF, 1.0, 1.0, 1.0, 1.0], [R(x) for x in (0.5, 0.2, 0.1, 0.1, 0.1)],
                   [R(x) for x in (3.0, 0.0, -0.0, 1.0, 0.0)], [F32_SUB] * 5, [R(1e30)] * 5, [R(3e38)] * 5]
    env_sets = [[R(0.5)] * 5, [R(0.8)] * 5, [R(0.1)] * 5, zero5, [-0.0] * 5, one5, [NAN] + [R(0.5)] * 4,
                [R(x) for x in (-1.0, 2.0, INF, -INF, 0.5)]]
    genomes = [dg, [(-0.0, R(0.5))] * 5, [(0.0, 0.0)] * 5, [(1.0, 1.0)] * 5, [(NAN, R(0.5))] + dg[1:]]
    for gi, genome in enumerate(genomes):
        for wi, ws in enumerate(weight_sets):
            for es in env_sets[(gi + wi) % 2::2]:
                fit_row(genome, ws, es)
    for _ in range(200):
        fit_row(drawn_genome(), [R(rng.uniform(0.0, 2.0)) for _ in range(5)], [R(rng.unit()) for _ in range(5)])
    for _ in range(50):
        fit_row(edge_genome(), [unit[rng.int(0, len(unit) - 1)] for _ in range(5)],
                [unit[rng.int(0, len(unit) - 1)] for _ in range(5)])

    # serde and Debug.
    def ht_doc(t):
        return "{" + ",".join(f'"{f}":{rs.json_float(x, T.width)}' for f, x in zip(HERITABLE_FIELDS, t)) + "}"

    def ht_value(t):
        return ("struct", "HeritableTrait", [(f, (T.ty, x)) for f, x in zip(HERITABLE_FIELDS, t)])

    def genome_doc(genome):
        return "{" + ",".join(f'"{f}":{ht_doc(t)}' for f, t in zip(GENOME_FIELDS, genome)) + "}"

    def genome_value(genome):
        return ("struct", "BehavioralGenome", [(f, ht_value(t)) for f, t in zip(GENOME_FIELDS, genome)])

    def finite(xs):
        return all(x == x and not math.isinf(x) for x in xs)

    traits = [gm.new(L("0.7"), L("0.4")), gm.new(L("0.8"), L("0.6")), (-0.0, NAN), (INF, F32_SUB), (R(1e-7), R(3e38)),
              (R(-2.5), R(1e30))]
    traits += [(R(rng.unit()), R(rng.unit())) for _ in range(13)]
    docs = []
    for t in traits:
        m.row("genetics::HeritableTrait::to_json", "A", [tok(x) for x in t], [g.s(ht_doc(t))])
        v = ht_value(t)
        m.row("genetics::HeritableTrait::debug", "A", [tok(x) for x in t],
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if finite(t):
            docs.append(ht_doc(t).encode())
    docs += [b'{"heritability":0.4,"genotype":0.7}', b"[0.7,0.4]", b"[0.7]", b'{"genotype":0.7}',
             b'{"genotype":1.5,"heritability":-0.5}', b'{"genotype":-0,"heritability":-0.0}',
             b'{"genotype":1e39,"heritability":-1e39}', b'{"genotype":1e400,"heritability":0}',
             b'{"genotype":null,"heritability":0.4}', b'{"genotype":"0.7","heritability":0.4}',
             b'{"genotype":0.7,"heritability":0.4,"x":[]}', b"{}", b"null"]

    def ht_read(node):
        nodes = serde_struct(node, HERITABLE_FIELDS)
        if nodes is None:
            raise JsonRefused("no HeritableTrait")
        xs = [json_node_float(n, T.width) for n in nodes]
        if None in xs:
            raise JsonRefused("a field is no number")
        return gm.new(xs[0], xs[1])

    for d in docs:
        try:
            t = ht_read(json_value(d))
        except JsonRefused:
            t = None
        m.row("genetics::HeritableTrait::from_json", "A", [g.sb(d)],
              [g.err("Deserialize")] if t is None else [tok(x) for x in t])

    genomes = [dg, gm.crossover(dg, dg, [R(0.01)] * 5), [(-0.0, NAN), (INF, F32_SUB), (R(2.0), R(-1.0)), (0.0, 1.0),
                                                        (R(1e-7), R(0.5))]]
    genomes += [drawn_genome() for _ in range(5)]
    gdocs = []
    for genome in genomes:
        m.row("genetics::BehavioralGenome::to_json", "A", gtoks(genome), [g.s(genome_doc(genome))])
        v = genome_value(genome)
        m.row("genetics::BehavioralGenome::debug", "A", gtoks(genome),
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if finite([x for t in genome for x in t]):
            gdocs.append(genome_doc(genome).encode())
    dgd = genome_doc(dg)
    gdocs += [b'{"exploration":[0.5,0.3],"activity":{"heritability":0.45,"genotype":0.5},"sociability":[0.5,0.3],'
              b'"boldness":[0.5,0.35],"aggression":[0.5,0.4]}',
              b"[[0.5,0.4],[0.5,0.35],[0.5,0.3],[0.5,0.45],[0.5,0.3]]",
              b"[[0.5,0.4],[0.5,0.35],[0.5,0.3],[0.5,0.45]]",
              b'[[1.5,-0.5],[2,2],[-1,-1],[0.5,1e39],[-0,0.5]]',
              dgd.replace('"genotype":0.5,"heritability":0.4}', '"genotype":0.5}').encode(),
              dgd.replace('"heritability":0.45', '"heritability":"0.45"').encode(),
              (dgd[:-1] + ',"x":{"aggression":1}}').encode(),
              dgd.replace('"activity"', '"Activity"').encode(), b'{"aggression":[0.5,0.4]}', b"[]", b"null"]
    for d in gdocs:
        try:
            nodes = serde_struct(json_value(d), GENOME_FIELDS)
            if nodes is None:
                raise JsonRefused("no BehavioralGenome")
            genome = [ht_read(n) for n in nodes]
        except JsonRefused:
            genome = None
        m.row("genetics::BehavioralGenome::from_json", "A", [g.sb(d)],
              [g.err("Deserialize")] if genome is None else gtoks(genome))
    return m


# ── lifecycle (M4 part 7) ──
#
# lifecycle.rs read as text: allometric_scale is 0 for a NaN or non-positive mass and else `constant · powf(mass,
# exponent)` (powf correctly rounded, MPFR, with IEEE 754's special cases: pow(1, NaN) = 1, pow(x, ±0) = 1, pow(+inf,
# y < 0) = +0); basal_metabolic_rate, estimated_lifespan_years and heart_rate_bpm are it at the exponents 0.75, 0.25 and
# −0.25 (Kleiber). No D11 change.

LIFE_STAGES = ["Egg", "Juvenile", "Adolescent", "Adult", "Elder", "Deceased"]
# lifecycle.rs's wrappers and their exponents, as its source writes them.
KLEIBER = [("basal_metabolic_rate", "0.75"), ("estimated_lifespan_years", "0.25"), ("heart_rate_bpm", "-0.25")]


class LifecycleModel:
    """lifecycle.rs at one precision tier."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def allometric(self, mass, constant, exponent):
        if mass != mass or mass <= 0.0:
            return 0.0
        return self.R(constant * self.t.pow(mass, exponent))

    def kleiber(self, name, mass, constant):
        return self.allometric(mass, constant, self.L(dict(KLEIBER)[name]))


def lifecycle_rows(T=T32):
    """lifecycle.rs (M4 part 7), the f32 tier: allometric_scale (C, powf) over masses, constants and exponents at their
    edges (NaN, ±inf, ±0, the smallest subnormal, negative) and draws; the three Kleiber laws (C) over masses at their
    edges, a sweep of masses through 2^−20 to 2^30 at the tests' constants, and draws; LifeStage's serde codec and Debug
    (A)."""
    m = g.Module(T.dir + "lifecycle")
    rng = Rng(0x6C696665)  # "life"
    lm = LifecycleModel(T)
    tok, R, L = T.tok, lm.R, lm.L
    stages = enum_variants("lifecycle", "LifeStage")
    if stages != LIFE_STAGES:
        raise SystemExit(f"gen: LifeStage's variants changed: {stages}")
    src = rs.module_src("lifecycle")
    for name, ex in KLEIBER:
        if not re.search(rf"fn {name}\([^)]*\)[^{{]*\{{\s*allometric_scale\(body_mass_kg, constant, {re.escape(ex)}\)", src):
            raise SystemExit(f"gen: lifecycle::{name} is no longer allometric_scale at {ex}")

    masses = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-30, 0.02, 0.5, 1.0, 2.0, 10.0, 20.0, 40.0, 70.0,
                             5000.0, 1e30, 3e38, INF)]
    consts = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, 1.0, 10.0, 70.0, 200.0, 1e30, INF)]
    exps = [R(x) for x in (NAN, -INF, -1.0, -0.25, -0.0, 0.0, 0.25, 0.5, 0.667, 0.75, 1.0, 2.0, INF)]

    def allo_row(mass, c, e):
        m.row("lifecycle::allometric_scale", "C", [tok(mass), tok(c), tok(e)], [tok(lm.allometric(mass, c, e))])

    for i, mass in enumerate(masses):
        for j, e in enumerate(exps):
            for c in consts[(i + j) % 3::3]:
                allo_row(mass, c, e)
    for _ in range(300):
        allo_row(R(10.0 ** rng.uniform(-3.0, 4.0)), R(rng.uniform(0.0, 300.0)), R(rng.uniform(-1.0, 1.0)))
    for mass, c, e in ((40.0, 70.0, 0.75), (40.0, 70.0, 0.667)):
        allo_row(R(mass), R(c), R(e))

    for name, _ in KLEIBER:
        def k_row(mass, c):
            m.row(f"lifecycle::{name}", "C", [tok(mass), tok(c)], [tok(lm.kleiber(name, mass, c))])
        for i, mass in enumerate(masses):
            for c in consts[i % 2::2]:
                k_row(mass, c)
        for k in range(-40, 61):
            for c in (R(10.0), R(70.0), R(200.0)):
                k_row(R(2.0 ** (k / 2.0)), c)
        for _ in range(150):
            k_row(R(10.0 ** rng.uniform(-3.0, 4.0)), R(rng.uniform(0.0, 300.0)))
        for mass, c in ((0.02, 70.0), (70.0, 70.0), (10.0, 70.0), (20.0, 70.0), (0.02, 10.0), (5000.0, 10.0),
                        (0.02, 200.0), (5000.0, 200.0), (5000.0, 70.0), (70.0, 10.0), (70.0, 200.0), (0.0, 70.0),
                        (0.0, 10.0), (0.0, 200.0)):
            k_row(R(mass), R(c))

    # serde and Debug.
    for n in stages:
        m.row("lifecycle::LifeStage::to_json", "A", [g.e("LifeStage", n)], [g.s(f'"{n}"')])
        m.row("lifecycle::LifeStage::debug", "A", [g.e("LifeStage", n)], [g.s(n)])
    docs = [f'"{n}"'.encode() for n in stages] + [f'{{"{n}":null}}'.encode() for n in stages]
    docs += [b'"egg"', b'"Dead"', b"0", b'{"Adult":0}', b"null", b'["Elder"]', b' "Deceased" ', b'"Larva"', b'""']
    for doc in docs:
        try:
            k = serde_unit(json_value(doc), stages)
        except JsonRefused:
            k = None
        m.row("lifecycle::LifeStage::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if k is None else g.e("LifeStage", stages[k])])

    # The M4 exit's scenario: Kleiber's law and a lifetime's heartbeats across body sizes (C), over masses 2^(k/2)
    # from 2^-6 to 2^13 kg and a few animals' (a mouse's 20 g to an elephant's 5 t).
    for mass in [R(2.0 ** (k / 2.0)) for k in range(-12, 27)] + [L(x) for x in ("0.02", "0.5", "5.0", "70.0", "500.0",
                                                                               "5000.0")]:
        m.row("lifecycle::scenario::kleiber", "C", [tok(mass)], [tok(x) for x in kleiber_scenario(lm, mass)])
    return m


# ── circadian (M5 part 1) ──
#
# circadian.rs read as text: CircadianClock::new sets 24.0, 0.0 and 0.7 (generated, src/circadian_data.cyr);
# activity_level is 1 for Cathemeral and for a period that is not finite and positive, else phase = TAU·(hour −
# offset)/period (TAU and PI Rust's f32 constants, the nearest of 2π and π), raw cos(phase − PI) (Diurnal), its negation
# (Nocturnal) or −cos(2·phase) (Crepuscular), cos correctly rounded (MPFR), and the result (1 − amplitude) + amplitude·
# (raw + 1)·0.5; drive_modifier is the activity, or 1 + (1 − activity)·amplitude for the rest drive;
# zeitgeber_correction is 0 for a period that is not finite and positive, else the light's lead over the clock wrapped
# once into [−half, half) when it is within a period of it (the fast path), else by rem_euclid (Rust's `%`, C's exact
# fmod, then + period when negative), times the clamped rate. Both wraps are transcribed: the reduction rounds twice
# where the single wrap rounds once, and they differ often (probe P2). No D11 change.

ACTIVITY_PATTERNS = ["Diurnal", "Nocturnal", "Crepuscular", "Cathemeral"]
CLOCK_FIELDS = ["pattern", "period_hours", "phase_offset", "amplitude"]


class CircadianModel:
    """circadian.rs at one precision tier. A clock is (pattern index, period, offset, amplitude)."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def tau(self):
        return self.R(2.0 * math.pi)

    def pi(self):
        return self.R(math.pi)

    def new(self, k):
        lits = dict(ctor_literals("circadian", "CircadianClock", "new"))
        return (k, self.L(lits["period_hours"]), self.L(lits["phase_offset"]), self.L(lits["amplitude"]))

    def activity(self, clock, hour):
        R, L = self.R, self.L
        k, period, offset, amp = clock
        if k == 3:
            return L("1.0")
        if not (period == period and not math.isinf(period) and period > 0.0):
            return L("1.0")
        phase = R(R(self.tau() * R(hour - offset)) / period)
        if k == 0:
            raw = self.t.cos(R(phase - self.pi()))
        elif k == 1:
            raw = -self.t.cos(R(phase - self.pi()))
        elif k == 2:
            raw = -self.t.cos(R(L("2.0") * phase))
        else:
            return L("1.0")
        normalized = R(R(raw + L("1.0")) * L("0.5"))
        return R(R(L("1.0") - amp) + R(amp * normalized))

    def drive(self, clock, hour, rest):
        R, L = self.R, self.L
        a = self.activity(clock, hour)
        if rest:
            return R(L("1.0") + R(R(L("1.0") - a) * clock[3]))
        return a

    def rem_euclid(self, x, m):
        r = fmod(x, m)
        return self.R(r + m) if r < 0.0 else r

    def zeitgeber(self, current, light, period, rate):
        R, L = self.R, self.L
        if not (period == period and not math.isinf(period) and period > 0.0):
            return 0.0
        rate = rclamp(rate, 0.0, 1.0)
        half = R(period * L("0.5"))
        diff = R(light - current)
        if diff >= half:
            diff = R(diff - period)
        elif diff < -half:
            diff = R(diff + period)
        if diff < -half or diff >= half:
            diff = R(self.rem_euclid(R(diff + half), period) - half)
        return R(diff * rate)


def circadian_rows(T=T32):
    """circadian.rs (M5 part 1), the f32 tier: CircadianClock::new (A); activity_level and drive_modifier (C, cos) over
    the patterns, raw clocks (periods, offsets and amplitudes at their edges: NaN, ±inf, ±0, negative, past 1) and hours
    through the day and past it; zeitgeber_correction (B) over phases within a cycle, at and around ±half a period, a
    period and more apart, cumulative hours, and the period's and rate's edges; the serde codecs and Debug of
    ActivityPattern and CircadianClock (A)."""
    m = g.Module(T.dir + "circadian")
    rng = Rng(0x63697263)  # "circ"
    cm = CircadianModel(T)
    tok, R, L = T.tok, cm.R, cm.L
    pats = enum_variants("circadian", "ActivityPattern")
    if pats != ACTIVITY_PATTERNS:
        raise SystemExit(f"gen: ActivityPattern's variants changed: {pats}")
    if rs.struct_names(rs.module_src("circadian"), "CircadianClock") != CLOCK_FIELDS:
        raise SystemExit("gen: CircadianClock's fields changed")

    def ck_toks(ck):
        k, period, offset, amp = ck
        return [g.e("ActivityPattern", pats[k]), tok(period), tok(offset), tok(amp)]

    for k in range(4):
        m.row("circadian::CircadianClock::new", "A", [g.e("ActivityPattern", pats[k])], ck_toks(cm.new(k)))

    edge_hours = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 24.0, 30.0, 48.0, 1000.0, 1e30, INF)]
    day = [R(x / 4.0) for x in range(97)]
    for k in range(4):
        base = cm.new(k)
        for hour in day + edge_hours:
            m.row("circadian::CircadianClock::activity_level", "C", ck_toks(base) + [tok(hour)],
                  [tok(cm.activity(base, hour))])
    periods = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1.0, 12.42, 24.0, 30.0, 1e30, INF)]
    offsets = [R(x) for x in (NAN, -6.0, 0.0, 3.0, 25.0)]
    amps = [R(x) for x in (NAN, -1.0, 0.0, 0.3, 0.7, 1.0, 2.0)]
    hours = [R(x) for x in (0.0, 3.0, 6.0, 9.5, 12.0, 18.0, 23.75, 100.0)]
    i = 0
    for k in range(4):
        for period in periods:
            for offset in offsets:
                for amp in amps:
                    i += 1
                    hour = hours[i % len(hours)]
                    ck = (k, period, offset, amp)
                    m.row("circadian::CircadianClock::activity_level", "C", ck_toks(ck) + [tok(hour)],
                          [tok(cm.activity(ck, hour))])
    for _ in range(300):
        ck = (rng.int(0, 3), R(rng.uniform(1.0, 48.0)), R(rng.uniform(-12.0, 12.0)), R(rng.unit()))
        hour = R(rng.uniform(-24.0, 72.0))
        m.row("circadian::CircadianClock::activity_level", "C", ck_toks(ck) + [tok(hour)], [tok(cm.activity(ck, hour))])

    for k in range(4):
        base = cm.new(k)
        for hour in [R(x / 2.0) for x in range(49)] + edge_hours:
            for rest in (0, 1):
                m.row("circadian::CircadianClock::drive_modifier", "C", ck_toks(base) + [tok(hour), g.i(rest)],
                      [tok(cm.drive(base, hour, rest))])
    for _ in range(200):
        ck = (rng.int(0, 3), R(rng.uniform(1.0, 48.0)), R(rng.uniform(-12.0, 12.0)), R(rng.uniform(-0.5, 1.5)))
        hour, rest = R(rng.uniform(-24.0, 72.0)), rng.int(0, 1)
        m.row("circadian::CircadianClock::drive_modifier", "C", ck_toks(ck) + [tok(hour), g.i(rest)],
              [tok(cm.drive(ck, hour, rest))])

    def z_row(cur, light, period, rate):
        m.row("circadian::zeitgeber_correction", "B", [tok(cur), tok(light), tok(period), tok(rate)],
              [tok(cm.zeitgeber(cur, light, period, rate))])

    zperiods = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1.0, 24.0, 30.0, 3e38, INF)]
    zrates = [R(x) for x in (NAN, -1.0, 0.0, 0.2, 1.0, 2.0)]
    phases = [R(x) for x in (NAN, -INF, -30.0, -0.0, 0.0, 1.0, 2.0, 12.0, 23.0, 50.0, 1000.0, 1e30, INF)]
    for i, period in enumerate(zperiods):
        for j, cur in enumerate(phases):
            for light in phases[(i + j) % 3::3]:
                z_row(cur, light, period, zrates[(i + j) % len(zrates)])
    for period in (R(24.0), R(30.0), R(1.0), R(7.0)):
        half = R(period * 0.5)
        for d in [half, -half, T.next_down(half), T.next_up(half), T.next_down(-half), T.next_up(-half),
                  period, -period, R(period * 1.5), R(-period * 1.5), R(period * 2.5), R(period * 100.0)]:
            for cur in (R(0.0), R(3.0), R(1000.0)):
                z_row(cur, R(cur + d), period, R(1.0))
    for _ in range(400):
        period = R(rng.uniform(1.0, 48.0))
        z_row(R(rng.uniform(0.0, period)), R(rng.uniform(0.0, period)), period, R(rng.unit()))
    for _ in range(300):
        z_row(R(rng.uniform(0.0, 100000.0)), R(rng.uniform(0.0, 100000.0)), R(24.0), R(rng.unit()))
    for cur, light, period, rate in ((2.0, 0.0, 24.0, 0.2), (0.0, 2.0, 24.0, 0.2), (23.0, 1.0, 24.0, 1.0),
                                     (0.0, 50.0, 24.0, 1.0), (50.0, 0.0, 24.0, 1.0), (1000.0, 1.0, 24.0, 1.0),
                                     (0.0, 1.0, 0.0, 0.2)):
        z_row(R(cur), R(light), R(period), R(rate))
    for i in range(200):
        z_row(R(3.0), R(i * R(0.73)), R(24.0), R(1.0))

    # serde and Debug.
    for n in pats:
        m.row("circadian::ActivityPattern::to_json", "A", [g.e("ActivityPattern", n)], [g.s(f'"{n}"')])
        m.row("circadian::ActivityPattern::debug", "A", [g.e("ActivityPattern", n)], [g.s(n)])
    docs = [f'"{n}"'.encode() for n in pats] + [f'{{"{n}":null}}'.encode() for n in pats]
    docs += [b'"diurnal"', b'"Arrhythmic"', b"0", b'{"Nocturnal":0}', b"null", b'["Crepuscular"]', b' "Cathemeral" ',
             b'""']
    for doc in docs:
        try:
            k = serde_unit(json_value(doc), pats)
        except JsonRefused:
            k = None
        m.row("circadian::ActivityPattern::from_json", "A", [g.sb(doc)],
              [g.err("Deserialize") if k is None else g.e("ActivityPattern", pats[k])])

    def ck_doc(ck):
        k, period, offset, amp = ck
        return (f'{{"pattern":"{pats[k]}","period_hours":{rs.json_float(period, T.width)},'
                f'"phase_offset":{rs.json_float(offset, T.width)},"amplitude":{rs.json_float(amp, T.width)}}}')

    seen = [cm.new(k) for k in range(4)] + [(0, NAN, INF, -0.0), (2, R(12.42), R(-3.5), F32_SUB), (1, R(1e30), 0.0, 2.0)]
    seen += [(rng.int(0, 3), R(rng.uniform(1.0, 48.0)), R(rng.uniform(-12.0, 12.0)), R(rng.unit())) for _ in range(12)]
    cdocs = []
    for ck in seen:
        m.row("circadian::CircadianClock::to_json", "A", ck_toks(ck), [g.s(ck_doc(ck))])
        v = ("struct", "CircadianClock", [("pattern", ("unit", pats[ck[0]])), ("period_hours", (T.ty, ck[1])),
                                          ("phase_offset", (T.ty, ck[2])), ("amplitude", (T.ty, ck[3]))])
        m.row("circadian::CircadianClock::debug", "A", ck_toks(ck),
              [g.s(rs.debug_render(v, False)), g.s(rs.debug_render(v, True))])
        if all(x == x and not math.isinf(x) for x in ck[1:]):
            cdocs.append(ck_doc(ck).encode())
    cdocs += [b'{"amplitude":0.7,"phase_offset":0,"period_hours":24,"pattern":"Diurnal"}', b'["Nocturnal",24,0,0.7]',
              b'["Nocturnal",24,0]', b'{"pattern":"Diurnal","period_hours":-24,"phase_offset":1e39,"amplitude":5}',
              b'{"pattern":{"Crepuscular":null},"period_hours":24,"phase_offset":-0,"amplitude":0.7}',
              b'{"pattern":"Lunar","period_hours":24,"phase_offset":0,"amplitude":0.7}',
              b'{"pattern":"Diurnal","period_hours":null,"phase_offset":0,"amplitude":0.7}',
              b'{"pattern":"Diurnal","period_hours":24,"phase_offset":0}',
              b'{"pattern":"Diurnal","period_hours":24,"phase_offset":0,"amplitude":0.7,"x":1}', b"{}", b"null"]
    for d in cdocs:
        out = None
        try:
            nodes = serde_struct(json_value(d), CLOCK_FIELDS)
        except JsonRefused:
            nodes = None
        if nodes is not None:
            k = serde_unit(nodes[0], pats)
            xs = [json_node_float(n, T.width) for n in nodes[1:]]
            if k is not None and None not in xs:
                out = ck_toks((k, xs[0], xs[1], xs[2]))
        m.row("circadian::CircadianClock::from_json", "A", [g.sb(d)], out or [g.err("Deserialize")])

    # The M5 exit's scenarios. The daily waveform (C): each pattern at three amplitudes, on Earth's day, with its peak
    # moved two hours later, and on a 30-hour planet, a sample a minute.
    for k, pat in enumerate(pats):
        for amp in ("0.7", "0.3", "1.0"):
            for period, offset in (("24.0", "0.0"), ("24.0", "2.0"), ("30.0", "0.0")):
                ck = (k, L(period), L(offset), L(amp))
                steps = int(float(period)) * 60
                ints, fls = waveform_scenario(cm, ck, steps)
                m.row("circadian::scenario::waveform", "C", [g.e("ActivityPattern", pat)] + [tok(x) for x in ck[1:]]
                      + [g.i(steps)], [g.i(x) for x in ints] + [tok(x) for x in fls])
    # Entrainment (T): free-running periods either side of 24 h at four rates, from the light's phase and from nine
    # hours past it, ten days a row for 120 days; then halving at rate 0.5 (B).
    light = L("6.0")
    for tau in ("23.0", "23.5", "24.0", "24.5", "25.0", "26.0", "28.0"):
        for rate in ("0.05", "0.1", "0.2", "0.3"):
            for phi0 in ("6.0", "15.0"):
                t, r, phi = L(tau), L(rate), L(phi0)
                for _ in range(12):
                    ins = [tok(t), tok(light), tok(r), tok(phi)]
                    for _ in range(10):
                        phi, c = entrain_day(cm, phi, light, t, r)
                    m.row("circadian::scenario::entrainment", "T", ins, [tok(phi), tok(c)])
    phi = L("2.0")
    for _ in range(4):
        ins = [tok(L("24.0")), tok(light), tok(L("0.5")), tok(phi)]
        phi, c = entrain_day(cm, phi, light, L("24.0"), L("0.5"))
        m.row("circadian::scenario::entrainment_day", "B", ins, [tok(phi), tok(c)])
    # The range of entrainment (B): the first periods past it, longer and shorter, at each rate.
    for rate in ("0.05", "0.1", "0.2", "0.3"):
        m.row("circadian::scenario::entrainment_range", "B", [tok(light), tok(L(rate))],
              [g.i(x) for x in entrainment_range(cm, light, L(rate))])
    return m


# ── migration (M5 part 2) ──
#
# migration.rs read as text: migratory_urge clamps food and temperature (Rust's clamp, a NaN passing), then by
# strategy: Sedentary 0; Obligate pulse·0.8 + 0.2; Facultative (1 − food)·0.6 + (1 − temperature)·0.4, clamped; Partial
# pulse·0.4 + ((1 − food)·0.3 + (1 − temperature)·0.3), clamped; Nomadic 1 − food, clamped; the pulse |sin(TAU·day /
# 365)|, sin correctly rounded (MPFR), TAU Rust's constant of the tier; a strategy that is no variant gives NaN (the
# port's rule for a match with no `_` arm). migration_energy_cost is 0 for a NaN or non-positive mass, else
# powf(mass, −0.3)·(0.4 if flying else 1)·(1 + headwind·0.5), the headwind clamped. season_from_day maps day % 365 to
# Winter (0–79), Spring (80–171), Summer (172–263), Autumn (264–354) and Winter. The day, a u16 in 1.2.0, is an i64
# saturated into u16's range (ADR 002 row 7). No D11 change.

MIGRATION_STRATEGIES = ["Obligate", "Facultative", "Partial", "Sedentary", "Nomadic"]
SEASONS = ["Spring", "Summer", "Autumn", "Winter"]
MIGRATION_PHASES = ["Resident", "PreMigration", "EnRoute", "Overwintering", "Returning"]
NAVIGATION_METHODS = ["SolarCompass", "StellarCompass", "Magnetoreception", "Landmarks", "SocialLearning"]
U16_MAX = 65535


def sat_u16(n):
    """A u16 held in an i64 (ADR 002 row 7): a value outside the range saturates into it."""
    return min(max(n, 0), U16_MAX)


class MigrationModel:
    """migration.rs at one precision tier."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def pulse(self, day):
        R = self.R
        phase = R(R(R(2.0 * math.pi) * R(float(day))) / self.L("365.0"))
        return abs(self.t.sin(phase))

    def urge(self, day, food, temp, k):
        R, L = self.R, self.L
        day = sat_u16(day)
        food, temp = rclamp(food, 0.0, 1.0), rclamp(temp, 0.0, 1.0)
        if k == 3:
            return 0.0
        if k == 0:
            return R(R(self.pulse(day) * L("0.8")) + L("0.2"))
        if k == 1:
            fs, cs = R(L("1.0") - food), R(L("1.0") - temp)
            return rclamp(R(R(fs * L("0.6")) + R(cs * L("0.4"))), 0.0, 1.0)
        if k == 2:
            seasonal = R(self.pulse(day) * L("0.4"))
            cond = R(R(R(L("1.0") - food) * L("0.3")) + R(R(L("1.0") - temp) * L("0.3")))
            return rclamp(R(seasonal + cond), 0.0, 1.0)
        if k == 4:
            return rclamp(R(L("1.0") - food), 0.0, 1.0)
        return NAN

    def cost(self, mass, flight, headwind):
        R, L = self.R, self.L
        if mass != mass or mass <= 0.0:
            return 0.0
        hw = rclamp(headwind, 0.0, 1.0)
        base = self.t.pow(mass, L("-0.3"))
        loc = L("0.4") if flight else L("1.0")
        return R(R(base * loc) * R(L("1.0") + R(hw * L("0.5"))))

    def season(self, day):
        d = sat_u16(day) % 365
        if d <= 79:
            return 3
        if d <= 171:
            return 0
        if d <= 263:
            return 1
        if d <= 354:
            return 2
        return 3


def migration_rows(T=T32):
    """migration.rs (M5 part 2), the f32 tier: migratory_urge (C, sin) for every strategy over the whole year, days past
    it and outside u16's range (saturated), food and temperature at their edges (NaN, ±inf, ±0, past [0, 1]) and draws;
    migration_energy_cost (C, powf) over masses, flight and headwinds at their edges; season_from_day (A) over every day
    and past the year; the serde codecs and Debug of MigrationStrategy, Season, MigrationPhase and NavigationMethod
    (A)."""
    m = g.Module(T.dir + "migration")
    rng = Rng(0x6D696772)  # "migr"
    mm = MigrationModel(T)
    tok, R, L = T.tok, mm.R, mm.L
    enums = {"MigrationStrategy": MIGRATION_STRATEGIES, "Season": SEASONS, "MigrationPhase": MIGRATION_PHASES,
             "NavigationMethod": NAVIGATION_METHODS}
    for name, want in enums.items():
        if enum_variants("migration", name) != want:
            raise SystemExit(f"gen: migration's {name} changed")

    def urge_row(day, food, temp, k):
        m.row("migration::migratory_urge", "C", [g.i(day), tok(food), tok(temp), g.e("MigrationStrategy",
              MIGRATION_STRATEGIES[k])], [tok(mm.urge(day, food, temp, k))])

    half = R(0.5)
    for k in (0, 2):
        for day in range(366):
            urge_row(day, half, half, k)
    for day in range(0, 366, 7):
        for k in (1, 3, 4):
            urge_row(day, half, half, k)
    edays = [-1, 0, 91, 182, 274, 364, 365, 366, 730, 1000, U16_MAX, U16_MAX + 1, 1 << 40]
    for day in edays:
        for k in range(5):
            urge_row(day, R(1.0), R(1.0), k)
            urge_row(day, R(0.1), R(0.2), k)
    unit = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.2, 0.5, 0.8, 0.9, 1.0, 2.0, INF)]
    for i, food in enumerate(unit):
        for j, temp in enumerate(unit):
            for k in (1, 2, 4):
                urge_row(edays[(i + j + k) % len(edays)], food, temp, k)
    for _ in range(300):
        urge_row(rng.int(0, 400), R(rng.unit()), R(rng.unit()), rng.int(0, 4))
    for day, food, temp, k in ((180, "0.9", "0.8", 1), (180, "0.1", "0.2", 1), (0, "0.9", "0.5", 4), (0, "0.1", "0.5", 4),
                               (270, "0.5", "0.3", 0)):
        urge_row(day, L(food), L(temp), k)

    def cost_row(mass, flight, hw):
        m.row("migration::migration_energy_cost", "C", [tok(mass), g.i(flight), tok(hw)], [tok(mm.cost(mass, flight, hw))])

    masses = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 1e-30, 0.02, 0.5, 1.0, 5.0, 70.0, 5000.0, 1e30, 3e38, INF)]
    hws = [R(x) for x in (NAN, -1.0, -0.0, 0.0, 0.3, 0.8, 1.0, 2.0, INF)]
    for i, mass in enumerate(masses):
        for j, hw in enumerate(hws):
            cost_row(mass, (i + j) % 2, hw)
        cost_row(mass, 7, R(0.3))
    for k in range(-40, 61):
        for flight in (0, 1):
            cost_row(R(2.0 ** (k / 2.0)), flight, R(0.3))
    for _ in range(200):
        cost_row(R(10.0 ** rng.uniform(-3.0, 4.0)), rng.int(0, 1), R(rng.unit()))
    for mass, flight, hw in ((1.0, 1, 0.0), (1.0, 0, 0.0), (1.0, 1, 0.8), (0.0, 1, 0.0), (5.0, 1, 0.3)):
        cost_row(R(mass), flight, R(hw))
    cost_row(NAN, 1, R(0.0))

    for day in list(range(366)) + [-1, 366, 444, 729, 730, U16_MAX, U16_MAX + 1, 1 << 40]:
        m.row("migration::season_from_day", "A", [g.i(day)], [g.e("Season", SEASONS[mm.season(day)])])

    # serde and Debug.
    for name, values in enums.items():
        for n in values:
            m.row(f"migration::{name}::to_json", "A", [g.e(name, n)], [g.s(f'"{n}"')])
            m.row(f"migration::{name}::debug", "A", [g.e(name, n)], [g.s(n)])
        docs = [f'"{n}"'.encode() for n in values] + [f'{{"{n}":null}}'.encode() for n in values]
        docs += [f'"{values[0].lower()}"'.encode(), b"0", f'{{"{values[1]}":0}}'.encode(), b"null",
                 f'["{values[2]}"]'.encode(), f' "{values[-1]}" '.encode(), b'"Unknown"', b'""']
        for doc in docs:
            try:
                k = serde_unit(json_value(doc), values)
            except JsonRefused:
                k = None
            m.row(f"migration::{name}::from_json", "A", [g.sb(doc)],
                  [g.err("Deserialize") if k is None else g.e(name, values[k])])

    # The M5 exit's scenario: the two-peak migration (C), each strategy over a year in middling, plentiful and poor
    # conditions.
    for k, st in enumerate(MIGRATION_STRATEGIES):
        for food, temp in (("0.5", "0.5"), ("1.0", "1.0"), ("0.1", "0.2")):
            ints, fls = two_peak_scenario(mm, k, L(food), L(temp))
            m.row("migration::scenario::two_peak", "C", [g.e("MigrationStrategy", st), tok(L(food)), tok(L(temp))],
                  [g.i(x) for x in ints] + [tok(x) for x in fls])
    return m


# ── bridge (M5 part 3) ──
#
# bridge.rs's eight conversions between other AGNOS crates' plain values and jantu's: a direction, an arrival radius
# (`sqrt`, correctly rounded, so class B), the canopy's concealment, food's pull, the temperature's bell curve (`exp`,
# class C), the rain's shelter urgency, the footstep parameters (a pair) and the alarm's intensity.


class BridgeModel:
    """bridge.rs at one precision tier."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width

    def L(self, text):
        return rs.decimal_to(text, self.w)

    def direction(self, pos, tgt):
        return [self.R(tgt[i] - pos[i]) for i in range(3)]

    def radius(self, spread, size):
        R = self.R
        n = sat_u32(size)
        if n == 0:
            return 0.0
        return R(spread * R(math.sqrt(R(float(n)))))

    def concealment(self, c):
        return self.R(rclamp(c, 0.0, 1.0) * self.L("0.8"))

    def foraging_weight(self, food):
        f = rclamp(food, 0.0, 1.0)
        return self.R(f * f)

    def activity_scale(self, temp):
        R, L = self.R, self.L
        if not (L("-10.0") <= temp <= L("50.0")):
            return 0.0
        diff = R(temp - L("22.0"))
        sigma = L("15.0")
        return self.t.exp(R(-R(diff * diff) / R(R(L("2.0") * sigma) * sigma)))

    def shelter_urgency(self, rate):
        if rate <= 0.0:
            return 0.0
        return rclamp(self.R(rate / self.L("25.0")), 0.0, 1.0)

    def footstep(self, speed, body):
        R, L = self.R, self.L
        if body <= 0.0:
            return 0.0, 0.0
        stride = R(body * L("2.0"))
        rate = R(speed / stride) if stride > 0.0 else 0.0
        return rate, rclamp(R(body / L("2.0")), 0.0, 1.0)

    def alarm_intensity(self, threat):
        t = rclamp(threat, 0.0, 1.0)
        return self.R(t * t)


def bridge_rows(T=T32):
    """bridge.rs (M5 part 3), the f32 tier: every conversion over its inputs' edges (NaN, ±inf, ±0, the smallest
    subnormal, the largest finite value, each cut-off and the binary32 values beside it), a sweep through its working
    range and draws; target_to_direction's three components each over the edge pairs; the arrival radius's group size
    an `i:` token, saturated into u32's range; temperature_to_activity_scale (C, exp) through −12 to 52 °C by eighths;
    the footstep pair as two outputs."""
    m = g.Module(T.dir + "bridge")
    rng = Rng(0x62726467)  # "brdg"
    bm = BridgeModel(T)
    tok, R, L = T.tok, bm.R, bm.L
    up, down = T.next_up, T.next_down

    edges = [NAN, -INF, -F32_MAX, R(-1.0), -0.0, 0.0, F32_SUB, R(0.5), R(1.0), R(3.0), F32_MAX, INF]
    for a in edges:
        for b in edges:
            pos, tgt = [a, b, a], [b, a, a]
            m.row("bridge::target_to_direction", "B", [tok(x) for x in pos + tgt],
                  [tok(x) for x in bm.direction(pos, tgt)])
    draws = [[R(rng.uniform(-100.0, 100.0)) for _ in range(6)] for _ in range(200)]
    for v in draws + [[0.0, 0.0, 0.0, 1.0, 0.0, 0.0]]:
        m.row("bridge::target_to_direction", "B", [tok(x) for x in v], [tok(x) for x in bm.direction(v[:3], v[3:])])

    def radius_row(spread, size):
        m.row("bridge::group_spread_to_arrival_radius", "B", [tok(spread), g.i(size)], [tok(bm.radius(spread, size))])

    spreads = [NAN, -INF, R(-1.0), -0.0, 0.0, F32_SUB, R(0.5), R(1.0), R(2.0), R(10.0), R(1e30), F32_MAX, INF]
    sizes = [-1, 0, 1, 2, 3, 4, 9, 100, (1 << 24) - 1, (1 << 24) + 1, U32_MAX, U32_MAX + 1, 1 << 40]
    for spread in spreads:
        for size in sizes:
            radius_row(spread, size)
    for size in range(65):
        radius_row(R(1.5), size)
    for _ in range(200):
        radius_row(R(rng.uniform(0.0, 50.0)), rng.int(0, 10000))
    radius_row(R(2.0), 4)
    radius_row(R(1.0), 0)

    unit_edges = [NAN, -INF, -F32_MAX, R(-1.0), -0.0, 0.0, F32_SUB, R(0.1), R(0.2), R(0.5), R(0.8), down(R(1.0)),
                  R(1.0), up(R(1.0)), R(2.0), F32_MAX, INF]
    sweep = [R(k / 256.0) for k in range(257)]
    for fn, f in (("canopy_to_concealment", bm.concealment), ("food_to_foraging_weight", bm.foraging_weight),
                  ("threat_to_alarm_intensity", bm.alarm_intensity)):
        for x in unit_edges + sweep + [R(rng.unit()) for _ in range(100)]:
            m.row(f"bridge::{fn}", "B", [tok(x)], [tok(f(x))])

    rain = [NAN, -INF, R(-1.0), -0.0, 0.0, F32_SUB, R(0.1), R(7.5), down(R(25.0)), R(25.0), up(R(25.0)), R(26.0),
            R(100.0), F32_MAX, INF]
    for x in rain + [R(k / 8.0) for k in range(241)] + [R(rng.uniform(0.0, 40.0)) for _ in range(100)]:
        m.row("bridge::precipitation_to_shelter_urgency", "B", [tok(x)], [tok(bm.shelter_urgency(x))])

    lo, hi, mid = L("-10.0"), L("50.0"), L("22.0")
    temps = [NAN, -INF, -F32_MAX, -0.0, 0.0, F32_SUB, -F32_SUB, lo, down(lo), up(lo), hi, down(hi), up(hi), mid,
             down(mid), up(mid), L("-10.1"), L("50.1"), L("18.0"), F32_MAX, INF]
    for x in temps + [R(k / 8.0) for k in range(-96, 417)] + [R(rng.uniform(-15.0, 55.0)) for _ in range(300)]:
        m.row("bridge::temperature_to_activity_scale", "C", [tok(x)], [tok(bm.activity_scale(x))])

    def footstep_row(speed, body):
        rate, impact = bm.footstep(speed, body)
        m.row("bridge::locomotion_to_footstep_params", "B", [tok(speed), tok(body)], [tok(rate), tok(impact)])

    speeds = [NAN, -INF, R(-1.0), -0.0, 0.0, F32_SUB, R(0.5), R(2.0), R(3.0), R(100.0), F32_MAX, INF]
    bodies = [NAN, -INF, R(-1.0), -0.0, 0.0, F32_SUB, R(1e-30), R(0.1), R(1.0), R(1.2), R(2.0), up(R(2.0)), R(3.0),
              R(1e30), F32_MAX, INF]
    for speed in speeds:
        for body in bodies:
            footstep_row(speed, body)
    for _ in range(200):
        footstep_row(R(rng.uniform(0.0, 20.0)), R(rng.uniform(0.0, 4.0)))
    for speed, body in ((2.0, 1.0), (2.0, 0.0), (3.0, 1.2)):
        footstep_row(R(speed), R(body))
    return m


# ── soorat (M6 part 1): SwarmField ──
#
# integration::soorat's density and velocity field, built by SwarmField::from_agents: the grid's axes by axis_cells
# (`ceil(extent / cell)`, at least one cell, None past MAX_CELLS or for a non-finite or inverted extent), the product
# capped at MAX_CELLS, then each agent paired by index binned by `as usize` after its `>= 0` checks; a cell's density
# counts its agents (`+= 1.0`), its velocity is the mean of theirs, and max_density folds `f32::max` from 0.


def soorat_max_cells():
    """SwarmField::MAX_CELLS, read from the spec's text."""
    for it, vals, _ in scalar_items():
        if it["path"].endswith("SwarmField::MAX_CELLS"):
            return vals[32]
    raise SystemExit("gen: SwarmField::MAX_CELLS not found")


class SooratModel:
    """integration::soorat at one precision tier."""

    def __init__(self, tier):
        self.t = tier
        self.R = tier.rnd
        self.w = tier.width
        self.max_cells = soorat_max_cells()

    def axis_cells(self, lo, hi, cell):
        """Rust's axis_cells: the cell count along one axis, or None."""
        R = self.R
        extent = R(hi - lo)
        if extent != extent or math.isinf(extent) or extent < 0.0:
            return None
        cells = rceil(R(extent / cell))
        if cells > float(self.max_cells):
            return None
        return max(as_usize(cells), 1)

    def from_agents(self, pos, vel, gmin, gmax, cell):
        """(nx, nz, cell_size, max_density, [(index, density, vx, vz)] of the occupied cells in index order); every
        other cell's density and velocity are +0."""
        R = self.R
        if cell != cell or math.isinf(cell) or not cell > 0.0:
            return 0, 0, cell, 0.0, []
        nx = self.axis_cells(gmin[0], gmax[0], cell)
        nz = self.axis_cells(gmin[1], gmax[1], cell)
        if nx is None or nz is None or nx * nz > self.max_cells:
            return 0, 0, cell, 0.0, []
        cells = {}
        for p, v in zip(pos, vel):
            fx = R(R(p[0] - gmin[0]) / cell)
            fz = R(R(p[1] - gmin[1]) / cell)
            if fx >= 0.0 and fz >= 0.0:
                ix, iz = as_usize(fx), as_usize(fz)
                if ix < nx and iz < nz:
                    d, sx, sz = cells.get(iz * nx + ix, (0.0, 0.0, 0.0))
                    cells[iz * nx + ix] = (R(d + 1.0), R(sx + v[0]), R(sz + v[1]))
        maxd = 0.0
        occupied = []
        for idx in sorted(cells):
            d, sx, sz = cells[idx]
            maxd = rmax(maxd, d)
            occupied.append((idx, d, R(sx / d), R(sz / d)))
        return nx, nz, cell, maxd, occupied


def soorat_rows(T=T32):
    """integration::soorat (M6 part 1), the f32 tier: SwarmField::from_agents (B) over cell sizes and bounds at their
    edges (NaN, ±inf, ±0, negative, the smallest subnormal, the largest finite, inverted, zero-extent), the MAX_CELLS
    cap and one past it on either axis and on the product, agents inside, on and past every edge and with non-finite
    positions or velocities, more positions than velocities and fewer, many agents in a cell, the Rust tests' and doc
    example's inputs, and draws. A row's inputs are the two counts, the bounds, the cell size, the positions and the
    velocities; its outputs are the dimensions, the cell size, max_density, the occupied cells' count, a flag that every
    other cell is +0 in density and velocity (the port checks it; always 1 here), then each occupied cell's index,
    density and mean velocity."""
    m = g.Module(T.dir + "soorat")
    SO_T[0] = T
    rng = Rng(0x736F6F72)  # "soor"
    sm = SooratModel(T)
    tok, R = T.tok, sm.R

    def row(pos, vel, gmin, gmax, cell):
        pos = [(R(a), R(b)) for a, b in pos]
        vel = [(R(a), R(b)) for a, b in vel]
        gmin, gmax, cell = (R(gmin[0]), R(gmin[1])), (R(gmax[0]), R(gmax[1])), R(cell)
        nx, nz, cs, maxd, occ = sm.from_agents(pos, vel, gmin, gmax, cell)
        ins = [g.i(len(pos)), g.i(len(vel))] + [tok(x) for x in (gmin[0], gmin[1], gmax[0], gmax[1], cell)]
        ins += [tok(x) for p in pos for x in p] + [tok(x) for v in vel for x in v]
        outs = [g.i(nx), g.i(nz), tok(cs), tok(maxd), g.i(len(occ)), g.i(1)]
        outs += [t for idx, d, vx, vz in occ for t in (g.i(idx), tok(d), tok(vx), tok(vz))]
        m.row("soorat::SwarmField::from_agents", "B", ins, outs)

    # The Rust tests' and the doc example's inputs.
    doc_pos, doc_vel = [(1.0, 1.0), (1.5, 0.5), (3.0, 3.0)], [(1.0, 0.0), (0.0, 1.0), (-1.0, 0.0)]
    row(doc_pos, doc_vel, (0.0, 0.0), (4.0, 4.0), 2.0)
    row([(1.0, 1.0), (1.5, 1.5), (5.0, 5.0)], doc_vel, (0.0, 0.0), (10.0, 10.0), 2.0)
    row([], [], (0.0, 0.0), (10.0, 10.0), 2.0)
    row([], [], (0.0, 0.0), (10.0, 10.0), 0.0)
    row([(-5.0, 1.0), (1.0, -0.5), (-100.0, -100.0), (11.0, 1.0)], [(1.0, 1.0)] * 4, (0.0, 0.0), (10.0, 10.0), 2.0)
    row([(NAN, 1.0), (1.0, INF), (1.0, 1.0)], [(2.0, 0.0)] * 3, (0.0, 0.0), (4.0, 4.0), 2.0)
    row([(0.5, 0.5), (1.5, 1.5), (3.0, 3.0)], [(2.0, 0.0), (0.0, 4.0), (-1.0, -1.0)], (0.0, 0.0), (4.0, 4.0), 2.0)
    row([(1.0, 1.0)], [(0.0, 0.0)], (0.0, 0.0), (1e6, 1e6), 1e-3)
    row([], [], (0.0, 0.0), (2048.0, 2048.0), 1.0)
    row([], [], (0.0, 0.0), (F32_MAX, 1.0), 1.0)
    for gmin, gmax, cell in (((0.0, 0.0), (10.0, 10.0), NAN), ((0.0, 0.0), (10.0, 10.0), INF),
                             ((0.0, 0.0), (10.0, 10.0), -1.0), ((10.0, 0.0), (0.0, 10.0), 1.0),
                             ((NAN, 0.0), (10.0, 10.0), 1.0), ((-INF, 0.0), (10.0, 10.0), 1.0)):
        row([(1.0, 1.0)], [(0.0, 0.0)], gmin, gmax, cell)
    row([(0.0, 0.0)], [(1.0, 0.0)], (0.0, 0.0), (0.0, 4.0), 2.0)
    row([(1.0, 1.0)], [(0.5, -0.5)], (0.0, 0.0), (4.0, 4.0), 2.0)

    # Cell sizes × bounds at their edges, the doc example's agents.
    cells = [NAN, -INF, INF, -1.0, -0.0, 0.0, F32_SUB, 0.5, 2.0, 3.0, F32_MAX]
    bounds = [((0.0, 0.0), (10.0, 10.0)), ((10.0, 0.0), (0.0, 10.0)), ((NAN, 0.0), (10.0, 10.0)),
              ((-INF, 0.0), (10.0, 10.0)), ((0.0, 0.0), (0.0, 4.0)), ((0.0, 0.0), (INF, 1.0)),
              ((-5.0, -5.0), (5.0, 5.0)), ((0.0, 0.0), (F32_MAX, 1.0)), ((-F32_MAX, 0.0), (F32_MAX, 1.0)),
              ((0.0, -0.0), (-0.0, 0.0))]
    for cell in cells:
        for gmin, gmax in bounds:
            row(doc_pos, doc_vel, gmin, gmax, cell)

    # Agents at every edge of a 5 × 5 grid of 2 m cells: the minimum (and −0, and a negative subnormal, whose offset
    # rounds to −0), each cell boundary, just inside the maximum, on it and past it, and non-finite.
    below = T.next_down(R(10.0))
    edge = [(0.0, 0.0), (-0.0, -0.0), (-F32_SUB, 1.0), (1.0, -F32_SUB), (2.0, 2.0), (T.next_down(R(2.0)), 2.0),
            (below, below), (10.0, 5.0), (5.0, 10.0), (10.0, 10.0), (-1.0, 5.0), (5.0, -1.0), (NAN, 5.0),
            (5.0, NAN), (INF, 5.0), (-INF, 5.0), (5.0, INF), (F32_MAX, 5.0), (-F32_MAX, 5.0), (4.0, 4.0)]
    evel = [(1.0, -1.0), (2.0, 0.5), (NAN, 0.0), (0.0, INF), (-3.0, 3.0)]
    row(edge, [evel[k % len(evel)] for k in range(len(edge))], (0.0, 0.0), (10.0, 10.0), 2.0)
    for k, p in enumerate(edge):
        row([p], [(1.5, -2.5)], (0.0, 0.0), (10.0, 10.0), 2.0)
        row([p, (1.0, 1.0)], [(1.5, -2.5), (0.5, 0.5)], (-0.0, 0.0), (10.0, 10.0), 2.0)
    # More positions than velocities, and fewer: the extra entries ignored.
    row(doc_pos, doc_vel[:1], (0.0, 0.0), (4.0, 4.0), 2.0)
    row(doc_pos[:1], doc_vel, (0.0, 0.0), (4.0, 4.0), 2.0)
    # Many agents in one cell: the density counts each, the velocity is the mean of the sum in order.
    many = [(R(0.25 + k / 1024.0), R(0.75 - k / 2048.0)) for k in range(400)]
    mvel = [(R(math.sin(k)), R(k / 7.0 - 20.0)) for k in range(400)]
    row(many, mvel, (0.0, 0.0), (1.0, 1.0), 1.0)
    row(many, mvel, (0.0, 0.0), (2.0, 2.0), 0.5)

    # The MAX_CELLS cap: 2048 × 2048 exactly (agents at the first and last cells and past the last), a 2049th row or
    # column, one axis of exactly MAX_CELLS cells with the other one cell, one past it, and a product past the cap.
    capped = [(0.0, 0.0), (2047.5, 2047.5), (2048.0, 0.0), (0.0, 2048.0), (1024.0, 1024.0)]
    cvel = [(1.0, 2.0), (3.0, 4.0), (5.0, 6.0), (7.0, 8.0), (-1.0, -1.0)]
    row(capped, cvel, (0.0, 0.0), (2048.0, 2048.0), 1.0)
    row(capped, cvel, (0.0, 0.0), (2049.0, 2048.0), 1.0)
    row(capped, cvel, (0.0, 0.0), (2048.0, 2049.0), 1.0)
    row([(4194303.5, 0.0), (0.0, 0.0)], [(1.0, 1.0), (2.0, 2.0)], (0.0, 0.0), (4194304.0, 0.0), 1.0)
    row([(0.0, 0.0)], [(1.0, 1.0)], (0.0, 0.0), (4194305.0, 0.0), 1.0)
    row([(0.0, 0.0)], [(1.0, 1.0)], (0.0, 0.0), (0.0, 4194305.0), 1.0)
    row([(0.0, 0.0)], [(1.0, 1.0)], (0.0, 0.0), (4096.0, 4096.0), 1.0)
    row([(0.0, 0.0)], [(1.0, 1.0)], (0.0, 0.0), (2048.0, 2048.0), T.next_down(R(1.0)))

    # Draws: grids of up to 60 m a side in cells of 0.25 to 8 m, up to 30 agents within 10 m of the grid.
    for _ in range(150):
        mn = (rng.uniform(-50.0, 50.0), rng.uniform(-50.0, 50.0))
        ext = (rng.uniform(0.0, 60.0) if rng.int(0, 9) else 0.0, rng.uniform(0.0, 60.0) if rng.int(0, 9) else 0.0)
        mx = (mn[0] + ext[0], mn[1] + ext[1])
        cell = rng.uniform(0.25, 8.0)
        n = rng.int(0, 30)
        pos = [(rng.uniform(mn[0] - 10.0, mx[0] + 10.0), rng.uniform(mn[1] - 10.0, mx[1] + 10.0)) for _ in range(n)]
        nv = n if rng.int(0, 4) else rng.int(0, 30)
        vel = [(rng.uniform(-3.0, 3.0), rng.uniform(-3.0, 3.0)) for _ in range(nv)]
        row(pos, vel, mn, mx, cell)

    soorat_eq_rows(m)
    soorat_codec_rows(m)
    soorat_clone_rows(m)
    soorat_lossy_eq_rows(m)
    SO_T[0] = T32
    return m


# soorat's values for the equality, JSON and Debug rows (M6 parts 2 and 3), at the f32 tier. An AgentViz is (position,
# heading, state bytes, speed, alertness); a TerritoryRegion (center x, center z, radius, owner word, strength); a
# SocialNode (id, x, z, rank, role bytes), its id as given (saturated on construction); a SocialEdge (from, to,
# relation bytes, strength); a MigrationPath (waypoints, timestamps, label bytes); an AgentField, a TerritoryMap a list;
# a SocialGraph (nodes, edges); a SwarmField (density, velocity pairs, (nx, nz) words, cell size, max density).
SO_FIELDS = {"AgentField": ["agents"], "AgentViz": ["position", "heading", "state", "speed", "alertness"],
             "TerritoryMap": ["territories"], "TerritoryRegion": ["center", "radius", "owner_id", "strength"],
             "MigrationPath": ["waypoints", "timestamps", "label"], "SocialGraph": ["nodes", "edges"],
             "SocialNode": ["id", "position", "rank", "role"], "SocialEdge": ["from", "to", "relation", "strength"],
             "SwarmField": ["density", "velocity", "dimensions", "cell_size", "max_density"]}
U64_MASK = (1 << 64) - 1


def so_fields_checked():
    """SO_FIELDS against the spec's struct declarations."""
    src = rs.module_src("integration/soorat")
    for ty, names in SO_FIELDS.items():
        if rs.struct_names(src, ty) != names:
            raise SystemExit(f"gen: soorat's {ty} fields changed")


# The tier the soorat helpers below build their values, tokens, JSON and Debug at: soorat_rows sets it for its run.
SO_T = [T32]


def so_viz(px, py, pz, hx, hy, hz, state, speed, alert):
    R = SO_T[0].rnd
    return (tuple(R(x) for x in (px, py, pz)), tuple(R(x) for x in (hx, hy, hz)), state, R(speed), R(alert))


def so_region(cx, cz, r, owner, st):
    R = SO_T[0].rnd
    return (R(cx), R(cz), R(r), owner, R(st))


def so_node(i, px, pz, rank, role):
    R = SO_T[0].rnd
    return (i, R(px), R(pz), R(rank), role)


def so_edge(f, t, rel, st):
    return (f, t, rel, SO_T[0].rnd(st))


def so_path(wps, ts, label):
    R = SO_T[0].rnd
    return ([tuple(R(x) for x in w) for w in wps], [R(t) for t in ts], label)


def so_list_toks(xs, item_toks):
    return [g.i(len(xs))] + [t for x in xs for t in item_toks(x)]


def so_viz_toks(v):
    tok = SO_T[0].tok
    return [tok(x) for x in v[0] + v[1]] + [g.sb(v[2]), tok(v[3]), tok(v[4])]


def so_region_toks(r):
    tok = SO_T[0].tok
    return [tok(r[0]), tok(r[1]), tok(r[2]), g.i(r[3]), tok(r[4])]


def so_node_toks(n):
    tok = SO_T[0].tok
    return [g.i(n[0]), tok(n[1]), tok(n[2]), tok(n[3]), g.sb(n[4])]


def so_edge_toks(e):
    return [g.i(e[0]), g.i(e[1]), g.sb(e[2]), SO_T[0].tok(e[3])]


def so_path_toks(pth):
    tok = SO_T[0].tok
    wps, ts, label = pth
    return [g.i(len(wps))] + [tok(x) for w in wps for x in w] + [g.i(len(ts))] + [tok(x) for x in ts] + [g.sb(label)]


def so_graph_toks(gr):
    return so_list_toks(gr[0], so_node_toks) + so_list_toks(gr[1], so_edge_toks)


def so_swarm_toks(sf):
    tok = SO_T[0].tok
    d, vel, dims, cs, md = sf
    return ([g.i(dims[0]), g.i(dims[1]), tok(cs), tok(md), g.i(len(d))] + [tok(x) for x in d] + [g.i(len(vel))]
            + [tok(x) for p in vel for x in p])


def so_feq(a, b):
    return all(x == y for x, y in zip(a, b))


def so_teq(a, b):
    """Two texts as Rust compares the Strings they stand for: `String::from_utf8_lossy` of each (2.0.1, audit J4)."""
    return rs.from_utf8_lossy(a) == rs.from_utf8_lossy(b)


def so_viz_eq(a, b):
    return so_feq(a[0], b[0]) and so_feq(a[1], b[1]) and so_teq(a[2], b[2]) and a[3] == b[3] and a[4] == b[4]


def so_region_eq(a, b):
    return a[0] == b[0] and a[1] == b[1] and a[2] == b[2] and a[3] == b[3] and a[4] == b[4]


def so_node_eq(a, b):
    return sat_u32(a[0]) == sat_u32(b[0]) and a[1] == b[1] and a[2] == b[2] and a[3] == b[3] and so_teq(a[4], b[4])


def so_edge_eq(a, b):
    return sat_u32(a[0]) == sat_u32(b[0]) and sat_u32(a[1]) == sat_u32(b[1]) and so_teq(a[2], b[2]) and a[3] == b[3]


def so_list_eq(a, b, item_eq):
    return len(a) == len(b) and all(item_eq(x, y) for x, y in zip(a, b))


def so_path_eq(a, b):
    return so_list_eq(a[0], b[0], so_feq) and so_list_eq(a[1], b[1], lambda x, y: x == y) and so_teq(a[2], b[2])


def so_graph_eq(a, b):
    return so_list_eq(a[0], b[0], so_node_eq) and so_list_eq(a[1], b[1], so_edge_eq)


def so_values():
    """The values the equality and codec rows share, by type."""
    R, up = SO_T[0].rnd, SO_T[0].next_up
    v0 = so_viz(1.0, 0.0, 2.0, 1.0, 0.0, 0.0, b"Foraging", 1.5, 0.3)
    v4 = so_viz(1.0, 0.0, 2.0, 1.0, 0.0, 0.0, b"Fleeing", 1.5, 0.3)
    v3 = so_viz(NAN, 0.0, 2.0, 1.0, 0.0, 0.0, b"Foraging", 1.5, 0.3)
    vizs = [v0, so_viz(1.0, 0.0, 2.0, 1.0, 0.0, 0.0, b"Foraging", 1.5, 0.3),
            so_viz(1.0, 0.0, 2.0, 1.0, -0.0, 0.0, b"Foraging", 1.5, 0.3), v3, v4,
            so_viz(1.0, 0.0, 2.0, 1.0, 0.0, 0.0, b"", 1.5, 0.3),
            so_viz(1.0, 0.0, 2.0, 1.0, 0.0, 0.0, b"Forag\xc3\xa9", 1.5, 0.3),
            so_viz(1.0, 0.0, 2.0, 1.0, 0.0, 0.0, b"\xff\xfe", 1.5, 0.3),
            so_viz(1.0, 0.0, 2.0, 1.0, 0.0, 0.0, b"Foraging", up(R(1.5)), 0.3),
            so_viz(1.0, 0.0, 2.0, 1.0, 0.0, 0.0, b"Foraging", 1.5, NAN)]
    fields = [[], [v0], [v0, v4], [v4, v0], [v3], [v0, v0]]
    r0 = so_region(50.0, 50.0, 20.0, 0, 0.8)
    r3 = so_region(50.0, 50.0, 20.0, 7, 0.8)
    r4 = so_region(50.0, 50.0, NAN, 0, 0.8)
    regions = [r0, so_region(50.0, 50.0, 20.0, 0, 0.8), so_region(50.0, 50.0, 20.0, u64_word((1 << 64) - 1), 0.8), r3,
               r4, so_region(-0.0, 50.0, 20.0, 0, 0.8), so_region(0.0, 50.0, 20.0, 0, 0.8),
               so_region(50.0, 50.0, 20.0, 0, up(R(0.8)))]
    maps = [[], [r0], [r0, r3], [r3, r0], [r4]]
    wp = [(0.0, 0.0, 0.0), (100.0, 0.0, 50.0)]
    paths = [so_path(wp, [0.0, 0.5], b"caribou"), so_path(wp, [0.0, 0.5], b"caribou"),
             so_path(wp, [0.0, 0.5], b"arctic tern"), so_path(wp, [0.0], b"caribou"),
             so_path([(NAN, 0.0, 0.0)], [0.0], b"caribou"), so_path([], [], b""),
             so_path([(-0.0, 0.0, 0.0), (100.0, 0.0, 50.0)], [0.0, 0.5], b"caribou")]
    n0 = so_node(0, 0.0, 0.0, 1.0, b"Alpha")
    n1 = so_node(1, 1.0, 0.0, 0.5, b"Beta")
    n5 = so_node(0, 0.0, 0.0, NAN, b"Alpha")
    nodes = [n0, n1, so_node(1 << 40, 0.0, 0.0, 1.0, b"Alpha"), so_node(U32_MAX, 0.0, 0.0, 1.0, b"Alpha"),
             so_node(-1, 0.0, 0.0, 1.0, b"Alpha"), n5, so_node(0, 0.0, 0.0, 1.0, b"")]
    e0 = so_edge(0, 1, b"Dominance", 0.9)
    edges = [e0, so_edge(1, 2, b"Affiliation", 0.5), so_edge(0, 1, b"Dominance", NAN),
             so_edge(1 << 33, 1, b"Dominance", 0.9), so_edge(U32_MAX, 1, b"Dominance", 0.9), so_edge(0, 1, b"Kin", 0.9)]
    graphs = [([n0, n1], [e0]), ([n0, n1], [e0]), ([n0, n1], []), ([n1, n0], [e0]), ([n5], [])]
    return {"AgentViz": vizs, "AgentField": fields, "TerritoryRegion": regions, "TerritoryMap": maps,
            "MigrationPath": paths, "SocialNode": nodes, "SocialEdge": edges, "SocialGraph": graphs}


SO_TOKS = {"AgentViz": so_viz_toks, "AgentField": lambda xs: so_list_toks(xs, so_viz_toks),
           "TerritoryRegion": so_region_toks, "TerritoryMap": lambda xs: so_list_toks(xs, so_region_toks),
           "MigrationPath": so_path_toks, "SocialNode": so_node_toks, "SocialEdge": so_edge_toks,
           "SocialGraph": so_graph_toks, "SwarmField": so_swarm_toks}
SO_EQ = {"AgentViz": so_viz_eq, "AgentField": lambda a, b: so_list_eq(a, b, so_viz_eq),
         "TerritoryRegion": so_region_eq, "TerritoryMap": lambda a, b: so_list_eq(a, b, so_region_eq),
         "MigrationPath": so_path_eq, "SocialNode": so_node_eq, "SocialEdge": so_edge_eq, "SocialGraph": so_graph_eq}


def soorat_eq_rows(m):
    """M6 part 2, appended: the derived PartialEq of soorat's eight other types (A), each over every ordered pair of a
    few values: equal ones, a field an ulp or a sign of zero apart (−0 equals +0), a NaN field (unequal even to
    itself), another text (byte for byte: UTF-8 and bytes that are not UTF-8, stored as given), another length or
    order, and ids past u32's range (saturated on construction, so equal to u32::MAX's; ADR 002 row 7) or a u64 owner's
    whole word (row 8). A value's tokens: AgentViz its position's and heading's three `g:` each, its state `s:`, its
    speed and alertness; TerritoryRegion its center's two, radius, `i:` owner word and strength; SocialNode `i:` id,
    position's two, rank, `s:` role; SocialEdge `i:` from and to, `s:` relation, strength; a list `i:` its count then
    its items; MigrationPath its waypoints (a count, three each), its timestamps (a count, one each) and `s:` label."""
    values = so_values()
    for name in ("AgentViz", "AgentField", "TerritoryRegion", "TerritoryMap", "MigrationPath", "SocialNode",
                 "SocialEdge", "SocialGraph"):
        toks, eq = SO_TOKS[name], SO_EQ[name]
        for a in values[name]:
            for b in values[name]:
                m.row(f"soorat::{name}::eq", "A", toks(a) + toks(b), [g.i(1 if eq(a, b) else 0)])


# ── soorat's JSON and Debug (M6 part 3) ──


def so_jf(x):
    return rs.json_float(x, SO_T[0].width)


def so_jarr(xs):
    return "[" + ",".join(so_jf(x) for x in xs) + "]"


def so_jtext(raw):
    return json_str(rs.from_utf8_lossy(raw))


def so_json(name, v):
    """serde_json's text of a soorat value."""
    if name == "AgentViz":
        return (f'{{"position":{so_jarr(v[0])},"heading":{so_jarr(v[1])},"state":{so_jtext(v[2])},'
                f'"speed":{so_jf(v[3])},"alertness":{so_jf(v[4])}}}')
    if name == "AgentField":
        return '{"agents":[' + ",".join(so_json("AgentViz", x) for x in v) + "]}"
    if name == "TerritoryRegion":
        return (f'{{"center":{so_jarr(v[:2])},"radius":{so_jf(v[2])},"owner_id":{v[3] & U64_MASK},'
                f'"strength":{so_jf(v[4])}}}')
    if name == "TerritoryMap":
        return '{"territories":[' + ",".join(so_json("TerritoryRegion", x) for x in v) + "]}"
    if name == "MigrationPath":
        return ('{"waypoints":[' + ",".join(so_jarr(w) for w in v[0]) + '],"timestamps":' + so_jarr(v[1])
                + ',"label":' + so_jtext(v[2]) + "}")
    if name == "SocialNode":
        return (f'{{"id":{sat_u32(v[0])},"position":{so_jarr(v[1:3])},"rank":{so_jf(v[3])},'
                f'"role":{so_jtext(v[4])}}}')
    if name == "SocialEdge":
        return (f'{{"from":{sat_u32(v[0])},"to":{sat_u32(v[1])},"relation":{so_jtext(v[2])},'
                f'"strength":{so_jf(v[3])}}}')
    if name == "SocialGraph":
        return ('{"nodes":[' + ",".join(so_json("SocialNode", x) for x in v[0]) + '],"edges":['
                + ",".join(so_json("SocialEdge", x) for x in v[1]) + "]}")
    d, vel, dims, cs, md = v
    return ('{"density":' + so_jarr(d) + ',"velocity":[' + ",".join(so_jarr(p) for p in vel) + ']'
            + f',"dimensions":[{dims[0] & U64_MASK},{dims[1] & U64_MASK}],"cell_size":{so_jf(cs)},'
            + f'"max_density":{so_jf(md)}}}')


def so_dbg_floats(xs):
    return ("list", [(SO_T[0].ty, x) for x in xs])


def so_debug_value(name, v):
    """rs.debug_render's description of a soorat value: Rust's derived Debug of it."""
    def text(raw):
        return ("str", rs.from_utf8_lossy(raw))
    if name == "AgentViz":
        return ("struct", name, [("position", so_dbg_floats(v[0])), ("heading", so_dbg_floats(v[1])),
                                 ("state", text(v[2])), ("speed", (SO_T[0].ty, v[3])), ("alertness", (SO_T[0].ty, v[4]))])
    if name == "AgentField":
        return ("struct", name, [("agents", ("list", [so_debug_value("AgentViz", x) for x in v]))])
    if name == "TerritoryRegion":
        return ("struct", name, [("center", so_dbg_floats(v[:2])), ("radius", (SO_T[0].ty, v[2])),
                                 ("owner_id", ("int", v[3] & U64_MASK)), ("strength", (SO_T[0].ty, v[4]))])
    if name == "TerritoryMap":
        return ("struct", name, [("territories", ("list", [so_debug_value("TerritoryRegion", x) for x in v]))])
    if name == "MigrationPath":
        return ("struct", name, [("waypoints", ("list", [so_dbg_floats(w) for w in v[0]])),
                                 ("timestamps", so_dbg_floats(v[1])), ("label", text(v[2]))])
    if name == "SocialNode":
        return ("struct", name, [("id", ("int", sat_u32(v[0]))), ("position", so_dbg_floats(v[1:3])),
                                 ("rank", (SO_T[0].ty, v[3])), ("role", text(v[4]))])
    if name == "SocialEdge":
        return ("struct", name, [("from", ("int", sat_u32(v[0]))), ("to", ("int", sat_u32(v[1]))),
                                 ("relation", text(v[2])), ("strength", (SO_T[0].ty, v[3]))])
    if name == "SocialGraph":
        return ("struct", name, [("nodes", ("list", [so_debug_value("SocialNode", x) for x in v[0]])),
                                 ("edges", ("list", [so_debug_value("SocialEdge", x) for x in v[1]]))])
    d, vel, dims, cs, md = v
    return ("struct", name, [("density", so_dbg_floats(d)), ("velocity", ("list", [so_dbg_floats(p) for p in vel])),
                             ("dimensions", ("list", [("int", dims[0] & U64_MASK), ("int", dims[1] & U64_MASK)])),
                             ("cell_size", (SO_T[0].ty, cs)), ("max_density", (SO_T[0].ty, md))])


def so_read(name, node):
    """A soorat value read from a document's node by serde's derive (json_value's tree), or None; texts as UTF-8 bytes,
    ids and owner as read (in range), the owner and dimensions as u64 words."""
    def floats(x, n=None):
        if not isinstance(x, list) or (n is not None and len(x) != n):
            return None
        xs = [json_node_float(e, SO_T[0].width) for e in x]
        return None if None in xs else xs

    def text(x):
        return x.encode("utf-8") if isinstance(x, str) and is_utf8_text(x) else None

    def items(x, item):
        if not isinstance(x, list):
            return None
        out = [item(e) for e in x]
        return None if any(e is None for e in out) else out

    nodes = serde_struct(node, SO_FIELDS[name])
    if nodes is None:
        return None
    if name == "AgentViz":
        pos, head, st = floats(nodes[0], 3), floats(nodes[1], 3), text(nodes[2])
        sp, al = json_node_float(nodes[3], SO_T[0].width), json_node_float(nodes[4], SO_T[0].width)
        if None in (pos, head, st, sp, al):
            return None
        return (tuple(pos), tuple(head), st, sp, al)
    if name in ("AgentField", "TerritoryMap"):
        return items(nodes[0], lambda e: so_read("AgentViz" if name == "AgentField" else "TerritoryRegion", e))
    if name == "TerritoryRegion":
        c, r, o, st = floats(nodes[0], 2), json_node_float(nodes[1], SO_T[0].width), json_node_uint(nodes[2], 64), \
            json_node_float(nodes[3], SO_T[0].width)
        if None in (c, r, o, st):
            return None
        return (c[0], c[1], r, u64_word(o), st)
    if name == "MigrationPath":
        wps, ts, lab = items(nodes[0], lambda e: floats(e, 3)), floats(nodes[1]), text(nodes[2])
        if None in (wps, ts, lab):
            return None
        return ([tuple(w) for w in wps], ts, lab)
    if name == "SocialNode":
        i, pos, rank, role = json_node_uint(nodes[0], 32), floats(nodes[1], 2), json_node_float(nodes[2], SO_T[0].width), \
            text(nodes[3])
        if None in (i, pos, rank, role):
            return None
        return (i, pos[0], pos[1], rank, role)
    if name == "SocialEdge":
        f, t, rel, st = json_node_uint(nodes[0], 32), json_node_uint(nodes[1], 32), text(nodes[2]), \
            json_node_float(nodes[3], SO_T[0].width)
        if None in (f, t, rel, st):
            return None
        return (f, t, rel, st)
    if name == "SocialGraph":
        ns, es = items(nodes[0], lambda e: so_read("SocialNode", e)), items(nodes[1], lambda e: so_read("SocialEdge", e))
        if ns is None or es is None:
            return None
        return (ns, es)
    d, vel = floats(nodes[0]), items(nodes[1], lambda e: floats(e, 2))
    dims = nodes[2] if isinstance(nodes[2], list) and len(nodes[2]) == 2 else None
    dims = None if dims is None else [json_node_uint(e, 64) for e in dims]
    cs, md = json_node_float(nodes[3], SO_T[0].width), json_node_float(nodes[4], SO_T[0].width)
    if d is None or vel is None or dims is None or None in dims or cs is None or md is None:
        return None
    return (d, [tuple(p) for p in vel], (u64_word(dims[0]), u64_word(dims[1])), cs, md)


def so_finite(x):
    """1 when every float of a value is finite (its document then reads back), recursively."""
    if isinstance(x, float):
        return x == x and not math.isinf(x)
    if isinstance(x, (list, tuple)):
        return all(so_finite(e) for e in x)
    return True


def so_canon(name, v):
    """A value as the port stores it: ids saturated into u32's range (the read value's normal form)."""
    if name == "SocialNode":
        return (sat_u32(v[0]),) + tuple(v[1:])
    if name == "SocialEdge":
        return (sat_u32(v[0]), sat_u32(v[1])) + tuple(v[2:])
    if name == "SocialGraph":
        return ([so_canon("SocialNode", n) for n in v[0]], [so_canon("SocialEdge", e) for e in v[1]])
    return v


def so_codec_values():
    """The codec rows' values (the equality rows', texts over every escaping branch, non-finite floats, and
    SwarmFields built raw), shared with the clone rows (2.0.1)."""
    R = SO_T[0].rnd
    values = so_values()
    texts = [b'say "hi" \\ there', b"tab\there\nnewline\r\x01\x1f\x7f", "café ́ \U0001f600 ‍  ".encode(),
             b"Forag\xff\xc0\xe2\x82 bad", b"", b"\xf0\x9f\x98"]
    values["AgentViz"] = values["AgentViz"] + [
        so_viz(INF, -INF, 1e-7, 3e38, F32_SUB, -0.0, t, 1e-5, 123456.75) for t in texts]
    values["SocialNode"] = values["SocialNode"] + [so_node(5, 0.25, -0.25, 0.5, t) for t in texts[:3]]
    values["SocialEdge"] = values["SocialEdge"] + [so_edge(3, 4, t, INF) for t in texts[:3]]
    values["TerritoryRegion"] = values["TerritoryRegion"] + [so_region(1e-7, 1e16, INF, u64_word(1 << 63), -0.0)]
    sm = SooratModel(SO_T[0])

    def built(pos, vel, gmin, gmax, cell):
        nx, nz, cs, maxd, occ = sm.from_agents([(R(a), R(b)) for a, b in pos], [(R(a), R(b)) for a, b in vel],
                                               (R(gmin[0]), R(gmin[1])), (R(gmax[0]), R(gmax[1])), R(cell))
        d, v = [0.0] * (nx * nz), [(0.0, 0.0)] * (nx * nz)
        for idx, dd, vx, vz in occ:
            d[idx], v[idx] = dd, (vx, vz)
        return (d, v, (nx, nz), cs, maxd)

    values["SwarmField"] = [
        built([(1.0, 1.0), (1.5, 0.5), (3.0, 3.0)], [(1.0, 0.0), (0.0, 1.0), (-1.0, 0.0)], (0.0, 0.0), (4.0, 4.0), 2.0),
        built([(1.0, 1.0)], [(0.5, -0.5)], (0.0, 0.0), (4.0, 4.0), 2.0),
        built([], [], (0.0, 0.0), (10.0, 10.0), 0.0), built([], [], (0.0, 0.0), (10.0, 10.0), NAN),
        built([(0.5, 0.5), (1.5, 1.5)], [(2.0, 0.0), (0.0, 4.0)], (0.0, 0.0), (0.0, 4.0), 2.0),
        ([R(1.0), R(2.0), R(0.5)], [(R(0.1), NAN)], (5, 7), R(2.0), R(2.0)),
        ([], [], (u64_word(U64_MASK), 0), INF, -0.0)]
    return values


def soorat_codec_rows(m):
    """M6 part 3, appended: each of the nine types' serde_json text (`to_json`), Rust's derived Debug in both forms
    (`debug`: `{:?}` then `{:#?}`), and serde's read (`from_json`) of documents: every finite value's own text (each
    reads back to the same value), its sequence form, unknown members, and refusals (a missing field, a wrong type, a
    null float, an array of the wrong length, an id past u32 or negative or a float, a text that is not a string).
    Values as the equality rows', plus texts over every escaping branch (JSON and Debug), non-finite floats (written
    `null`, which no reader takes back, as in Rust) and SwarmFields built raw, their dimensions not matching their
    lists (Rust's derive does not check them either). A from_json row's output is the value's tokens, ids saturated."""
    so_fields_checked()
    values = so_codec_values()
    for name in ("AgentViz", "AgentField", "TerritoryRegion", "TerritoryMap", "MigrationPath", "SocialNode",
                 "SocialEdge", "SocialGraph", "SwarmField"):
        toks = SO_TOKS[name]
        docs = []
        for v in values[name]:
            doc = so_json(name, v)
            m.row(f"soorat::{name}::to_json", "A", toks(v), [g.s(doc)])
            dv = so_debug_value(name, v)
            m.row(f"soorat::{name}::debug", "A", toks(v), [g.s(rs.debug_render(dv, False)),
                                                           g.s(rs.debug_render(dv, True))])
            if so_finite(v) and doc.encode() not in docs:
                docs.append(doc.encode())
        docs += SO_DOCS[name]
        for doc in docs:
            try:
                got = so_read(name, json_value(doc))
            except JsonRefused:
                got = None
            m.row(f"soorat::{name}::from_json", "A", [g.sb(doc)],
                  [g.err("Deserialize")] if got is None else toks(so_canon(name, got)))


def soorat_clone_rows(m):
    """2.0.1 part 2 (audit S2), appended: Rust's derived Clone of the eight soorat types that own blocks (A), over the
    codec rows' values: the clone's tokens are its source's as the port stores it (ids saturated), bit for bit, NaN
    payloads, −0 and texts that are not UTF-8 included. The harness reads the clone after dropping its source."""
    values = so_codec_values()
    for name in ("AgentViz", "AgentField", "TerritoryMap", "MigrationPath", "SocialNode", "SocialEdge",
                 "SocialGraph", "SwarmField"):
        toks = SO_TOKS[name]
        for v in values[name]:
            m.row(f"soorat::{name}::clone", "A", toks(v), toks(so_canon(name, v)))


def soorat_lossy_eq_rows(m):
    """2.0.1 part 3 (audit J4), appended: the derived PartialEq of the four types with a text, over every ordered pair of
    texts that are not UTF-8 or write the same String: a lone 0xFF or 0xFE, U+FFFD's own bytes, two ill-formed
    bytes, a cut three- or four-byte sequence (one U+FFFD each), and plain `x`. Equal exactly when their
    `String::from_utf8_lossy` Strings are (A)."""
    texts = [b"x\xff", b"x\xfe", "x\ufffd".encode(), b"x\xff\xff", b"x", b"x\xe2\x82", b"x\xf0\x9f\x98"]
    shapes = {"AgentViz": lambda t: so_viz(1.0, 0.0, 2.0, 1.0, 0.0, 0.0, t, 1.5, 0.3),
              "SocialNode": lambda t: so_node(5, 0.25, -0.25, 0.5, t),
              "SocialEdge": lambda t: so_edge(3, 4, t, 0.5),
              "MigrationPath": lambda t: so_path([(1.0, 2.0, 3.0)], [0.5], t)}
    for name, make in shapes.items():
        toks, eq = SO_TOKS[name], SO_EQ[name]
        for a in texts:
            for b in texts:
                va, vb = make(a), make(b)
                m.row(f"soorat::{name}::eq", "A", toks(va) + toks(vb), [g.i(1 if eq(va, vb) else 0)])


# Hand-written documents per type: the sequence form, members in another order, unknown members, and refusals.
SO_DOCS = {
    "AgentViz": [b'[[1,0,2],[1,0,0],"Foraging",1.5,0.3]',
                 b'{"state":"Resting","alertness":0,"speed":0,"heading":[0,0,1],"position":[0,0,0],"x":[1,2]}',
                 b'{"position":[1,0],"heading":[1,0,0],"state":"a","speed":1,"alertness":1}',
                 b'{"position":[1,0,2],"heading":[1,0,0],"state":7,"speed":1,"alertness":1}',
                 b'{"position":[1,0,2],"heading":[1,0,0],"state":"a","speed":null,"alertness":1}',
                 b'{"position":[1,0,2],"heading":[1,0,0],"state":"a","speed":1}',
                 b'{"position":[1,0,2],"heading":[1,0,0],"state":"\\u00e9\\n\\ud83d\\ude00","speed":1e39,"alertness":-1}',
                 b'{"position":[1,0,2],"heading":[1,0,0],"state":"a","speed":1,"alertness":1,"speed":2}', b"null",
                 b"[]"],
    "AgentField": [b'{"agents":[]}', b'[[]]', b'{"agents":[[[1,0,2],[1,0,0],"Foraging",1.5,0.3]]}', b'{"agents":{}}',
                   b'{"agents":[{"position":[1,0,2]}]}', b'{"agents":null}', b"{}", b'{"agents":[],"extra":true}'],
    "TerritoryRegion": [b'[[50,50],20,0,0.8]', b'{"center":[1,2],"radius":3,"owner_id":18446744073709551615,"strength":1}',
                        b'{"center":[1,2],"radius":3,"owner_id":18446744073709551616,"strength":1}',
                        b'{"center":[1,2],"radius":3,"owner_id":-1,"strength":1}',
                        b'{"center":[1,2],"radius":3,"owner_id":1.0,"strength":1}',
                        b'{"center":[1,2,3],"radius":3,"owner_id":1,"strength":1}',
                        b'{"center":[1,2],"radius":"3","owner_id":1,"strength":1}'],
    "TerritoryMap": [b'{"territories":[]}', b'{"territories":[[[0,0],1,2,0.5],{"center":[1,1],"radius":1,"owner_id":0,'
                     b'"strength":1}]}', b'{"territories":[[0,0]]}', b'{"territories":7}'],
    "MigrationPath": [b'{"waypoints":[],"timestamps":[],"label":""}', b'[[[1,2,3]],[0.5,0.75],"tern"]',
                      b'{"waypoints":[[1,2]],"timestamps":[],"label":"x"}',
                      b'{"waypoints":[[1,2,3]],"timestamps":[null],"label":"x"}',
                      b'{"waypoints":[[1,2,3]],"timestamps":[0],"label":["x"]}',
                      b'{"label":"\\"q\\"","timestamps":[1e-45],"waypoints":[[0,-0,1e38]]}',
                      b'{"waypoints":[[1,2,3]],"timestamps":[0]}'],
    "SocialNode": [b'[0,[0,0],1,"Alpha"]', b'{"id":4294967295,"position":[1,2],"rank":0.5,"role":"Beta"}',
                   b'{"id":4294967296,"position":[1,2],"rank":0.5,"role":"Beta"}',
                   b'{"id":-1,"position":[1,2],"rank":0.5,"role":"Beta"}',
                   b'{"id":1e3,"position":[1,2],"rank":0.5,"role":"Beta"}',
                   b'{"id":1,"position":[1,2],"rank":0.5,"role":null}'],
    "SocialEdge": [b'[0,1,"Dominance",0.9]', b'{"from":4294967295,"to":0,"relation":"Kin","strength":0}',
                   b'{"from":0,"to":4294967296,"relation":"Kin","strength":0}',
                   b'{"to":1,"from":0,"strength":1,"relation":"","unused":{"a":[1,2]}}',
                   b'{"from":0,"to":1,"relation":"Kin"}'],
    "SocialGraph": [b'{"nodes":[],"edges":[]}', b'[[[0,[0,0],1,"Alpha"]],[[0,0,"Self",1]]]',
                    b'{"nodes":[[0,[0,0],1,"Alpha"]],"edges":[[0,1,"Kin"]]}', b'{"nodes":[],"edges":{}}',
                    b'{"edges":[],"nodes":[]}'],
    "SwarmField": [b'{"density":[],"velocity":[],"dimensions":[0,0],"cell_size":2,"max_density":0}',
                   b'{"density":[1,2,3],"velocity":[[0,0]],"dimensions":[9,9],"cell_size":1,"max_density":3}',
                   b'[[1],[[0.5,-0.5]],[1,1],2,1]',
                   b'{"density":[1],"velocity":[[0,0,0]],"dimensions":[1,1],"cell_size":1,"max_density":1}',
                   b'{"density":[1],"velocity":[[0,0]],"dimensions":[1],"cell_size":1,"max_density":1}',
                   b'{"density":[1],"velocity":[[0,0]],"dimensions":[18446744073709551615,1],"cell_size":1,'
                   b'"max_density":1}',
                   b'{"density":[1],"velocity":[[0,0]],"dimensions":[-1,1],"cell_size":1,"max_density":1}',
                   b'{"density":[null],"velocity":[],"dimensions":[1,1],"cell_size":1,"max_density":1}',
                   b'{"density":[],"velocity":[],"dimensions":[0,0],"cell_size":null,"max_density":0}'],
}


# ── the M3 exit: reference scenarios ──
#
# Port plan §6.2's scenarios for M3's modules, scripted over the port's functions in a fixed order and pinned as rows
# appended to each module's file (so the earlier rows stay as they are); the suites assert the literature's properties
# in both tiers. Each script's own arithmetic (a distance, a deposit) is rounded at the tier's precision like the rest.
# - Hamilton's rule (Hamilton 1964; Haldane's "two brothers or eight cousins"; Sherman 1977's alarm calls): the
#   smallest integer benefit that pays at a cost, and the smallest group that makes an alarm call pay.
# - Emotional contagion (Hatfield, Cacioppo & Rapson 1993): a group on a line, each tick every creature taking the
#   aggregate pressure of all the others' emotions (emotional_influence by distance, aggregate_pressure), the transfer
#   at its effective susceptibility (its arousal its own intensity), amplifying a matching emotion, adopting a stronger
#   one, or eroding its own; updates are synchronous, in index order.
# - Pheromone choice and quorum (Goss et al. 1989, Deneubourg et al. 1990's double bridge; Seeley & Visscher 2004,
#   Franks et al. 2003's quorum): ants choose a branch by path_selection_probability, deposit in proportion to the
#   choice over the branch's length, and both trails evaporate; scouts recruit (integer logistic growth) until
#   quorum_reached.


def haldane_threshold(km, r, c, limit=1000):
    """The smallest integer benefit 0 … limit for which Hamilton's rule pays at cost c, or -1."""
    for b in range(limit + 1):
        if km.hamilton(r, km.R(float(b)), c):
            return b
    return -1


def alarm_threshold(km, r, sr, pl, limit=10000):
    """The smallest group size 0 … limit for which should_alarm_call pays, or -1."""
    for n in range(limit + 1):
        if km.alarm(r, n, sr, pl):
            return n
    return -1


def hatfield_tick(cm, group, rng):
    """One synchronous tick of the contagion script over group, a list of (x, rank, base, state, intensity)."""
    R = cm.R
    new = []
    for j, (xj, rj, bj, sj, ij) in enumerate(group):
        infl = []
        for i, (xi, ri, _, si, ii) in enumerate(group):
            if i != j:
                infl.append((cm.influence(ii, ri, abs(R(xi - xj)), rng), si))
        s, total = cm.aggregate(infl)
        t = cm.transfer(total, cm.effective(cm.susc_new(bj, rj, ij)), 1 if s == sj else 0)
        if s == sj:
            sj2, ij2 = sj, rclamp(R(ij + t), 0.0, 1.0)
        elif t > ij:
            sj2, ij2 = s, t
        else:
            sj2, ij2 = sj, rclamp(R(ij - t), 0.0, 1.0)
        new.append((xj, rj, bj, sj2, ij2))
    return new


def hatfield_line(src_rank, src_state, src_i, others, other_rank, n=8, gap=5.0):
    """A group on a line gap apart, the source at 0."""
    group = [(0.0, src_rank, 0.7, src_state, src_i)]
    for k in range(1, n):
        group.append((gap * k, other_rank, 0.7, others[0], others[1]))
    return group


def bridge_tick(sw, st, q, ls, ll, rate):
    """One tick of the double bridge from st = (short trail, long trail): (short, long, the short branch's share)."""
    R, L = sw.R, sw.L
    s, l = st
    p = sw.path(s, [s, l])
    s = R(s + R(R(p * q) / ls))
    l = R(l + R(R(R(L("1.0") - p) * q) / ll))
    return sw.evaporate(s, rate), sw.evaporate(l, rate), p


def quorum_tick(total, v, a, b):
    """Scouts at the site after a tick: one more found, and v·(total − v)·a / (total·b) recruited, capped at total."""
    return min(total, v + 1 + (v * (total - v) * a) // (total * b))


def quorum_time(sw, total, start, a, b, th, limit=1000):
    """The first tick 0 … limit at which the scouts reach quorum, or -1."""
    v = start
    for t in range(limit + 1):
        if sw.quorum(v, total, th):
            return t
        v = quorum_tick(total, v, a, b)
    return -1


# ── the M4 exit: reference scenarios ──
#
# Port plan §6.2's scenarios for M4's modules, as the M3 exit's: scripts over the port's functions in a fixed order,
# their own arithmetic rounded at the tier's precision, pinned as rows appended to each module's file; the suites assert
# the literature's properties in both tiers. Part 1:
# - The hawk–dove ESS (Maynard Smith & Price 1973): replicator dynamics on hawk_dove_payoff, p += dt·p·(1 − p)·(w_H −
#   w_D) with w the expected payoffs against the population, converging to hawk_dove_ess's V/C (1 when V ≥ C).
# - The bourgeois ESS (Maynard Smith & Parker 1976): owner and intruder equally likely; a resident convention's mean
#   payoff (bourgeois_payoff) against a hawk mutant's and a dove mutant's (hawk_dove_payoff against the convention's
#   moves), and the mixed ESS population's mean.
# - The war of attrition with assessment (Enquist & Leimar 1983): war_of_attrition_duration between strengths
#   (1 ± d)/2, shortening as the asymmetry d grows.
# - The producer–scrounger game (Barnard & Sibly 1981; Vickery et al. 1991): the producer keeps producer_payoff, each
#   scrounger takes an equal part of every find's remainder, (1 − f)·G·(1 − share)/(f·G + 1); the equilibrium is the
#   first scrounger fraction k/1000 at which producing pays as well, Vickery's 1 − share − 1/G.
# - Kleiber's law (Kleiber 1932) and the invariant heartbeats of a lifetime (Levine 1997): the metabolic rate, the
#   mass-specific rate and heart_rate_bpm × estimated_lifespan_years across body sizes.
# - Zahavi's handicap (Zahavi 1975; Grafen 1990): a male of condition c shows the display k/100 that maximises w ×
#   attractiveness − display_cost; costlier for a male in poor condition, the display rises with condition.
# Part 2, the foraging group:
# - Optimal diet (MacArthur & Pianka 1966; Charnov 1976's prey model): prey types ranked by profitability (stable),
#   each added while should_pursue finds it more profitable than the diet's rate so far, Σλe / (1 + Σλh).
# - The marginal value theorem (Charnov 1976): a patch whose intake decays by d a tick; the forager leaves at the first
#   tick at which should_leave_patch finds the marginal rate no better than the average including travel, G/(τ + t).
# - Giving-up densities (Brown 1988) on the landscape of fear (Laundré, Hernández & Altendorf 2001): at each place,
#   perceived_risk, then giving_up_density at that risk (a metabolic cost of 0.1, a quality of 10) and
#   fear_foraging_efficiency at a hunger.
# - Holling's type II (1959): functional_response_type2 at the half-saturation density 1/(a·h), a thousand times it
#   and a thousandth of it, against the ceiling 1/h and the linear a·n.


def hd_tick(gm, p, v, c, dt):
    """One replicator step of the hawk share p: (the new share, w_H − w_D at p)."""
    R, L = gm.R, gm.L
    q = R(L("1.0") - p)
    wh = R(R(p * gm.payoff(1, 1, v, c)) + R(q * gm.payoff(1, 0, v, c)))
    wd = R(R(p * gm.payoff(0, 1, v, c)) + R(q * gm.payoff(0, 0, v, c)))
    diff = R(wh - wd)
    return R(p + R(R(R(dt * p) * q) * diff)), diff


def bourgeois_scenario(gm, v, c):
    """[the convention's mean payoff, a hawk mutant's, a dove mutant's, the mixed ESS population's mean]."""
    R, L = gm.R, gm.L
    half = L("0.5")
    wb = R(R(gm.bourgeois(1, v) + gm.bourgeois(0, v)) * half)
    whm = R(R(gm.payoff(1, 0, v, c) + gm.payoff(1, 1, v, c)) * half)
    wdm = R(R(gm.payoff(0, 0, v, c) + gm.payoff(0, 1, v, c)) * half)
    p = gm.ess(v, c)
    q = R(L("1.0") - p)
    wh = R(R(p * gm.payoff(1, 1, v, c)) + R(q * gm.payoff(1, 0, v, c)))
    wd = R(R(p * gm.payoff(0, 1, v, c)) + R(q * gm.payoff(0, 0, v, c)))
    return [wb, whm, wdm, R(R(p * wh) + R(q * wd))]


def attrition_scenario(gm, v, k):
    """The contest's duration between strengths (1 + d)/2 and (1 − d)/2, d = k/10."""
    R, L = gm.R, gm.L
    d = R(R(float(k)) / L("10.0"))
    return gm.attrition(v, R(R(L("1.0") + d) * L("0.5")), R(R(L("1.0") - d) * L("0.5")))


def scrounger_equilibrium(gm, share, group):
    """The first k in 0 … 1000 at which a producer does as well as a scrounger at scrounger fraction k/1000, or -1."""
    R, L = gm.R, gm.L
    gf = R(float(group))
    for k in range(1001):
        f = R(R(float(k)) / L("1000.0"))
        n = R(gf * f)
        scr = R(R(R(R(L("1.0") - f) * gf) * R(L("1.0") - share)) / R(n + L("1.0")))
        if gm.producer(share, group, f) >= scr:
            return k
    return -1


def kleiber_scenario(lm, mass):
    """[the basal metabolic rate (constant 70), the mass-specific rate, heart rate (200) × lifespan (10)]."""
    R = lm.R
    bmr = lm.kleiber("basal_metabolic_rate", mass, R(70.0))
    beats = R(lm.kleiber("heart_rate_bpm", mass, R(200.0)) * lm.kleiber("estimated_lifespan_years", mass, R(10.0)))
    return [bmr, R(bmr / mass), beats]


def handicap_scenario(mm, c, w):
    """(the display k/100 that maximises w·attractiveness − display_cost at condition c, the first of equals; the net)."""
    R, L = mm.R, mm.L
    best, bk = None, -1
    rest = L("0.5")
    for k in range(101):
        d = R(R(float(k)) / L("100.0"))
        net = R(R(w * mm.attractiveness((c, d, rest, rest, rest))) - mm.display_cost(d, c))
        if best is None or net > best:
            best, bk = net, k
    return bk, best


def diet_scenario(fm, types):
    """(the number of prey types in the optimal diet, its rate) for types [(e, h, λ)]."""
    R, L = fm.R, fm.L
    prof = [fm.profitability(e, h) for e, h, _ in types]
    order = []
    for i in range(len(types)):
        j = len(order)
        while j > 0 and prof[order[j - 1]] < prof[i]:
            j -= 1
        order.insert(j, i)
    num, den, rate, k = 0.0, L("1.0"), 0.0, 0
    for i in order:
        e, h, lam = types[i]
        if not fm.pursue(e, h, rate):
            break
        num = R(num + R(lam * e))
        den = R(den + R(lam * h))
        rate = R(num / den)
        k += 1
    return k, rate


def mvt_scenario(fm, r0, d, tau, limit=100000):
    """(the tick the forager leaves the patch, the average rate then), or (-1, 0)."""
    R, L = fm.R, fm.L
    keep = R(L("1.0") - d)
    r, g = r0, 0.0
    for t in range(1, limit + 1):
        g = R(g + r)
        r = R(r * keep)
        avg = R(g / R(tau + R(float(t))))
        if fm.leave(r, avg):
            return t, avg
    return -1, 0.0


def fear_scenario(fm, lm, pd, cover, dist, hunger):
    """[the perceived risk, the giving-up density there, the foraging efficiency]."""
    L = fm.L
    risk = lm.risk(pd, cover, dist)
    return [risk, fm.gud(risk, L("0.1"), L("10.0")), lm.efficiency(risk, hunger)]


def holling_scenario(cm, a, h):
    """[n½ = 1/(a·h), f(n½)·h, f(1000·n½)·h, f(n½/1000) / (a·n½/1000)]."""
    R, L = cm.R, cm.L
    nh = R(L("1.0") / R(a * h))
    lo = R(nh / L("1000.0"))
    return [nh, R(cm.holling(nh, a, h) * h), R(cm.holling(R(nh * L("1000.0")), a, h) * h),
            R(cm.holling(lo, a, h) / R(a * lo))]


# ── the M5 exit: reference scenarios ──
#
# Port plan §6.2's scenarios for M5's modules, as the M3 and M4 exits': scripts over the port's functions in a fixed
# order, their own arithmetic rounded at the tier's precision, pinned as rows appended to each module's file; the suites
# assert the literature's properties in both tiers.
# - The daily activity waveform (Aschoff 1966; Daan & Aschoff 1975): a clock's activity_level at every minute of its
#   period, hour k/60; its peaks and troughs on the cycle, its mean, highest and lowest. A diurnal clock peaks once at
#   noon, a nocturnal one at midnight, a crepuscular one twice, at dawn and dusk; a cathemeral one is flat.
# - Entrainment to a light cycle (Aschoff 1965; Pittendrigh & Daan 1976): a clock of free-running period τ meets the
#   light each day at its own phase φ; zeitgeber_correction pulls φ toward the light's phase, then a day of free run
#   moves φ at the next dawn by 24 − τ. φ is never reduced, so the correction's full wrap carries a clock that slips.
#   The clock entrains when the drift is within the correction's reach, |24 − τ| < rate·τ/2, settling where the two
#   cancel, φ* = light + (24 − τ)/rate (the phase angle of entrainment); past that range it free-runs, slipping.
# - The two-peak migration (Gwinner 1977, 1996; Berthold 1996): migratory_urge on each day of a year; its peaks and
#   troughs on the cycle, its mean, and the mean in each season of season_from_day. The obligate urge (Zugunruhe)
#   peaks twice, at the spring and autumn passages, and bottoms at the solstices.


def cyc_extrema(vals):
    """The peaks and troughs of a cyclic series, as index lists: a peak rises from its predecessor and is not below its
    successor, a trough falls from its predecessor and is not above its successor; a flat run counts once, at its
    start, and a constant series has neither."""
    n = len(vals)
    peaks, troughs = [], []
    for k in range(n):
        prev, here, nxt = vals[k - 1], vals[k], vals[(k + 1) % n]
        if here > prev and here >= nxt:
            peaks.append(k)
        if here < prev and here <= nxt:
            troughs.append(k)
    return peaks, troughs


def waveform_scenario(cm, clock, steps):
    """A clock's activity at hours k/60, k = 0 … steps − 1: ([peaks, the first peak's k, troughs, the first trough's k],
    each −1 when there is none, [the mean (a sum from +0 over the count), the highest, the lowest])."""
    R, L = cm.R, cm.L
    vals = [cm.activity(clock, R(R(float(k)) / L("60.0"))) for k in range(steps)]
    peaks, troughs = cyc_extrema(vals)
    total, hi, lo = 0.0, vals[0], vals[0]
    for v in vals:
        total = R(total + v)
        if v > hi:
            hi = v
        if v < lo:
            lo = v
    ints = [len(peaks), peaks[0] if peaks else -1, len(troughs), troughs[0] if troughs else -1]
    return ints, [R(total / R(float(steps))), hi, lo]


def entrain_day(cm, phi, light, tau, rate):
    """One day of the entrainment script: the correction at dawn, then the free run's 24 − τ. (The new phase, the
    correction.)"""
    R, L = cm.R, cm.L
    c = cm.zeitgeber(phi, light, tau, rate)
    return R(R(phi + c) + R(L("24.0") - tau)), c


def entrains(cm, tau, light, rate, days=365):
    """1 when a clock started at the light's phase moves no more than 0.001 h on the last of days, else 0."""
    R, L = cm.R, cm.L
    phi = prev = light
    for _ in range(days):
        prev = phi
        phi, _ = entrain_day(cm, phi, light, tau, rate)
    return 1 if abs(R(phi - prev)) <= L("0.001") else 0


def entrainment_range(cm, light, rate):
    """[the first k in 1 … 80 at which τ = 24 + k/10 fails to entrain, the first at which τ = 24 − k/10 does], each −1
    when none fails."""
    R, L = cm.R, cm.L
    out = []
    for sign in (1, -1):
        first = -1
        for k in range(1, 81):
            step = R(R(float(k)) / L("10.0"))
            tau = R(L("24.0") + step) if sign == 1 else R(L("24.0") - step)
            if not entrains(cm, tau, light, rate):
                first = k
                break
        out.append(first)
    return out


def two_peak_scenario(mm, k, food, temp):
    """The urge of strategy k on days 0 … 364: ([peaks, the first and second peaks' days, troughs, the first trough's
    day], each −1 when there is none, [the year's mean, then each season's mean in Season's order (Spring, Summer,
    Autumn, Winter), each a sum from +0 over its count])."""
    R = mm.R
    vals = [mm.urge(d, food, temp, k) for d in range(365)]
    peaks, troughs = cyc_extrema(vals)
    total, sums, counts = 0.0, [0.0] * 4, [0] * 4
    for d, v in enumerate(vals):
        total = R(total + v)
        sn = mm.season(d)
        sums[sn] = R(sums[sn] + v)
        counts[sn] += 1
    pk = peaks + [-1, -1]
    ints = [len(peaks), pk[0], pk[1], len(troughs), troughs[0] if troughs else -1]
    return ints, [R(total / R(365.0))] + [R(sums[i] / R(float(counts[i]))) for i in range(4)]


# ── bhava's call shapes (the M2 exit) ──
#
# bhava 2.1.0 (tag 2.1.0, commit de03300, `src/compat.rs`) converts jantu's types into its mood model. Port plan §2
# item 10 and §6.2 pin those calls, as rasayan pinned sharira's, and bhava's Cyrius port (3.x, its `instinct` feature)
# transcribes the same 2.1.0 functions over jantu's Cyrius API. They are bhava's code, not jantu's spec, so they are
# transcribed here by hand in bhava's operation order (every operation rounded to binary32, bhava's literals the
# nearest binary32 of their text, Rust's clamp and bhava's clamp_or), over the port's M2 models. Until 2.0.2 they were
# bhava 2.0.0's (tag 2.0.0, commit 46e5849); 2.1.0 replaces 18 `.clamp` calls with `clamp_or`, which gives a neutral
# default for a NaN, re-clamps dominance_from_rank's rank and drops stress_from_landscape's outer clamp. The harness
# composes the same calls in
# tests/bhava_compat.cyr. M2's six: load_from_stress, mood_shift_from_instinct, instinct_layer_score,
# energy_drain_from_drives, reactivity_from_habituation and actr_seed_from_memory. mood_from_threat_response reads
# only the enum, which the survival rows pin. M3 adds dominance_from_rank (part 1), then mood_from_contagion and
# trust_from_cohesion (part 2, the latter over social's group_cohesion), then mood_from_territorial (part 6, over
# territorial_response) and mood_from_signal (part 7); M4 adds stress_from_landscape (part 2, over perceived_risk) and
# trait_seeds_from_genome (part 6, over the genome and crossover's offspring); M5 adds alertness_from_activity (part 1,
# over a clock's activity_level); each
# part's rows appended after the earlier ones so those stay as they are; M4 and M5 add bhava's other shapes. A `bhava::flow::` row is bhava's call chain
# through jantu: a jantu result fed to bhava's conversion, as bhava's documentation composes them.

BHAVA_EMOTIONS = ["Joy", "Arousal", "Dominance", "Trust", "Interest", "Frustration"]


def bh_l(text):
    return rs.decimal_to(text, 32)


def bh_clamp_or(x, lo, hi, nan_default):
    """bhava 2.1.0's `clamp_or(x, lo, hi, nan_default)` (src/types.rs): nan_default for a NaN, else `x.clamp(lo, hi)`."""
    return nan_default if x != x else rclamp(x, lo, hi)


def bh_load_from_stress(st):
    """`clamp_or(acute · (1 − resilience) · 0.3 + chronic · 0.7, 0, 1, 0)`."""
    a, c, r = st
    acute = f32(f32(a * f32(bh_l("1.0") - r)) * bh_l("0.3"))
    return bh_clamp_or(f32(acute + f32(c * bh_l("0.7"))), 0.0, 1.0, 0.0)


def bh_mood_shift(kinds, k, prio):
    """(emotion, magnitude) of `mood_shift_from_instinct`: the priority `clamp_or`'d to [0, 1] (NaN 0), scaled by the
    type's arm."""
    i = bh_clamp_or(prio, 0.0, 1.0, 0.0)
    arms = {"Fear": ("Arousal", None), "Aggression": ("Frustration", None), "Hunger": ("Frustration", "0.5"),
            "Thirst": ("Frustration", "0.5"), "Curiosity": ("Interest", None), "Social": ("Trust", None),
            "Nurturing": ("Joy", "0.6"), "Reproduction": ("Arousal", "0.4"), "Rest": ("Arousal", "-0.5")}
    emotion, scale = arms.get(kinds[k], ("Interest", "0.2"))
    if scale is None:
        return emotion, i
    if scale.startswith("-"):
        return emotion, f32(-i * bh_l(scale[1:]))  # `-intensity * 0.5`: the negation first
    return emotion, f32(i * bh_l(scale))


def bh_layer_score(prios):
    """`dominant_instinct(instincts).map(|i| clamp_or(i.priority, 0, 1, 0)).unwrap_or(0.0)`, the port's
    dominant_instinct."""
    k = dominant(prios)
    return 0.0 if k < 0 else bh_clamp_or(prios[k], 0.0, 1.0, 0.0)


def bh_energy_drain(kinds, insts):
    """`energy_drain_from_drives`: 0 for none; otherwise each priority `clamp_or`'d to [0, 1] (NaN 0), added, or 0.3 of
    it taken away for Rest, from a +0 total, then the mean (`total / count as f32`) clamped to [0, 1]."""
    if not insts:
        return 0.0
    total = 0.0
    for k, prio in insts:
        p = bh_clamp_or(prio, 0.0, 1.0, 0.0)
        total = f32(total - f32(p * bh_l("0.3"))) if kinds[k] == "Rest" else f32(total + p)
    return rclamp(f32(total / f32(float(len(insts)))), 0.0, 1.0)


def bh_reactivity(hm, st):
    """`clamp_or(response.response_multiplier(), 0, 2, 1)`."""
    return bh_clamp_or(hm.multiplier(st), 0.0, 2.0, 1.0)


def bh_actr_seed(st):
    """`(clamp_or(valence, -1, 1, 0), clamp_or(strength, 0, 1, 0))`."""
    return bh_clamp_or(st[3], bh_l("-1.0"), 1.0, 0.0), bh_clamp_or(st[1], 0.0, 1.0, 0.0)


def bh_dominance(p):
    """`dominance_from_rank`: `clamp_or(position.value(), 0, 1, 0.5) * 2.0 - 1.0`, the rank re-clamped to [0, 1] and
    mapped to [−1, 1]."""
    return f32(f32(bh_clamp_or(p, 0.0, 1.0, bh_l("0.5")) * bh_l("2.0")) - bh_l("1.0"))


BH_CONTAGION = {
    "Fear": ("-0.3", "0.7", "-0.4", "-0.3", "-0.2", "0.2"),
    "Aggression": ("-0.2", "0.6", "0.3", "-0.4", "-0.1", "0.6"),
    "Calm": ("0.2", "-0.4", "0.1", "0.3", "0.1", "-0.3"),
    "Excitement": ("0.4", "0.6", "0.1", "0.2", "0.5", "-0.1"),
}


def bh_mood_from_contagion(state, magnitude):
    """`mood_from_contagion`: the magnitude `clamp_or`'d to [0, 1] (NaN 0), times each state's six coefficients (joy,
    arousal, dominance, trust, interest, frustration; a negative one is a negative literal); a state no arm names gives
    0.1 of it to arousal and 0 elsewhere."""
    mag = bh_clamp_or(magnitude, 0.0, 1.0, 0.0)
    coefs = BH_CONTAGION.get(state)
    if coefs is None:
        return (0.0, f32(bh_l("0.1") * mag), 0.0, 0.0, 0.0, 0.0)
    return tuple(f32(bh_l(c) * mag) for c in coefs)


BH_TERRITORIAL = ("-0.1", "0.5", "0.6", "-0.2", "0.2", "0.4")


def bh_mood_from_territorial(r):
    """`mood_from_territorial`: the response `clamp_or`'d to [0, 1] (NaN 0), times the six coefficients (joy, arousal,
    dominance, trust, interest, frustration; a negative one is a negative literal)."""
    rc = bh_clamp_or(r, 0.0, 1.0, 0.0)
    return tuple(f32(bh_l(c) * rc) for c in BH_TERRITORIAL)


BH_SIGNAL = {
    "Alarm": ("-0.3", "0.8", "-0.2", "-0.2", "0.3", "0.1"),
    "MatingCall": ("0.3", "0.4", None, "0.2", "0.5", "-0.1"),
    "TerritorialDisplay": ("-0.1", "0.5", "0.4", "-0.3", "0.2", "0.3"),
    "Submission": ("0.1", "-0.2", "0.5", "0.3", None, "-0.2"),
    "Threat": ("-0.4", "0.7", "-0.3", "-0.5", "0.1", "0.4"),
    "Begging": ("-0.1", "0.2", "0.2", "0.1", "0.1", "0.1"),
    "Contact": ("0.2", "0.1", None, "0.3", "0.2", "-0.1"),
    "FoodCall": ("0.3", "0.2", None, "0.2", "0.4", "-0.2"),
}


def bh_mood_from_signal(fu, i, h):
    """`mood_from_signal`: the effective intensity `clamp_or(intensity · (0.5 + honesty · 0.5), 0, 1, 0)` times the
    function's six coefficients (None is bhava's literal `0.0`, not scaled); a function no arm names gives 0.1 of it to
    arousal and interest."""
    eff = bh_clamp_or(f32(i * f32(bh_l("0.5") + f32(h * bh_l("0.5")))), 0.0, 1.0, 0.0)
    coefs = BH_SIGNAL.get(fu, (None, "0.1", None, None, "0.1", None))
    return tuple(0.0 if c is None else f32(bh_l(c) * eff) for c in coefs)


def bh_stress_from_landscape(r):
    """`stress_from_landscape`: `r · r`, r the perceived risk `clamp_or`'d to [0, 1] (NaN 0); 2.1.0 drops 2.0.0's outer
    clamp."""
    rc = bh_clamp_or(r, 0.0, 1.0, 0.0)
    return f32(rc * rc)


def bh_trait_seeds_from_genome(genome):
    """`trait_seeds_from_genome`: each genotype `clamp_or`'d to [0, 1] (NaN 0.5) and mapped to [−1, 1] (`·2 − 1`);
    warmth `soc·0.8`, empathy `soc·0.6 + (1 − |agg|)·0.4`, patience `−agg·0.7`, confidence `bold·0.8`, curiosity
    `expl·0.9`, risk tolerance `bold·0.6 + agg·0.3`, directness `agg·0.5 + bold·0.3`, each clamped to [−1, 1]. Activity
    is unread."""
    def axis(t):
        return f32(f32(bh_clamp_or(t[0], 0.0, 1.0, bh_l("0.5")) * bh_l("2.0")) - bh_l("1.0"))

    agg, bold, soc, _, expl = (axis(t) for t in genome)

    def c(x):
        return rclamp(x, -1.0, 1.0)

    return [c(f32(soc * bh_l("0.8"))),
            c(f32(f32(soc * bh_l("0.6")) + f32(f32(bh_l("1.0") - abs(agg)) * bh_l("0.4")))),
            c(f32(-agg * bh_l("0.7"))),
            c(f32(bold * bh_l("0.8"))),
            c(f32(expl * bh_l("0.9"))),
            c(f32(f32(bold * bh_l("0.6")) + f32(agg * bh_l("0.3")))),
            c(f32(f32(agg * bh_l("0.5")) + f32(bold * bh_l("0.3"))))]


def bh_alertness_from_activity(a):
    """`alertness_from_activity`: the activity `clamp_or`'d to [0, 1] (NaN 0), then the smoothstep `a·a·(3 − 2·a)`."""
    ac = bh_clamp_or(a, 0.0, 1.0, 0.0)
    return f32(f32(ac * ac) * f32(bh_l("3.0") - f32(bh_l("2.0") * ac)))


def bh_trust_from_cohesion(c):
    """`trust_from_cohesion`: `clamp_or(cohesion, 0, 1, 0.5) - 0.5`."""
    return f32(bh_clamp_or(c, 0.0, 1.0, bh_l("0.5")) - bh_l("0.5"))


def bhava_rows():
    """bhava 2.1.0's call shapes over jantu's types, the f32 tier. The M2 exit's: each of the six conversions over its
    inputs' edges (NaN, ±inf, ±0, past the ranges) and draws, the instinct slices empty, single, tied, with NaN and
    with Rest among the drives (B; actr_seed_from_memory A); and bhava's sessions (T), frame by frame: its tests' and
    doc examples' runs and 60-Hz game loops, each frame's state with bhava's value of it. M3 part 1's:
    dominance_from_rank over the positions HierarchyPosition's constructor makes (B), and (2.0.2, bhava 2.1.0's
    re-clamp) over ranks written to the field unclamped."""
    m = g.Module("bhava")
    rng = Rng(0x62686176)  # "bhav"
    tok, R = T32.tok, T32.rnd
    sm, hm, mm = StressModel(T32), HabituationModel(T32), MemoryModel(T32)
    kinds = instinct_spec()[0]
    mkinds = enum_variants("memory", "MemoryType")

    def emo(name):
        return g.e("Emotion", name)

    edges = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.3, 0.5, 0.9, 1.0, 2.0, INF)]
    for a in edges:
        for c in edges[::2]:
            for r in edges[1::2]:
                st = (a, c, r)
                m.row("bhava::compat::load_from_stress", "B", [tok(x) for x in st], [tok(bh_load_from_stress(st))])
    for _ in range(60):
        st = (R(rng.unit()), R(rng.unit()), R(rng.unit()))
        m.row("bhava::compat::load_from_stress", "B", [tok(x) for x in st], [tok(bh_load_from_stress(st))])
    prios = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.2, 0.5, 0.7, 0.8, 0.9, 1.0, 2.0, INF)]
    prios += [R(rng.unit()) for _ in range(4)]
    for k in range(len(kinds)):
        for pr in prios:
            e, mag = bh_mood_shift(kinds, k, pr)
            m.row("bhava::compat::mood_shift_from_instinct", "B", [g.e("InstinctType", kinds[k]), tok(pr)],
                  [emo(e), tok(mag)])
    rest = kinds.index("Rest")
    slices = [[]] + [[(k, pr)] for k in range(len(kinds)) for pr in prios[::3]]
    slices += [[(0, R(0.5)), (2, R(0.5))], [(2, NAN), (0, R(0.4))], [(0, R(0.4)), (2, NAN)], [(2, NAN), (rest, NAN)],
               [(rest, R(0.9))], [(rest, R(0.9)), (2, R(0.9))], [(rest, 1.0)] * 3, [(2, -0.0), (rest, -0.0)],
               [(k, R(0.25 * (k % 5))) for k in range(len(kinds))], [(2, INF), (rest, INF), (0, -INF)]]
    for _ in range(40):
        n = rng.int(1, 9)
        slices.append([(rng.int(0, len(kinds) - 1), R(rng.uniform(-0.2, 1.2))) for _ in range(n)])
    for sl in slices:
        ins = [x for k, pr in sl for x in (g.e("InstinctType", kinds[k]), tok(pr))]
        m.row("bhava::compat::instinct_layer_score", "B", ins, [tok(bh_layer_score([pr for _, pr in sl]))])
        m.row("bhava::compat::energy_drain_from_drives", "B", ins, [tok(bh_energy_drain(kinds, sl))])
    hvals = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, 0.5, 0.9, 1.0, 2.0, INF)]
    svals = [R(x) for x in (NAN, -1.0, -0.0, 0.0, 0.5, 1.0, 1.5, 3.0, INF)]
    for h in hvals:
        for sv in svals:
            st = (h, sv, 7)
            m.row("bhava::compat::reactivity_from_habituation", "B", [tok(h), tok(sv), g.i(7)],
                  [tok(bh_reactivity(hm, st))])
    vals = [R(x) for x in (NAN, -INF, -2.0, -1.0, -0.8, -0.0, 0.0, 0.6, 1.0, 2.0, INF)]
    for i, sv in enumerate(vals):
        for j, va in enumerate(vals):
            st = ((i + j) % len(mkinds), sv, 1, va)
            ins = [g.e("MemoryType", mkinds[st[0]]), tok(sv), g.i(1), tok(va)]
            m.row("bhava::compat::actr_seed_from_memory", "A", ins, [tok(x) for x in bh_actr_seed(st)])

    # bhava's sessions: its tests' and doc examples' runs, then 60-Hz game loops (1,200 frames: 20 seconds).
    def frames(name, start, ops, toks, step, value, pre=()):
        st = start
        for at in range(0, len(ops), 20):
            ins = list(pre) + toks(st)
            for op in ops[at:at + 20]:
                ins += [g.i(op[0])] + [tok(R(x)) for x in op[1:]]
                st = step(st, op)
            m.row(name, "T", ins, toks(st) + [tok(x) for x in value(st)])

    def stress_step(st, op):
        return sm.apply(st, R(op[1])) if op[0] == 0 else sm.recover(st, R(op[1]), R(op[2]))

    loop = [(0, 0.6, 0.0) if f % 120 == 0 else (1, 1.0 / 60.0, 0.5) for f in range(1200)]
    for ops in ([(0, 0.8, 0.0)] * 10, [(0, 0.7, 0.0)] * 20, loop):
        frames("bhava::session::stress", sm.new(), ops, lambda st: [tok(x) for x in st], stress_step,
               lambda st: [bh_load_from_stress(st)])
    d = hm.params_default()

    def hab_step(st, op):
        return hm.expose(st, R(op[1]), d) if op[0] == 0 else hm.decay(st, R(op[1]), d)

    loop = [(0, 0.3) if f % 30 == 0 else (1, 1.0 / 60.0) for f in range(1200)]
    for ops in ([(0, 0.3)] * 20, [(0, 0.3)] * 30, loop):
        frames("bhava::session::habituation", hm.new(), ops, lambda st: [tok(st[0]), tok(st[1]), g.i(st[2])],
               hab_step, lambda st: [bh_reactivity(hm, st)], [tok(x) for x in d])

    def mem_step(st, op):
        return mm.reinforce(st, R(op[1])) if op[0] == 0 else mm.forget(st, R(op[1]))

    loop = [(0, 0.4) if f % 300 == 299 else (1, 1.0 / 60.0) for f in range(1200)]
    L = mm.L
    for start in (mm.new(3, L("0.9"), L("-0.8")), mm.new(0, L("0.7"), L("0.6"))):
        frames("bhava::session::memory", start, loop,
               lambda st: [g.e("MemoryType", mkinds[st[0]]), tok(st[1]), g.i(st[2]), tok(st[3])], mem_step,
               bh_actr_seed)

    # M3 part 1: dominance_from_rank over the positions HierarchyPosition::new makes, its input already clamped.
    ranks = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.25, 0.3, 0.5, 0.7, 0.75, 0.9, 1.0, 2.0, INF)]
    ranks += [T32.next_down(0.5), T32.next_up(0.5), T32.next_down(1.0)] + [R(rng.unit()) for _ in range(40)]
    for v in ranks:
        p = clamp01(v)
        m.row("bhava::compat::dominance_from_rank", "B", [tok(p)], [tok(bh_dominance(p))])
    # 2.0.2: bhava 2.1.0 re-clamps the rank (`clamp_or(value, 0, 1, 0.5)`), for a position its constructor did not
    # make (2.1.0's dominance_from_rank_clamped_and_nan_safe). The harness writes each rank to the field as it is.
    for v in [R(x) for x in (NAN, -INF, -3.0, -1.0, -F32_SUB, 1.5, 2.0, 5.0, INF)] + [T32.next_up(1.0), T32.qnan_neg]:
        m.row("bhava::compat::dominance_from_rank", "B", [tok(v)], [tok(bh_dominance(v))])

    # M3 part 2: mood_from_contagion and trust_from_cohesion, each alone and fed by the jantu call bhava documents.
    cstates = CONTAGION_STATES
    mags = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.3, 0.5, 0.7, 0.8, 0.9, 1.0, 2.0, INF)]
    for k, name in enumerate(cstates):
        for mg in mags + [R(rng.unit()) for _ in range(10)]:
            m.row("bhava::compat::mood_from_contagion", "B", [g.e("EmotionalState", name), tok(mg)],
                  [tok(x) for x in bh_mood_from_contagion(name, mg)])
    coh = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.2, 0.5, 0.9, 1.0, 2.0, INF)]
    coh += [T32.next_down(0.5), T32.next_up(0.5)] + [R(rng.unit()) for _ in range(20)]
    for c in coh:
        m.row("bhava::compat::trust_from_cohesion", "B", [tok(c)], [tok(bh_trust_from_cohesion(c))])
    cm, scm = ContagionModel(T32), SocialModel(T32)
    flows = [[], [(R(0.8), 0), (R(0.5), 2)], [(R(0.8), 0), (R(0.6), 0), (R(0.5), 2)], [(R(0.5), 1), (R(0.5), 3)],
             [(NAN, 0), (R(0.4), 2)], [(R(0.7), 3)] * 3, [(R(-0.5), 0), (R(-0.2), 2)]]
    for n in (1, 2, 4, 8, 16):
        for _ in range(5):
            flows.append([(R(rng.unit()), rng.int(0, 3)) for _ in range(n)])
    for sl in flows:
        ins = [t for x, k in sl for t in (g.e("EmotionalState", cstates[k]), tok(x))]
        got = cm.aggregate(sl)
        if got is None:
            outs = [g.i(0)]
        else:
            k, total = got
            mood = bh_mood_from_contagion(cstates[k], total)
            outs = [g.i(1), g.e("EmotionalState", cstates[k]), tok(total)] + [tok(x) for x in mood]
        m.row("bhava::flow::contagion_mood", "B", ins, outs)
    groups = [[], [2.0, 3.0, 1.5], [80.0, 90.0, 95.0], [1.0, 2.0, 1.5], [50.0], [NAN, 1.0], [-5.0, 5.0]]
    for n in (1, 3, 6, 12):
        for _ in range(5):
            groups.append([rng.uniform(0.0, 120.0) for _ in range(n)])
    for grp in groups:
        grp = [R(x) for x in grp]
        mx = R(100.0)
        c = scm.cohesion(grp, mx)
        m.row("bhava::flow::group_trust", "B", [tok(mx)] + [tok(x) for x in grp], [tok(c), tok(bh_trust_from_cohesion(c))])

    # M3 part 6: mood_from_territorial, alone and fed territorial_response's answer, as bhava documents.
    resps = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.5, 0.9, 1.0, 2.0, 80.0, INF)]
    resps += [T32.next_down(1.0), T32.next_up(1.0)] + [R(rng.unit()) for _ in range(20)]
    for r in resps:
        m.row("bhava::compat::mood_from_territorial", "B", [tok(r)], [tok(x) for x in bh_mood_from_territorial(r)])
    ttm = TerritoryModel(T32)
    encounters = [(1.0, 0.3, 0.8), (0.3, 1.0, 0.8), (1.0, 0.5, 0.8), (0.5, 1.0, 0.8), (0.8, 0.5, 0.7), (0.0, 1.0, 0.9),
                  (1.0, 0.0, 0.9), (NAN, 0.5, 0.5), (0.5, -1.0, 0.5), (1.0, 1.0, -1.0)]
    encounters += [(rng.uniform(0.0, 1.2), rng.uniform(0.0, 1.2), rng.unit()) for _ in range(30)]
    for own, intruder, ag in encounters:
        own, intruder, ag = R(own), R(intruder), R(ag)
        resp = ttm.response(own, intruder, ag)
        m.row("bhava::flow::territorial_mood", "B", [tok(own), tok(intruder), tok(ag)],
              [tok(resp)] + [tok(x) for x in bh_mood_from_territorial(resp)])

    # M3 part 7: mood_from_signal over signals as Signal::new makes them and with their honesty changed (bhava's test).
    smods, sfuns = SIGNAL_MODALITIES, SIGNAL_FUNCTIONS
    svals = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.5, 0.7, 0.8, 0.9, 1.0, 2.0, INF)]
    for fu, name in enumerate(sfuns):
        for k, i in enumerate(svals):
            for h in (svals[(k + fu) % 7::7] + [1.0]):
                ins = [g.e("SignalModality", smods[(fu + k) % len(smods)]), g.e("SignalFunction", name), tok(i), tok(h)]
                m.row("bhava::compat::mood_from_signal", "B", ins, [tok(x) for x in bh_mood_from_signal(name, i, h)])
        for _ in range(4):
            i, h = R(rng.unit()), R(rng.unit())
            ins = [g.e("SignalModality", smods[rng.int(0, 5)]), g.e("SignalFunction", name), tok(i), tok(h)]
            m.row("bhava::compat::mood_from_signal", "B", ins, [tok(x) for x in bh_mood_from_signal(name, i, h)])

    # M4 part 2: stress_from_landscape, alone and fed perceived_risk's answer, as bhava documents.
    risks = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.3, 0.5, 0.6, 0.9, 1.0, 2.0, INF)]
    risks += [T32.next_down(1.0)] + [R(rng.unit()) for _ in range(20)]
    for r in risks:
        m.row("bhava::compat::stress_from_landscape", "B", [tok(r)], [tok(bh_stress_from_landscape(r))])
    llm = LandscapeModel(T32)
    places = [(0.5, 0.1, 50.0), (0.5, 0.9, 5.0), (0.0, 0.5, 10.0), (0.8, 0.4, 25.0), (2.0, 0.0, 100.0), (NAN, 0.5, 1.0)]
    places += [(rng.uniform(0.0, 2.0), rng.unit(), rng.uniform(0.0, 100.0)) for _ in range(30)]
    for pd, cv, d in places:
        pd, cv, d = R(pd), R(cv), R(d)
        risk = llm.risk(pd, cv, d)
        m.row("bhava::flow::landscape_stress", "B", [tok(pd), tok(cv), tok(d)],
              [tok(risk), tok(bh_stress_from_landscape(risk))])

    # M4 part 6: trait_seeds_from_genome over genomes as bhava's tests build them (HeritableTrait::new at bhava's
    # heritabilities) and as struct literals hold them, and fed crossover's offspring, as bhava documents.
    gnm = GeneticsModel(T32)

    def gtoks(genome):
        return [tok(x) for t in genome for x in t]

    hs = [bh_l(x) for x in ("0.4", "0.35", "0.3", "0.45", "0.3")]

    def bh_genome(*gts):
        return [gnm.new(R(x) if not isinstance(x, str) else bh_l(x), h) for x, h in zip(gts, hs)]

    seeds_in = [bh_genome("0.2", "0.5", "0.9", "0.5", "0.5"), bh_genome("0.9", "0.5", "0.3", "0.5", "0.5"),
                bh_genome("0.3", "0.9", "0.5", "0.7", "0.9"), bh_genome(1.0, 1.0, 1.0, 1.0, 1.0),
                bh_genome("0.3", "0.8", "0.9", "0.5", "0.7"), gnm.default_genome(), bh_genome(0.0, 0.0, 0.0, 0.0, 0.0),
                bh_genome(-0.0, -0.0, -0.0, -0.0, -0.0), bh_genome(0.5, 0.5, 0.5, 0.5, 0.5)]
    gedges = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.25, 0.5, 0.75, 1.0, 2.0, INF)]
    for k in range(5):
        for x in gedges:
            genome = [(R(0.5), h) for h in hs]
            genome[k] = (x, hs[k])
            seeds_in.append(genome)
    seeds_in += [[(R(rng.unit()), R(rng.unit())) for _ in range(5)] for _ in range(40)]
    for genome in seeds_in:
        m.row("bhava::compat::trait_seeds_from_genome", "B", gtoks(genome),
              [tok(x) for x in bh_trait_seeds_from_genome(genome)])
    dgn = gnm.default_genome()
    for k in range(30):
        pa = dgn if k < 4 else [(R(rng.unit()), R(rng.unit())) for _ in range(5)]
        pb = dgn if k < 2 else [(R(rng.unit()), R(rng.unit())) for _ in range(5)]
        ms = [R(0.0)] * 5 if k % 2 == 0 and k < 4 else [R(rng.uniform(-0.2, 0.2)) for _ in range(5)]
        child = gnm.crossover(pa, pb, ms)
        m.row("bhava::flow::offspring_seeds", "B", gtoks(pa) + gtoks(pb) + [tok(x) for x in ms],
              gtoks(child) + [tok(x) for x in bh_trait_seeds_from_genome(child)])

    # M5 part 1: alertness_from_activity, alone and fed a new clock's activity_level, as bhava documents (the flow rows
    # class C: the clock's cosine).
    acts = [R(x) for x in (NAN, -INF, -1.0, -0.0, 0.0, F32_SUB, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0, 2.0, INF)]
    acts += [T32.next_down(1.0), T32.next_up(0.0)] + [R(rng.unit()) for _ in range(20)]
    for a in acts:
        m.row("bhava::compat::alertness_from_activity", "B", [tok(a)], [tok(bh_alertness_from_activity(a))])
    ccm = CircadianModel(T32)
    for k in range(4):
        clock = ccm.new(k)
        for hour in [R(x / 2.0) for x in range(49)]:
            act = ccm.activity(clock, hour)
            m.row("bhava::flow::circadian_alertness", "C", [g.e("ActivityPattern", ACTIVITY_PATTERNS[k]), tok(hour)],
                  [tok(act), tok(bh_alertness_from_activity(act))])
    return m

# ── the examples (M7): rust-old/examples/*.rs's output ──
#
# Each example's calls on the models above at the f32 tier, its values formatted as core::fmt formats them: `{:w.p}`
# the binary32's exact value rounded half to even at p decimals (Python's `f` format of the same value rounds the same
# way), right-aligned in w; `{}` rs.display_float; `{:?}` of a unit enum its variant's name; `{:w}` of a str
# left-aligned in w. docs/examples/<name>.cyr prints the same text from the port, and scripts/examples.sh compares the
# two byte for byte. The models follow each example's text line by line, so EXAMPLE_SHA256 pins the text they were
# written from: an edit to an example fails --check instead of leaving a stale .expected.

EXAMPLE_SHA256 = {
    "basic": "c4d7c6285ffdd66f909d66954abaf865e17596bba78b4795b44260cbfb046701",
    "breeding": "c39a55ef4d5f72dc188b1c93968f911674fe46c45a8e4126e5e6b6ccca9fa202",
    "ecosystem": "3f16aacef6e99fbdb762037749aef1f2035e6311513c45fcfabcb98413592b64",
    "social_group": "1ac1b7e2922062aba1be14dd34e83c19aaaf132f40718e1b442ca4837f162357",
}


def ex_lit(text):
    """An example's literal as rustc reads it at f32. Refused when it double-rounds through binary64 (D9), since the
    Cyrius example writes it f32_from(<text>)."""
    direct = rs.decimal_to(text, 32)
    if bits32(direct) != bits32(f32(rs.decimal_to(text, 64))):
        raise SystemExit(f"gen: D9: the examples' literal {text} double-rounds through binary64")
    return direct


def ex_fix(x, p, w=0):
    """Rust's `{:w.p}` of a finite float (the examples print no other)."""
    if not math.isfinite(x):
        raise SystemExit(f"gen: an example printed {x!r}, which ex_fix does not format")
    return f"{x:{w}.{p}f}"


def example_basic():
    L, R = ex_lit, T32.rnd
    im = InstinctModel(T32)

    def instinct(kind, drive):
        k, _, p = im.new(im.kinds.index(kind))
        return im.update((k, im.drive_new(L(drive)), p))
    ins = [instinct("Hunger", "0.7"), instinct("Fear", "0.2"), instinct("Social", "0.5")]
    k = dominant([p for _, _, p in ins])
    out = [f"Dominant instinct: {im.kinds[ins[k][0]]} (priority: {ex_fix(ins[k][2], 2)})"]
    resp = threat_response(R, lambda s: rs.decimal_to(s, 32), L("0.8"), L("0.6"), L("1.3"), L("0.9"))
    out.append(f"Threat response: {enum_variants('survival', 'ThreatResponse')[resp]}")
    pm = PackModel(T32)
    solo, pack = pm.hunt(1, L("1.0")), pm.hunt(6, L("1.0"))
    out.append(f"Hunt success — solo: {ex_fix(R(solo * L('100.0')), 0)}%, "
               f"pack of 6: {ex_fix(R(pack * L('100.0')), 0)}%")
    sm = SocialModel(T32)
    wins = sm.contest(clamp01(L("0.95")), clamp01(L("0.6")), L("0.8"), L("0.8"))
    out.append(f"Alpha vs beta contest: {'alpha wins' if wins else 'beta wins'}")
    out.append(f"Pack cohesion: {ex_fix(sm.cohesion([L('5.0'), L('8.0'), L('3.0'), L('6.0')], L('100.0')), 2)}")
    lm = LifecycleModel(T32)
    bmr = lm.kleiber("basal_metabolic_rate", L("40.0"), L("70.0"))
    life = lm.kleiber("estimated_lifespan_years", L("40.0"), L("10.0"))
    hr = lm.kleiber("heart_rate_bpm", L("40.0"), L("200.0"))
    out.append(f"Wolf (40kg) — BMR: {ex_fix(bmr, 1)}, lifespan: {ex_fix(life, 1)}y, heart rate: {ex_fix(hr, 0)} bpm")
    return out


def example_breeding():
    L = ex_lit
    mm = MatingModel(T32)
    strong = tuple(L(x) for x in ("0.9", "0.85", "0.8", "0.7", "0.8"))
    weak = tuple(L(x) for x in ("0.3", "0.2", "0.1", "0.4", "0.3"))
    out = ["=== Mate Selection ===", "", f"Strong male attractiveness: {ex_fix(mm.attractiveness(strong), 2)}",
           f"Weak male attractiveness:   {ex_fix(mm.attractiveness(weak), 2)}"]
    for n in (1, 3, 5, 10):
        out += ["", f"{n} competitors: strong accepted={ex_fix(mm.acceptance(strong, L('0.3'), n), 2)}, "
                f"weak accepted={ex_fix(mm.acceptance(weak, L('0.3'), n), 2)}"]
    out += ["", "=== Courtship Display Costs ===", ""]
    for i in ("0.3", "0.6", "0.9"):
        out.append(f"Intensity {ex_fix(L(i), 1)}: fit male cost={ex_fix(mm.display_cost(L(i), L('0.9')), 3)}, "
                   f"weak male cost={ex_fix(mm.display_cost(L(i), L('0.3')), 3)}")
    out += ["", "=== Selection Pressure ===", ""]
    for ratio in ("1.0", "2.0", "5.0", "10.0"):
        out.append(f"Sex ratio {ex_fix(L(ratio), 0)}:1 → trait amplification x{ex_fix(mm.selection(L(ratio)), 2)}")
    gm = GeneticsModel(T32)

    def genome(*pairs):
        return [gm.new(L(gt), L(h)) for gt, h in pairs]
    bold = genome(("0.7", "0.4"), ("0.9", "0.35"), ("0.4", "0.3"), ("0.8", "0.45"), ("0.8", "0.3"))
    timid = genome(("0.2", "0.4"), ("0.1", "0.35"), ("0.9", "0.3"), ("0.3", "0.45"), ("0.2", "0.3"))

    def genotypes(gn, p):
        return " ".join(f"{name}={ex_fix(t[0], p)}" for name, t in zip(("agg", "bold", "soc", "act", "expl"), gn))
    out += ["", "=== Breeding ===", "", f"Bold parent:  {genotypes(bold, 1)}", f"Timid parent: {genotypes(timid, 1)}"]
    offspring = gm.crossover(bold, timid, [L("0.05"), -L("0.03"), L("0.02"), L("0.0"), -L("0.04")])
    out += ["", f"Offspring:    {genotypes(offspring, 2)}"]
    out += ["", f"Midparent blending: 0.8 + 0.2 → offspring {ex_fix(gm.inherit(L('0.8'), L('0.2'), L('0.0')), 1)}",
            f"With +0.15 mutation: 0.8 + 0.2 → offspring {ex_fix(gm.inherit(L('0.8'), L('0.2'), L('0.15')), 2)}"]
    out += ["", "=== Fitness in Different Environments ===", ""]
    harsh_w = [L(x) for x in ("0.4", "0.3", "0.1", "0.3", "0.2")]
    harsh_e = [L(x) for x in ("0.8", "0.7", "0.3", "0.9", "0.6")]
    social_w = [L(x) for x in ("0.1", "0.1", "0.5", "0.2", "0.3")]
    social_e = [L(x) for x in ("0.2", "0.3", "0.9", "0.4", "0.7")]
    for name, gn in (("Bold", bold), ("Timid", timid), ("Offspring", offspring)):
        out.append(f"{name:<9} — harsh env fitness: {ex_fix(gm.fitness(gn, harsh_w, harsh_e), 3)}, "
                   f"social env fitness: {ex_fix(gm.fitness(gn, social_w, social_e), 3)}")
    return out


def example_ecosystem():
    L = ex_lit
    cm = CoevolutionModel(T32)
    speed = cm.new(L("0.7"), L("0.6"))
    camo = cm.new(L("0.5"), L("0.8"))
    out = ["=== Predator-Prey Arms Race ===", "",
           f"Speed matchup: predator {ex_fix(speed[0], 1)} vs prey {ex_fix(speed[1], 1)} → predator advantage "
           f"{ex_fix(cm.advantage(speed[0], speed[1]), 2)}",
           f"Camo matchup:  predator {ex_fix(camo[0], 1)} vs prey {ex_fix(camo[1], 1)} → prey advantage "
           f"{ex_fix(cm.advantage(camo[1], camo[0]), 2)}",
           f"Selection pressure on prey speed: {ex_fix(cm.pressure(L('0.6'), L('0.7'), L('0.8')), 3)}",
           f"Red Queen balance (equal rates): {ex_fix(cm.red_queen(L('0.05'), L('0.05')), 3)} (near zero = stasis)",
           "", f"Encounters/tick: {ex_fix(cm.encounter(L('2.0'), L('50.0'), L('0.3')), 1)}",
           f"Consumption rate (Holling Type II): {ex_fix(cm.holling(L('50.0'), L('0.3'), L('0.2')), 2)} "
           "prey/predator/tick", "", "=== Seasonal Migration ===", ""]
    mg = MigrationModel(T32)
    strategies = enum_variants("migration", "MigrationStrategy")
    obligate, facultative = strategies.index("Obligate"), strategies.index("Facultative")
    for day in (80, 170, 260, 350):
        out.append(f"Day {day:3} ({enum_variants('migration', 'Season')[mg.season(day)]}): obligate urge "
                   f"{ex_fix(mg.urge(day, L('0.5'), L('0.5'), obligate), 2)}, facultative urge "
                   f"{ex_fix(mg.urge(day, L('0.3'), L('0.2'), facultative), 2)}")
    out += ["", "Migration energy cost:",
            f"  Songbird (0.5kg, flying, calm):    {ex_fix(mg.cost(L('0.5'), True, L('0.0')), 3)}",
            f"  Wildebeest (40kg, walking, calm):   {ex_fix(mg.cost(L('40.0'), False, L('0.0')), 3)}",
            f"  Songbird (0.5kg, flying, headwind): {ex_fix(mg.cost(L('0.5'), True, L('0.8')), 3)}",
            "", "=== Stress Cascade ===", ""]
    st = StressModel(T32)
    s = st.new()
    out.append(f"Fresh: acute={ex_fix(s[0], 2)}, chronic={ex_fix(s[1], 2)}, resilience={ex_fix(s[2], 2)}")
    for i in range(1, 6):
        s = st.apply(s, L("0.6"))
        out.append(f"Stressor #{i}: acute={ex_fix(s[0], 2)}, chronic={ex_fix(s[1], 2)}, resilience={ex_fix(s[2], 2)} | "
                   f"fear x{ex_fix(st.drive_modifier(s[1], True), 2)}, "
                   f"curiosity x{ex_fix(st.drive_modifier(s[1], False), 2)}, immune={ex_fix(st.immune(s[1], s[2]), 2)}")
    out += ["", "Recovering in safe environment..."]
    for tick in ("10.0", "50.0", "100.0"):
        r = st.recover(s, L(tick), L("0.9"))
        out.append(f"  After {ex_fix(L(tick), 0)} ticks: acute={ex_fix(r[0], 2)}, chronic={ex_fix(r[1], 2)}")
    return out


def example_social_group():
    L = ex_lit
    sg = SignalsModel(T32)
    mo = SIGNAL_MODALITIES.index("Acoustic")
    fu = enum_variants("signals", "SignalFunction").index("Alarm")
    _, _, intensity, honesty = sg.new(mo, fu, L("0.9"))
    out = ["=== Alarm Call Propagation ===", "",
           f"Alarm call: range={ex_fix(sg.range(mo, intensity), 2)}, cost={ex_fix(sg.cost(intensity, honesty), 3)} "
           "(honest signal)"]
    for dist in ("5.0", "25.0", "50.0", "80.0"):
        det = sg.detection(intensity, L(dist), L("100.0"), L("0.2"))
        out.append(f"  Distance {ex_fix(L(dist), 0)}m, noise 0.2: detection probability {ex_fix(det, 2)}")
    out += ["", f"Response to alarm from friend: {ex_fix(sg.response(L('1.0'), L('0.9'), L('0.8')), 2)}",
            f"Response to alarm from stranger: {ex_fix(sg.response(L('1.0'), L('0.1'), L('0.8')), 2)}",
            "", "=== Emotional Contagion ===", ""]
    cg = ContagionModel(T32)
    fear, rank = L("0.9"), L("0.95")
    nearby = cg.influence(fear, rank, L("5.0"), L("100.0"))
    mid = cg.influence(fear, rank, L("30.0"), L("100.0"))
    far = cg.influence(fear, rank, L("70.0"), L("100.0"))
    out += [f"Alpha (rank {rs.display_float(rank, 32)}) fear {rs.display_float(fear, 32)}:",
            f"  Nearby (5m):  influence {ex_fix(nearby, 3)}", f"  Middle (30m): influence {ex_fix(mid, 3)}",
            f"  Far (70m):    influence {ex_fix(far, 3)}"]
    omega = cg.effective(cg.susc_new(L("0.8"), L("0.1"), L("0.5")))
    beta = cg.effective(cg.susc_new(L("0.8"), L("0.7"), L("0.5")))
    out += ["", f"Omega susceptibility: {ex_fix(omega, 2)} (low rank = more susceptible)",
            f"Beta susceptibility:  {ex_fix(beta, 2)} (high rank = less susceptible)",
            "", f"Fear transfer to omega (already fearful): {ex_fix(cg.transfer(nearby, omega, True), 3)}",
            f"Fear transfer to beta (calm):             {ex_fix(cg.transfer(nearby, beta, False), 3)}"]
    states = enum_variants("contagion", "EmotionalState")
    infl = [(L("0.8"), states.index("Fear")), (L("0.6"), states.index("Fear")),
            (L("0.3"), states.index("Aggression")), (L("0.2"), states.index("Calm"))]
    k, total = cg.aggregate(infl)
    out += ["", f"Group emotional state: {states[k]} (total pressure: {ex_fix(total, 2)})",
            "", "=== Memory & Recognition ===", ""]
    mm = MemoryModel(T32)
    food = mm.new(enum_variants("memory", "MemoryType").index("FoodSource"), L("0.6"), L("0.7"))
    out.append(f"New food memory: strength={ex_fix(food[1], 2)}, valence={ex_fix(food[3], 2)}, "
               f"appetitive={'true' if mm.appetitive(food) else 'false'}")
    food = mm.reinforce(mm.reinforce(food, L("0.5")), L("0.3"))
    out += [f"After 2 reinforcements: strength={ex_fix(food[1], 2)}, count={food[2]}",
            "", f"Neophobia modifier (novel): {ex_fix(mm.neophobia(L('0.0')), 2)}",
            f"Neophobia modifier (familiar): {ex_fix(mm.neophobia(food[1]), 2)}",
            "", f"Spatial reliability (stable env):   {ex_fix(mm.spatial(L('0.8'), L('0.9')), 2)}",
            f"Spatial reliability (volatile env):  {ex_fix(mm.spatial(L('0.8'), L('0.2')), 2)}",
            "", "Social recognition buildup:"]
    for n in (1, 3, 5, 10, 20):
        out.append(f"  {n:2} encounters: recent={ex_fix(mm.social(n, L('0.0')), 2)}, "
                   f"50 ticks ago={ex_fix(mm.social(n, L('50.0')), 2)}")
    return out


EXAMPLES = [("basic", example_basic), ("breeding", example_breeding), ("ecosystem", example_ecosystem),
            ("social_group", example_social_group)]


def examples_expected():
    """{docs/examples/<name>.expected: text} of the four examples."""
    out = {}
    for name, build in EXAMPLES:
        text = (ROOT / f"rust-old/examples/{name}.rs").read_bytes()
        if hashlib.sha256(text).hexdigest() != EXAMPLE_SHA256[name]:
            raise SystemExit(f"gen: rust-old/examples/{name}.rs is not the text its model was written from")
        out[f"docs/examples/{name}.expected"] = "\n".join(build()) + "\n"
    return out


MODULES = [("constants", constants), ("math", math_rows), ("midpoints", midpoint_rows), ("error", error_rows),
           ("logging", logging_rows), ("json", json_rows), ("debug", debug_rows), ("stress", stress_rows),
           ("instinct", instinct_rows), ("survival", survival_rows), ("habituation", habituation_rows),
           ("memory", memory_rows), ("social", social_rows), ("contagion", contagion_rows),
           ("kin", kin_rows), ("pack", pack_rows), ("swarm", swarm_rows),
           ("territory", territory_rows), ("signals", signals_rows),
           ("foraging", foraging_rows), ("landscape", landscape_rows),
           ("gametheory", gametheory_rows), ("coevolution", coevolution_rows),
           ("mating", mating_rows), ("genetics", genetics_rows),
           ("lifecycle", lifecycle_rows), ("circadian", circadian_rows),
           ("migration", migration_rows), ("bridge", bridge_rows), ("soorat", soorat_rows),
           ("bhava", bhava_rows)]


# The f64 tier's module rows (M8, 2.1.0): each f32-tier module's builder run at binary64, into tests/golden/f64/
# (modules.txt lists them as `f64/<module>`; tests/f64/parity.tcyr replays them, tests/parity.tcyr skips them). The
# shared files' rows (math, json, debug, the constants) already hold both tiers. bhava's rows stay binary32: they model
# bhava 2.1.0's bridge, whose types are 1.2.0's.
F64_MODULES = [(name, build) for name, build in MODULES
               if name not in ("constants", "math", "midpoints", "error", "logging", "json", "debug", "bhava")]


def outputs():
    """{relative path: text} of every generated file."""
    bad = rs.double_rounding_literals()
    if bad:
        raise SystemExit(f"gen: D9: literals that double-round through binary64 need bit patterns: {bad}")
    out = {}
    for name, build in MODULES:
        mod = build()
        out[f"tests/golden/{name}.tsv"] = mod.render(MPFR, REGENERATE)
    for name, build in F64_MODULES:
        out[f"tests/golden/f64/{name}.tsv"] = build(T64).render(MPFR, REGENERATE)
    out["src/constants.cyr"] = constants_data()
    out["src/ucd.cyr"] = ucd_data()
    out["src/crf32_data.cyr"] = crf32_data()
    for module in MODULE_DATA:
        out[f"src/{module}_data.cyr"] = module_data(module)
    out["tests/parity_const.cyr"] = parity_const()
    out.update(examples_expected())
    out["tests/golden/modules.txt"] = (
        "# jantu golden corpus: one module per line; tests/parity.tcyr replays each\n"
        + "".join(f"{name}\n" for name, _ in MODULES) + "".join(f"f64/{name}\n" for name, _ in F64_MODULES))
    return out


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read_digests():
    if not DIGESTS.exists():
        return {}
    d = {}
    for line in DIGESTS.read_text().splitlines():
        if line and not line.startswith("#"):
            h, path = line.split(None, 1)
            d[path] = h
    return d


def write_digests(files):
    lines = ["# sha256 of each generated golden file (D2: the corpus is not committed; gen.py --check requires these).",
             f"# MPFR {MPFR}; regenerate after a reviewed change: python3 -I -B scripts/oracle/gen.py --digests ."]
    lines += [f"{digest(text)}  {path}" for path, text in sorted(files.items()) if path.startswith("tests/golden/")]
    DIGESTS.write_text("\n".join(lines) + "\n")


def main(argv):
    if len(argv) < 2 or argv[1] not in ("--write", "--check", "--digests"):
        print(__doc__)
        return 2
    mpfr_ref.self_checks()
    files = outputs()
    if argv[1] == "--write":
        for path, text in files.items():
            p = ROOT / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        print(f"gen: wrote {len(files)} files")
        return 0
    if argv[1] == "--digests":
        write_digests(files)
        print(f"gen: wrote {DIGESTS.relative_to(ROOT)}")
        return 0
    want = read_digests()
    bad = 0
    for path, text in sorted(files.items()):
        if path.startswith("tests/golden/"):
            if want.get(path) != digest(text):
                print(f"gen --check: {path}: digest differs from scripts/oracle/digests.txt")
                bad += 1
        elif not (ROOT / path).exists() or (ROOT / path).read_text() != text:
            print(f"gen --check: {path} is not current")
            bad += 1
    stale = set(want) - set(files)
    for path in sorted(stale):
        print(f"gen --check: digests.txt lists {path}, which gen.py no longer writes")
        bad += 1
    rows = sum(t.count("\n") - 5 for p, t in files.items() if p.endswith(".tsv"))
    print(f"gen --check: {len(files)} files, {rows} golden rows, {bad} differences")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""The functional spec, read as text: jantu 1.2.0's Rust source (rust-old/src), parsed for the generators.

Nothing here compiles or runs Rust (ADR 001). The readers are mastishk's (rasayan 2.0.1's scripts/oracle/validate.py
before it: library_part, strip_comments, matching, scan_items, eval_const, block, fn_body, struct_fields,
default_fields, shortest, positional), extended for jantu's spec:

- jantu has two precision tiers (D1, ADR 005), so a constant has a value per tier: in the **f32 tier** a literal is the
  nearest binary32 of its decimal text, as rustc rounds it (never through binary64 first), and arithmetic between
  constants rounds each operation to binary32; in the **f64 tier** the literal is the nearest binary64 of the same text
  and the arithmetic is binary64 (D9);
- the spec has a subdirectory (`integration/soorat.rs`): a module is named by its path (`integration/soorat`), and
  its items by `integration::soorat::…`;
- `float_literals` lists every float literal of the library code, for D9's double-rounding check: a literal whose
  binary64 lands exactly on a binary32 midpoint would round wrongly through Cyrius's `f32_from`.

rustfmt's layout is assumed (the readers are regular expressions over it), and every reader fails loudly on a shape
it does not model, so a change in the spec cannot pass silently.
"""
import ast
import ctypes
import math
import pathlib
import re
import struct

import mpfr_ref

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPEC = ROOT / "rust-old" / "src"

def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def bits32(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


# Correctly rounded decimal -> binary32 / binary64 (rustc's literal rounding), through MPFR's mpfr_strtofr, which
# returns the ternary value mpfr_subnormalize needs (mpfr_set_str returns only success, so a subnormal result would be
# rounded twice: P7 found it on f32 subnormals).
_m = mpfr_ref._m
_m.mpfr_strtofr.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
_m.mpfr_strtofr.restype = ctypes.c_int
_DEC = (ctypes.c_byte * 32)()
_m.mpfr_init2(ctypes.byref(_DEC), 53)


def decimal_to(text, tier):
    """The nearest binary32 (tier 32) or binary64 (tier 64) of a decimal text, ties to even, as rustc's literals."""
    prec, emin, emax = mpfr_ref._F32 if tier == 32 else mpfr_ref._F64
    _m.mpfr_set_emin(emin)
    _m.mpfr_set_emax(emax)
    _m.mpfr_set_prec(ctypes.byref(_DEC), prec)
    t = _m.mpfr_strtofr(ctypes.byref(_DEC), text.encode(), None, 10, 0)
    _m.mpfr_subnormalize(ctypes.byref(_DEC), t, 0)
    v = _m.mpfr_get_d(ctypes.byref(_DEC), 0)
    _m.mpfr_set_emin(mpfr_ref._F64[1])
    _m.mpfr_set_emax(mpfr_ref._F64[2])
    return v


def modules():
    """The spec's library modules by path, in path order (lib.rs and integration/mod.rs are wiring, not modules)."""
    out = []
    for p in sorted(SPEC.rglob("*.rs")):
        rel = p.relative_to(SPEC).with_suffix("").as_posix()
        if rel not in ("lib", "integration/mod"):
            out.append(rel)
    return out


def module_name(module):
    """The Cyrius module a spec module ports to: its last path component (`integration/soorat` → `soorat`)."""
    return module.rsplit("/", 1)[-1]


def rust_text(module):
    return (SPEC / f"{module}.rs").read_text()


def library_part(text):
    """A Rust source file up to its first `#[cfg(test)]` line (mastishk's tests sit at the end of each file)."""
    at = text.find("\n#[cfg(test)]")
    return text if at < 0 else text[: at + 1]


def strip_comments(src):
    """The source with every `//` comment removed (strings and char literals kept intact)."""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == '"':
            j = i + 1
            while src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            out.append(src[i : j + 1])
            i = j + 1
        elif c == "'" and i + 2 < n and (src[i + 1] == "\\" or src[i + 2] == "'"):
            j = src.index("'", i + 3) if src[i + 1] == "\\" else i + 2
            out.append(src[i : j + 1])
            i = j + 1
        elif src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def module_src(module):
    """A module's comment-free library part."""
    return strip_comments(library_part(rust_text(module)))


def matching(text, at):
    """The index of the bracket closing the one at `at`, skipping string literals."""
    depth, i = 0, at
    while i < len(text):
        c = text[i]
        if c == '"':
            i += 1
            while text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("unbalanced bracket")


ITEM = re.compile(r"^( *)(pub(?:\(crate\))? )?(const|static) (?:mut )?(\w+): ", re.M)
FN_LINE = re.compile(r"^( *)(?:pub(?:\(crate\))? )?(?:const )?fn (\w+)")


def scan_items(module, src):
    """Every const / static item of a module's comment-free library part: path, type, initializer.

    A fn-local item's path names its fn (found by rustfmt's indentation, walking out from the item to the first `fn`
    line); an item inside an `impl` names the impl's type. A second item of the same path gets `#2`.
    """
    lines = src.split("\n")
    items, seen = [], {}
    for m in ITEM.finditer(src):
        indent, name = len(m.group(1)), m.group(4)
        if name == "fn":
            continue
        i, depth = m.end(), 0
        while not (depth == 0 and src[i] == "="):
            depth += src[i] in "([<"
            depth -= src[i] in ")]>"
            i += 1
        ty = " ".join(src[m.end() : i].split())
        j, depth = i + 1, 0
        while not (depth == 0 and src[j] == ";"):
            if src[j] == '"':
                j += 1
                while src[j] != '"':
                    j += 2 if src[j] == "\\" else 1
            depth += src[j] in "([{"
            depth -= src[j] in ")]}"
            j += 1
        expr = " ".join(src[i + 1 : j].split())
        line_no = src.count("\n", 0, m.start())
        func, owner, level, k = None, None, indent, line_no
        while level > 0 and func is None:
            k -= 1
            while k >= 0 and (not lines[k].strip() or len(lines[k]) - len(lines[k].lstrip()) >= level):
                k -= 1
            if k < 0:
                break
            level = len(lines[k]) - len(lines[k].lstrip())
            h = k
            while lines[h].strip().startswith((")", "{", "where")):  # a multi-line signature
                h -= 1
                while len(lines[h]) - len(lines[h].lstrip()) != level:
                    h -= 1
            fm = FN_LINE.match(lines[h])
            if fm:
                func = fm.group(2)
            else:
                im = re.match(r" *impl(?:<[^>]*>)? (?:\w+ for )?(\w+)", lines[h])
                if im:
                    owner = im.group(1)
                    break
                if re.match(r" *(pub )?(mod|trait)\b", lines[h]):
                    break
        scope = func or owner
        mpath = module.replace("/", "::")
        base = f"{mpath}::{scope}::{name}" if scope else f"{mpath}::{name}"
        seen[base] = seen.get(base, 0) + 1
        path = base if seen[base] == 1 else f"{base}#{seen[base]}"
        items.append({"path": path, "name": name, "ty": ty, "expr": expr, "pub": m.group(2) == "pub ",
                      "static": m.group(3) == "static", "fn": func, "impl": owner, "line": line_no + 1})
    return items


def eval_const(expr, env, tier):
    """An initializer of literals, names of other consts, unary minus, `* / + -` and tuples, evaluated left to right in
    the tier's format (D9): a float literal is the nearest binary32 (tier 32) or binary64 (tier 64) of its decimal
    text, and each float operation rounds to that format."""
    text = re.sub(r"(\d)_(f32|f64|u64|usize|u32|i32|i64|u8)\b", r"\1", expr)
    text = re.sub(r"(?<=\d)(f32|f64|u64|usize|u32|i32|i64|u8)\b", "", text)
    if re.search(r"[A-Za-z_]+::", text):
        raise ValueError(f"`{expr}` names a path this reader does not model")
    tree = ast.parse(text, mode="eval")
    rnd = mpfr_ref.f32 if tier == 32 else (lambda x: x)

    def lit(node):
        """A float literal's value from its source text, not Python's binary64 parse of it."""
        seg = ast.get_source_segment(text, node)
        return decimal_to(seg, tier)

    def ev(node):
        if isinstance(node, ast.Constant) and type(node.value) is float:
            return lit(node)
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.Tuple):
            return tuple(ev(e) for e in node.elts)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div):
            a, b = ev(node.left), ev(node.right)
            if type(a) is not type(b):
                raise ValueError(f"mixed types in {expr}")
            if isinstance(a, int):
                if isinstance(node.op, ast.Div):
                    raise ValueError(f"integer division in {expr}")
                return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b}[type(node.op)]
            if isinstance(node.op, ast.Add):
                return rnd(a + b)
            if isinstance(node.op, ast.Sub):
                return rnd(a - b)
            if isinstance(node.op, ast.Mult):
                return rnd(a * b)
            return rnd(a / b)
        if isinstance(node, ast.Name):
            return env(node.id)
        raise ValueError(f"`{expr}` is not an expression modelled here")

    return ev(tree.body)


def module_env(items, tier):
    """Name resolution for a module's top-level consts, in a tier."""
    top = {it["name"]: it for it in items if it["fn"] is None}

    def env(name):
        if name not in top:
            raise ValueError(f"no top-level const {name}")
        return eval_const(top[name]["expr"], env, tier)

    return env


INT_TYPES = ("usize", "u64", "u32", "u8", "i32", "i64")
FLOAT_TYPES = ("f32", "f64")


def scalar_value(item, env, tier):
    """A scalar or tuple item's value in a tier: floats for f32/f64, ints for integer types."""
    v = eval_const(item["expr"], env, tier)
    ty = item["ty"]
    if ty in FLOAT_TYPES:
        if isinstance(v, int) and not isinstance(v, bool):
            raise ValueError(f"{item['path']}: an integer literal in a float const")
        return float(v)
    if ty in INT_TYPES and isinstance(v, int):
        return v
    m = re.fullmatch(r"\((.*)\)", ty)
    if m and isinstance(v, tuple):
        parts = [p.strip() for p in m.group(1).split(",")]
        if len(parts) == len(v) and all(p in FLOAT_TYPES for p in parts):
            return tuple(float(x) for x in v)
    raise ValueError(f"{item['path']}: {ty} = {v!r} is not a scalar this reader models")


def block(src, head):
    """The bracketed initializer that follows `head` (a regex) in the source."""
    m = re.search(head, src)
    if not m:
        raise ValueError(f"no `{head}` in the source")
    at = m.end() - 1
    return src[at : matching(src, at) + 1]


def fn_body(src, name):
    m = re.search(rf"\bfn {name}\b[^{{]*\{{", src)
    if not m:
        raise ValueError(f"no fn {name}")
    return src[m.end() - 1 : matching(src, m.end() - 1) + 1]


def struct_fields(body):
    """`field: value` pairs of a struct literal's body, values as text (commas inside brackets kept); a shorthand field
    (`instinct_type,`) is its own name as its value."""
    out, depth, cur = [], 0, ""
    for c in body.strip()[1:-1] + ",":
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if c == "," and depth == 0:
            if cur.strip():
                if ":" in cur:
                    f, v = cur.split(":", 1)
                    out.append((f.strip(), " ".join(v.split())))
                else:
                    out.append((cur.strip(), cur.strip()))
            cur = ""
        else:
            cur += c
    return out


def struct_names(src, ty):
    """A struct's field names in declaration order (pub or private), attributes skipped."""
    body = block(src, rf"pub struct {ty}\b[^{{;]*\{{")
    return re.findall(r"^\s*(?:pub(?:\(crate\))? )?(\w+):", body[1:-1], re.M)


def new_fields(src, ty, names, ctor="new"):
    """The `Self { … }` literal of `impl <ty>`'s fn ctor (`new`, or another constructor such as `default_genome`), as
    (field, value text) pairs."""
    imp = block(src, rf"impl {ty} \{{")
    g = struct_fields(block(fn_body(imp, ctor)[1:], r"Self \{"))
    if [k for k, _ in g] != names:
        raise ValueError(f"{ty}::{ctor} fields {[k for k, _ in g]} != {names}")
    return g


def new_params(src, ty):
    """The parameter names of `impl <ty>`'s fn new, in order."""
    imp = block(src, rf"impl {ty} \{{")
    m = re.search(r"\bfn new\(([^)]*)\)", imp)
    if not m:
        raise ValueError(f"no {ty}::new")
    return [p.split(":")[0].strip() for p in m.group(1).split(",") if p.strip()]


def default_fields(src, ty, names):
    """The `Self { … }` literal of `impl Default for <ty>`'s fn default, as (field, value text) pairs."""
    imp = block(src, rf"impl Default for {ty} \{{")
    g = struct_fields(block(fn_body(imp, "default")[1:], r"Self \{"))
    if [k for k, _ in g] != names:
        raise ValueError(f"{ty}::default fields {[k for k, _ in g]} != {names}")
    return g


# ── Rust's f64 text: serde_json's and Display's (rasayan's validate.py) ──

def shortest(x):
    """(digits, k) of |x| > 0: the shortest round-trip digits (no leading or trailing zeros) and the decimal exponent
    of the first one; ties to even (repr)."""
    r = repr(abs(x))
    m, _, e = r.partition("e")
    e = int(e) if e else 0
    ip, _, fp = m.partition(".")
    if fp == "0":
        fp = ""
    digits = (ip + fp).lstrip("0")
    k = e + len(ip.lstrip("0") or "") - 1 if ip.lstrip("0") else e - (len(fp) - len(fp.lstrip("0"))) - 1
    return digits.rstrip("0") or "0", k


def positional(d, k, int_suffix):
    if k >= len(d) - 1:
        return d + "0" * (k - len(d) + 1) + (".0" if int_suffix else "")
    if k >= 0:
        return d[: k + 1] + "." + d[k + 1:]
    return "0." + "0" * (-k - 1) + d


def positional_literal(x):
    """A positional decimal (no exponent) whose correctly rounded parse is exactly x: for the generated data files,
    since Cyrius has no exponent literals."""
    if x != x or math.isinf(x):
        raise ValueError("not a finite literal")
    if x == 0:
        return "-0.0" if math.copysign(1.0, x) < 0 else "0.0"
    d, k = shortest(x)
    lit = ("-" if x < 0 else "") + positional(d, k, True)
    if bits(float(lit)) != bits(x):
        raise ValueError(f"{lit} does not round-trip")
    return lit


# ── D9: float literals of the library code ──

FLOAT_LIT = re.compile(r"(?<![\w.])(\d[\d_]*\.\d[\d_]*(?:[eE][+-]?\d+)?|\d[\d_]*[eE][+-]?\d+)(?:_?f(?:32|64))?(?![\w.])")


def float_literals():
    """[(module, line, text)] of every float literal in the spec's library code (comments stripped), in order."""
    out = []
    for mod in modules():
        src = module_src(mod)
        for m in FLOAT_LIT.finditer(src):
            out.append((mod, src.count("\n", 0, m.start()) + 1, m.group(1).replace("_", "")))
    return out


def double_rounding_literals():
    """The float literals whose binary32 through binary64 (Cyrius's `f32_from(<literal>)`) differs from rustc's
    nearest binary32 of the text: each needs a generated bit pattern in the f32 tier (D9)."""
    bad = []
    for mod, line, text in float_literals():
        direct = decimal_to(text, 32)
        via = mpfr_ref.f32(decimal_to(text, 64))
        if bits32(direct) != bits32(via):
            bad.append((mod, line, text, bits32(direct), bits32(via)))
    return bad


# ── Rust's float text: serde_json 1.0.154's (zmij) and core's Display and Debug, at both precisions (D6, D13) ──

def shortest_digits(x, width, tie_even):
    """(digits, k) of |x| > 0 in binary32 (width 32) or binary64 (64): the fewest decimal digits that read back to x
    (each candidate read with rustc's correctly rounded decimal → binary, decimal_to), the closest such to x; an exact
    tie between the two closest goes to the even last digit (tie_even: zmij, serde_json) or to the larger magnitude
    (core's Display and Debug). k is the decimal exponent of the first digit. Exact: fractions, no float formatting."""
    from fractions import Fraction
    v = Fraction(abs(x))
    target = abs(x)
    e10 = len(str(v.numerator // v.denominator)) - 1 if v >= 1 else -len(str(v.denominator // v.numerator))
    while Fraction(10) ** e10 > v:
        e10 -= 1
    while Fraction(10) ** (e10 + 1) <= v:
        e10 += 1
    for p in range(1, 18):
        q = e10 - p + 1                      # the unit of the last digit is 10^q
        unit = Fraction(10) ** q
        lo = v // unit
        found = []
        for d in (lo, lo + 1):
            if d <= 0:
                continue
            text = f"{d}e{q}"
            if decimal_to(text, width) == target:
                found.append(d)
        if found:
            if len(found) == 1:
                d = found[0]
            else:
                a, b = found
                da, db = abs(a * unit - v), abs(b * unit - v)
                if da != db:
                    d = a if da < db else b
                elif tie_even:
                    d = a if a % 2 == 0 else b
                else:
                    d = b
            s = str(d)
            k = q + len(s) - 1
            return s.rstrip("0") or "0", k
    raise ValueError(f"no shortest digits for {x!r}")


def _exp_form(sign, d, k, plus):
    mant = d[0] + ("." + d[1:] if len(d) > 1 else "")
    es = ("+" if plus else "") if k > 0 else ("-" if k < 0 else ("+" if plus else ""))
    return f"{sign}{mant}e{es}{abs(k)}"


def json_float(x, width):
    """serde_json 1.0.154's text of a float: the shortest digits (ties to even), positional while the decimal exponent is
    in −5..=15 (f64) or −6..=12 (f32, selah's recorded rule) with `.0` on an integer, else `d.ddde±x`; `null` for NaN
    and ±∞."""
    if math.isnan(x) or math.isinf(x):
        return "null"
    sign = "-" if math.copysign(1.0, x) < 0 else ""
    if x == 0:
        return sign + "0.0"
    d, k = shortest_digits(x, width, True)
    lo, hi = (-5, 15) if width == 64 else (-6, 12)
    if lo <= k <= hi:
        return sign + positional(d, k, True)
    return _exp_form(sign, d, k, True)


def display_float(x, width):
    """Rust's `{}` of a float: always positional, no `.0`; NaN, inf, -inf; an exact tie rounds up."""
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "inf" if x > 0 else "-inf"
    sign = "-" if math.copysign(1.0, x) < 0 else ""
    if x == 0:
        return sign + "0"
    d, k = shortest_digits(x, width, False)
    return sign + positional(d, k, False)


def debug_float(x, width):
    """Rust's `{:?}` of a float: positional with `.0` on an integer while 1e-4 <= |x| < 1e16 (the bounds as values of the
    float's own type), else `d[.ddd]e<k>` (no `+`); NaN, inf, -inf, `0.0` / `-0.0`; an exact tie rounds up."""
    if math.isnan(x):
        return "NaN"
    sign = "-" if math.copysign(1.0, x) < 0 else ""
    if math.isinf(x):
        return sign + "inf"
    if x == 0:
        return sign + "0.0"
    d, k = shortest_digits(x, width, False)
    lo, hi = (decimal_to("1e-4", width), decimal_to("1e16", width))
    if lo <= abs(x) < hi:
        return sign + positional(d, k, True)
    return _exp_form(sign, d, k, False)


# ── text: Rust's Display and Debug of a String (M1 part 1) ──

UCD_GRAPHEME_EXTEND = HERE / "ucd" / "GraphemeExtend-17.0.0.txt"
# General categories Rust's `is_printable` treats as unprintable (library/core/src/unicode/printable.py: Zs Zl Zp Cc
# Cf Cs Co Cn, but not U+0020 SPACE). Python's `str.isprintable` once used the same set; it is spelled out here so a
# change in Python's definition cannot move a row.
UNPRINTABLE = frozenset(("Zs", "Zl", "Zp", "Cc", "Cf", "Cs", "Co", "Cn"))


def grapheme_extend_ranges():
    """[(first, last, category)] of Unicode 17.0.0's Grapheme_Extend (Me + Mn + Other_Grapheme_Extend), read from the
    committed extract of DerivedCoreProperties.txt, in file order (ascending)."""
    out = []
    for line in UCD_GRAPHEME_EXTEND.read_text(encoding="utf-8").splitlines():
        m = re.match(r"([0-9A-F]{4,6})(?:\.\.([0-9A-F]{4,6}))?\s*; Grapheme_Extend # (\w\w)", line)
        if m:
            lo = int(m.group(1), 16)
            out.append((lo, int(m.group(2), 16) if m.group(2) else lo, m.group(3)))
    if len(out) != 419 or sum(b - a + 1 for a, b, _ in out) != 2232:
        raise SystemExit(f"rustsrc: {UCD_GRAPHEME_EXTEND.name} is not the 17.0.0 extract (419 ranges, 2232 points)")
    return out


_GE = None


def is_grapheme_extended(cp):
    global _GE
    if _GE is None:
        _GE = [(a, b) for a, b, _ in grapheme_extend_ranges()]
    return any(a <= cp <= b for a, b in _GE)


def is_printable(ch):
    """Rust's `core::unicode::printable::is_printable`: by general category (UNPRINTABLE), with U+0020 printable."""
    import unicodedata
    return ch == " " or unicodedata.category(ch) not in UNPRINTABLE


def from_utf8_lossy(raw):
    """Rust's `String::from_utf8_lossy`: each maximal ill-formed subpart becomes one U+FFFD (Unicode's recommended
    substitution, which Python's "replace" handler also follows)."""
    return raw.decode("utf-8", "replace")


def debug_str(text):
    """Rust's `{:?}` of a str (core::fmt `impl Debug for str`): quoted; `\\0 \\t \\r \\n \\\\ \\"` escaped; then per
    char, `char::escape_debug_ext` with grapheme-extended escaping on and the single quote left alone: a
    Grapheme_Extend char as `\\u{hex}`, a printable one as itself, anything else as `\\u{hex}` (lowercase hex, no
    leading zeros)."""
    named = {"\0": "\\0", "\t": "\\t", "\r": "\\r", "\n": "\\n", "\\": "\\\\", '"': '\\"'}
    out = ['"']
    for ch in text:
        cp = ord(ch)
        if ch in named:
            out.append(named[ch])
        elif is_grapheme_extended(cp):
            out.append(f"\\u{{{cp:x}}}")
        elif is_printable(ch):
            out.append(ch)
        else:
            out.append(f"\\u{{{cp:x}}}")
    out.append('"')
    return "".join(out)


# ── Rust's derived Debug layout (M1 part 4, D13) ──

def _pad(text):
    """core::fmt's PadAdapter: four spaces at the start of every line written through it."""
    return "".join("    " + line for line in text.splitlines(keepends=True))


def debug_render(v, alt):
    """Rust's derived `{:?}` (alt False) or `{:#?}` (alt True) of a value described as a tuple (mastishk's model, with
    both float widths): ("f32", x), ("f64", x), ("int", n), ("bool", b), ("str", text), ("unit", name),
    ("struct", name, [(field, value)]), ("tuple", name, [value]) (a tuple struct or variant), ("list", [value]).
    Written the way core::fmt's DebugStruct, DebugTuple and DebugList write, nesting through the PadAdapter."""
    kind = v[0]
    if kind == "f32":
        return debug_float(v[1], 32)
    if kind == "f64":
        return debug_float(v[1], 64)
    if kind == "int":
        return str(v[1])
    if kind == "bool":
        return "true" if v[1] else "false"
    if kind == "str":
        return debug_str(v[1])
    if kind == "unit":
        return v[1]
    if kind == "struct":
        name, fields = v[1], v[2]
        if not fields:
            return name
        if alt:
            return name + " {\n" + "".join(_pad(f"{k}: {debug_render(x, alt)},\n") for k, x in fields) + "}"
        return name + " { " + ", ".join(f"{k}: {debug_render(x, alt)}" for k, x in fields) + " }"
    if kind == "tuple":
        name, items = v[1], v[2]
        if not items:
            return name
        if alt:
            return name + "(\n" + "".join(_pad(debug_render(x, alt) + ",\n") for x in items) + ")"
        return name + "(" + ", ".join(debug_render(x, alt) for x in items) + ")"
    if kind == "list":
        items = v[1]
        if alt and items:
            return "[\n" + "".join(_pad(debug_render(x, alt) + ",\n") for x in items) + "]"
        return "[" + ", ".join(debug_render(x, alt) for x in items) + "]"
    raise ValueError(f"debug_render: {kind}")

"""Probe 7's inputs and expected values (port plan §5 step 9, P7; D6, D13, ADR 004). Nothing here runs Rust (ADR 001).

    python3 -I -B scripts/probes/p7_json.py build/probes/p7      # writes the files below there

The model is scripts/oracle/rustsrc.py's json_float / display_float / debug_float: serde_json 1.0.154's (zmij) text and
core's Display and Debug, at both precisions, on exact shortest digits. First it is checked against the Rust text
selah recorded for its own port (selah 1.0.1's tests/golden/fmtf.tsv: 24,060 rows of Display and serde_json text of
f32 and f64 values, read as data); without ../selah that check is reported as unverified. Then it writes:
- floats32.tsv `bits <TAB> json <TAB> display <TAB> debug` and floats64.tsv `bits <TAB> json <TAB> display`: the values
  selah recorded, jantu's literals and ranges, seeded draws over every binade, special values. The vendored
  src/fmtf.cyr must write every form byte for byte (D6, D13).
- f32text.tsv `text <TAB> f32 bits`: the text a 1.x document holds for an f32 field (serde_json's shortest f32
  digits, in its own form and in the other layout), and the f32 that 1.x reads from it (serde_json parses to f64, then
  narrows: the nearest f64 of the text, narrowed). The f32 tier reads the same way (bayan_f64_parse, then f32_from).
  Each is asserted here to equal the nearest f32 of the text.
- doc.json: those texts as one JSON array, through bayan's value tree.
- forms.tsv `document (UTF-8, hex) <TAB> tree <TAB> note` and forms.expect: the documents' shapes a 1.x reader meets
  (FORMS: an Instinct as 1.x writes it, an out-of-range DriveLevel, an integer where an f32 goes, an unknown field,
  JantuError's tagged form with escapes, a bare unit enum, u64 owner_ids around 2^63) and the malformed ones
  serde_json refuses, each with the tree bayan gives, which p7_json.cyr must print. The tree is Python's parse of the
  document, except where bayan differs from it (the override column of FORMS); every note says what serde_json does,
  so the M1 readers know where they must add a check (port-parity.md §4).
"""
import json
import os
import random
import struct
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "oracle"))
import mpfr_ref as M  # noqa: E402
import rustsrc as rs  # noqa: E402


def b64(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def d64(b):
    return struct.unpack("<d", struct.pack("<Q", b))[0]


def b32(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def d32(b):
    return struct.unpack("<f", struct.pack("<I", b))[0]


# (document, the tree bayan gives where it differs from Python's json, note: serde_json 1.0.154's behaviour).
FORMS = [
    ('{"instinct_type":"Fear","drive":0.5,"priority":0.75}', None,
     "an Instinct as 1.x writes it: a unit enum as its name, DriveLevel a bare number"),
    ('{"instinct_type":"Hunger","drive":1.5,"priority":-0.0}', None,
     "an out-of-range DriveLevel (1.x's validating reader clamps; so must the port's); -0.0 keeps its sign"),
    ('{"instinct_type":"Thirst","drive":1,"priority":1e-7}', None,
     "an integer where an f32 goes (serde_json reads it; the reader takes int or float); the exponent form"),
    ('{"instinct_type":"Aggression","drive":1e39,"priority":-1E-45,"extra":[1,{"x":null}],"flag":true}', None,
     "past f32's range both ways (serde_json: inf and -1.4e-45 after `as f32`); an unknown field (ignored)"),
    ('{"InvalidDrive":"bad \\"drive\\" \\\\ \\u00e9 \u00e9 \\ud83d\\ude00 \\n\\/\\u0000"}', None,
     "JantuError, externally tagged: escapes, raw UTF-8, a surrogate pair, NUL; serde_json reads the same text"),
    ('"Nocturnal"', None, "a unit enum on its own"),
    ('[true,false,null]', None, "the literals"),
    ('[9223372036854775807,-9223372036854775808,4294967296,9007199254740993]', None,
     "i64::MAX, i64::MIN, u32::MAX + 1 and 2^53 + 1, exact as integers"),
    ('[9223372036854775808]', "refused",
     "a u64 owner_id at 2^63: bayan refuses the whole document; serde_json reads it (ADR 002 row 18)"),
    ('[18446744073709551615]', "refused", "u64::MAX: likewise"),
    ('{"drive":0.25,"drive":0.5}', "refused",
     "a duplicate field: serde_json refuses it too, in a derived struct (jantu has no map type)"),
    ('[1] x', "refused", "trailing characters: serde_json refuses them too"),
    ('["\\ud83d"]', "refused", "a lone surrogate: serde_json refuses it too"),
    ('["\\x"]', "refused", "an invalid escape: serde_json refuses it too"),
    ('[01]', "refused", "a leading zero: serde_json refuses it too"),
    ('[NaN]', "refused", "NaN: serde_json refuses it too"),
    ('["a\nb"]', "arr 1 (str 610a62)",
     "a raw control character in a string: bayan reads it, serde_json refuses (the readers need not)"),
    ('[1e400]', None,
     "past binary64: bayan reads +inf, serde_json refuses (\"number out of range\"): the readers refuse a non-finite"
     " number"),
    ('[-0]', None, "the integer -0: bayan reads 0, serde_json -0.0; 1.x writes -0.0 for an f32, never -0"),
]


def render(v):
    """A parsed value as p7_json.cyr's p7_show prints bayan's tree."""
    if v is None:
        return "null"
    if v is True or v is False:
        return f"bool {int(v)}"
    if isinstance(v, int):
        return f"int {v}"
    if isinstance(v, float):
        return f"float 0x{struct.unpack('<Q', struct.pack('<d', v))[0]:x}"
    if isinstance(v, str):
        return "str " + v.encode("utf-8").hex()
    if isinstance(v, list):
        return f"arr {len(v)} (" + ", ".join(render(e) for e in v) + ")"
    pairs = v[1]
    return f"obj {len(pairs)}" + "".join(f" [{k} {render(e)}]" for k, e in pairs)


def form_tree(doc, override):
    if override is not None:
        return override
    try:
        return render(json.loads(doc, object_pairs_hook=lambda p: ("obj", p)))
    except ValueError:
        return "refused"


def selah_rows():
    """[(fn, bits, text)] of selah 1.0.1's recorded Rust text, or None without ../selah."""
    selah = ROOT.parent / "selah"
    if not (selah / ".git").is_dir():
        return None
    out = subprocess.run(["git", "-C", str(selah), "show", "1.0.1:tests/golden/fmtf.tsv"], capture_output=True,
                         text=True, check=True).stdout
    rows = []
    for line in out.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        fn, _cls, ins, outs, *_ = line.split("\t")
        rows.append((fn, int(ins[2:], 16), rs_unpct(outs[2:])))
    return rows


def rs_unpct(t):
    out = bytearray()
    k = 0
    while k < len(t):
        if t[k] == "%":
            out.append(int(t[k + 1:k + 3], 16))
            k += 3
        else:
            out.append(ord(t[k]))
            k += 1
    return out.decode()


def check_model(rows):
    """The model against selah's recorded Rust text: (rows, mismatches)."""
    bad = 0
    for fn, b, want in rows:
        width = 32 if fn.startswith("f32") else 64
        x = d32(b) if width == 32 else d64(b)
        got = rs.json_float(x, width) if fn.endswith("to_json") else rs.display_float(x, width)
        if got != want:
            bad += 1
            if bad <= 5:
                print(f"  model {fn}({x!r}) = {got}, Rust recorded {want}")
    return len(rows), bad


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = selah_rows()
    if rows is None:
        print("p7_json: the model against selah's recorded Rust text: unverified (../selah is not checked out)")
        rec32, rec64 = [], []
    else:
        n, bad = check_model(rows)
        print(f"p7_json: the model against selah's recorded Rust text: {n} rows, {bad} differ")
        if bad:
            return 1
        rec32 = sorted({b for fn, b, _ in rows if fn.startswith("f32")})
        rec64 = sorted({b for fn, b, _ in rows if fn.startswith("f64")})
    rng = random.Random(0x7007)
    lits = [0.0, 1.0, 0.5, 0.3, 0.8, 0.6, 0.4, 0.7, 0.01, 2.0, 1e-6, 0.2, 0.25, 1.5, 0.15, 0.05, 0.1, 0.75, 50.0, 22.0,
            15.0, 25.0, 24.0, 0.35, 0.45, 0.9, 0.003, 1.8, 0.125, 365.0, 0.95, 6.0, 0.02, 0.005, 4194304.0]
    v32 = [b32(M.f32(x)) for x in lits] + [b32(M.f32(-x)) for x in lits]
    v32 += [0x00000000, 0x80000000, 0x7F800000, 0xFF800000, 0x7FC00000, 0x00000001, 0x00800000, 0x7F7FFFFF,
            0x38D1B717, 0x38D1B716, 0x5A0E1BCA, 0x5A0E1BC9]
    v32 += [b32(M.f32(rng.random())) for _ in range(3000)]
    v32 += [rng.randrange(0, 0x7F800000) | (rng.getrandbits(1) << 31) for _ in range(4000)]
    v32 = sorted(set(v32) | set(rec32))
    v64 = [b64(x) for x in lits] + [b64(-x) for x in lits]
    v64 += [0, 1 << 63, 0x7FF0000000000000, 0xFFF0000000000000, 0x7FF8000000000000, 1, 0x7FEFFFFFFFFFFFFF]
    v64 += [b64(float(d32(b))) for b in v32[:3000] if (b & 0x7FFFFFFF) <= 0x7F800000]
    v64 += [rng.randrange(0, 0x7FF0000000000000) | (rng.getrandbits(1) << 63) for _ in range(6000)]
    v64 = sorted(set(v64) | set(rec64))
    with open(out / "floats32.tsv", "w") as fh:
        for b in v32:
            x = d32(b)
            fh.write(f"{b:08x}\t{rs.json_float(x, 32)}\t{rs.display_float(x, 32)}\t{rs.debug_float(x, 32)}\n")
    with open(out / "floats64.tsv", "w") as fh:
        for b in v64:
            x = d64(b)
            fh.write(f"{b:016x}\t{rs.json_float(x, 64)}\t{rs.display_float(x, 64)}\n")
    texts = []
    for b in v32:
        x = d32(b)
        if x != x or abs(x) == float("inf"):
            continue
        t = rs.json_float(x, 32)
        alts = {t}
        if x != 0:
            d, k = rs.shortest_digits(x, 32, True)
            sign = "-" if x < 0 else ""
            alts.add(sign + rs.positional(d, k, True))
            alts.add(rs._exp_form(sign, d, k, True))
        for s in sorted(alts):
            via64 = M.f32(rs.decimal_to(s, 64))
            direct = rs.decimal_to(s, 32)
            if b32(via64) != b32(direct):
                raise SystemExit(f"p7_json: {s} reads differently through f64 ({b32(via64):08x}) and directly "
                                 f"({b32(direct):08x})")
            texts.append((s, b32(direct)))
    with open(out / "f32text.tsv", "w") as fh:
        for s, b in texts:
            fh.write(f"{s}\t{b:08x}\n")
    with open(out / "doc.json", "w") as fh:
        fh.write("[" + ",".join(s for s, _ in texts) + "]\n")
    with open(out / "forms.tsv", "w") as fh, open(out / "forms.expect", "w") as ex:
        for i, (doc, override, note) in enumerate(FORMS):
            tree = form_tree(doc, override)
            fh.write(f"{doc.encode('utf-8').hex()}\t{tree}\t{note}\n")
            ex.write(f"p7 form {i}: {tree}\n")
    print(f"p7_json: {len(v32)} f32 values, {len(v64)} f64 values, {len(texts)} 1.x f32 texts, {len(FORMS)} documents")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))

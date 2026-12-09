"""Vendors the correctly rounded f64 primitives jantu needs into src/crmath_data.cyr and src/crmath.cyr (ledger L1).

Port plan §8.1 and ADR 003: every transcendental jantu computes (exp, log1p, sin, cos, pow) goes through a correctly
rounded function, at binary64 for the f64 tier and narrowed to binary32 for the f32 tier (src/crf32.cyr), and ganita
has no correctly rounded tier (ledger L1). The sources:
- **kimiya** (tag KIMIYA_TAG): `exp`, `pow`, `sin` and `cos`, two-phase (Ziv) on MPFR-generated tables, from
  + − × ÷, `f64_sqrt` and integer bit operations only, so they give the same bits on every target. Their `_fast` and
  `_acc` paths come too, and the accurate-path internals src/crf32.cyr's midpoint tie-break reads (`_km_exp_acc_core`,
  `_km_ln_acc_td`, `_km_pow_exact`, `_km_sc_reduce_acc`, `_km_sc_acc_td`, the triple-double operations). From kimiya
  2.0.2 the tables are `const` string literals (its docs/architecture/001-vendored-mathx.md), so the `const` items of
  its src/mathx_data.cyr are gathered with the `var` ones, and each `const` line is copied byte for byte with only its
  name renamed (checked below): the compiler stores identical literals once, so jantu's copy and every other vendor's
  share one copy of the bytes. A table's name is then the literal's address and has no storage, so it is read without
  `&`.
- **pramana** (tag PRAMANA_TAG): `log1p`, from its src/crmath_ext.cyr, written on kimiya's ln core. Its references to
  pramana's renamed kimiya functions and tables (`_pmn_km_*`, `_PMN_KM_*`) resolve to kimiya's own, from the same
  kimiya tag pramana vendored: the two tags move together. pramana's text is copied as it is, renamed only.

This is mastishk's scripts/vendor_crmath.py (pramana's and soorat's before it), with jantu's roots, pramana's log1p, and
jantu's prefixes: kimiya's `_km_` → `_jnt_km_` and `_KM_` → `_JNT_KM_`; pramana's own `_pmn_` → `_jnt_pmn_`. It copies
the dependency closure of the roots (functions with their doc comments, the tables of kimiya's src/mathx_data.cyr they
read, and kimiya's compile-time constants) from the two repos' git tags, not their working trees. Usage, from the repo
root:

    python3 -I -B scripts/vendor_crmath.py .            # write src/crmath_data.cyr and src/crmath.cyr
    python3 -I -B scripts/vendor_crmath.py . --check    # exit 1 when either differs from what the tags give

Without ../kimiya and ../pramana (CI checks out jantu alone), `--check` reports "unverified" and exits 0. Stdlib only.
"""

import os
import re
import subprocess
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ".")
CHECK = "--check" in sys.argv
KIMIYA = os.path.join(os.path.dirname(ROOT), "kimiya")
PRAMANA = os.path.join(os.path.dirname(ROOT), "pramana")
KIMIYA_TAG = "2.0.2"
PRAMANA_TAG = "2.0.2"
KM_ROOTS = [
    # the primitives jantu's library calls (port plan §8.1: Rust's f32 exp, sin, cos and powf)
    "_km_cr_exp", "_km_cr_pow", "_km_cr_sin", "_km_cr_cos",
    # their fast and accurate paths, which scripts/oracle/cr_verify.py forces separately
    "_km_cr_exp_fast", "_km_cr_exp_acc", "_km_cr_pow_fast", "_km_cr_pow_acc",
    "_km_cr_sin_fast", "_km_cr_sin_acc", "_km_cr_cos_fast", "_km_cr_cos_acc",
    # the accurate-path internals src/crf32.cyr's midpoint tie-break reads
    "_km_exp_acc_core", "_km_cr_pow2", "_km_pow_exact", "_km_ln_acc_td", "_km_td_mul_d", "_km_td_add",
    "_km_two_sum", "_km_two_prod", "_km_sc_reduce_acc", "_km_sc_acc_td",
]
PMN_ROOTS = ["_pmn_cr_log1p", "_pmn_cr_log1p_fast", "_pmn_cr_log1p_acc", "_pmn_log1p_td"]
OUT_DATA = os.path.join(ROOT, "src", "crmath_data.cyr")
OUT_FNS = os.path.join(ROOT, "src", "crmath.cyr")


def items(text, kind):
    """{name: (start, end)} of the top-level `fn`, `var` or `const` items of text, each starting at its doc
    comment."""
    out = {}
    lines = text.split("\n")
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln) + 1)
    pat = re.compile({"fn": r"^fn (\w+)\(", "var": r"^var (\w+)", "const": r"^const (\w+)"}[kind])
    for i, ln in enumerate(lines):
        m = pat.match(ln)
        if not m:
            continue
        j = i
        while j > 0 and lines[j - 1].startswith("#"):
            j -= 1
        k = i
        if kind == "fn":
            while lines[k] != "}":
                k += 1
        elif "{" in ln and "}" not in ln:
            while not lines[k].startswith("}"):
                k += 1
        out[m.group(1)] = (offs[j], offs[k + 1])
    return out


def git_show(repo, tag, path):
    return subprocess.run(["git", "-C", repo, "show", f"{tag}:{path}"], capture_output=True, text=True,
                          check=True).stdout


def git_commit(repo, tag):
    return subprocess.run(["git", "-C", repo, "rev-parse", "--short", tag], capture_output=True, text=True,
                          check=True).stdout.strip()


def unpramana(text):
    """pramana's references to its vendored kimiya, back to kimiya's names (the same functions and tables, from the
    same kimiya tag); pramana's own names stay `_pmn_` until rename()."""
    text = re.sub(r"\b_pmn_km_", "_km_", text)
    return re.sub(r"\b_PMN_KM_", "_KM_", text)


def rename(text):
    """kimiya's and pramana's names to jantu's. A comment line the longer prefix pushes past 120 columns is wrapped at its
    last space before them (lint's limit); nothing else changes."""
    text = re.sub(r"\b_km_", "_jnt_km_", text)
    text = re.sub(r"\b_KM_", "_JNT_KM_", text)
    text = re.sub(r"\b_pmn_", "_jnt_pmn_", text)
    text = re.sub(r"\b_PMN_", "_JNT_PMN_", text)
    out = []
    for line in text.split("\n"):
        stripped = line.lstrip()
        if len(line) <= 120 or not stripped.startswith("#"):
            out.append(line)
            continue
        lead = line[: len(line) - len(stripped)] + "# "
        cut = line.rfind(" ", 0, 121)
        out.append(line[:cut])
        out.append(lead + line[cut + 1:])
    return "\n".join(out)


def closure(roots, fns, src, pattern, other_fns=None):
    """The functions reachable from roots in src (names matching pattern), and the other names they reference."""
    seen, refs, stack = set(), set(), list(roots)
    while stack:
        name = stack.pop()
        if name in seen:
            continue
        seen.add(name)
        a, b = fns[name]
        body = src[src.index("fn " + name + "(", a):b]
        for ref in re.findall(pattern, body):
            if ref in fns and ref not in seen:
                stack.append(ref)
            elif ref not in fns:
                refs.add(ref)
    return seen, refs


def main():
    for repo in (KIMIYA, PRAMANA):
        if not os.path.isdir(os.path.join(repo, ".git")):
            if CHECK:
                print(f"vendor_crmath: unverified (../{os.path.basename(repo)} is not checked out)")
                return 0
            print(f"vendor_crmath: ../{os.path.basename(repo)} not found", file=sys.stderr)
            return 1
    try:
        km_src = git_show(KIMIYA, KIMIYA_TAG, "src/mathx.cyr")
        km_data = git_show(KIMIYA, KIMIYA_TAG, "src/mathx_data.cyr")
        pmn_src = unpramana(git_show(PRAMANA, PRAMANA_TAG, "src/crmath_ext.cyr"))
        km_commit = git_commit(KIMIYA, KIMIYA_TAG)
        pmn_commit = git_commit(PRAMANA, PRAMANA_TAG)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"vendor_crmath: can't read a tag: {e}", file=sys.stderr)
        return 1
    km_fns = items(km_src, "fn")
    # From kimiya 2.0.2 its tables are `const` string literals and its scalars `var`s: both are gathered (its
    # CHANGELOG's 2.0.2 Migration step 1). Each item is copied byte for byte, so a table's literal is kimiya's text.
    km_tables = items(km_data, "const")
    km_vars = {**items(km_data, "var"), **km_tables}
    km_consts = items(km_src, "const")
    pmn_fns = items(pmn_src, "fn")
    missing = [r for r in KM_ROOTS if r not in km_fns] + [r for r in PMN_ROOTS if r not in pmn_fns]
    if missing:
        print(f"vendor_crmath: the tags have no {', '.join(missing)}", file=sys.stderr)
        return 1
    # pramana's log1p first: what it reaches in kimiya joins kimiya's roots.
    pmn_seen, pmn_refs = closure(PMN_ROOTS, pmn_fns, pmn_src, r"\b(_pmn_\w+|_[kK][mM]_\w+)\b")
    stray = sorted(r for r in pmn_refs if r.startswith("_pmn_"))
    if stray:
        print(f"vendor_crmath: pramana's log1p needs {', '.join(stray)}, outside crmath_ext.cyr", file=sys.stderr)
        return 1
    km_roots = list(KM_ROOTS) + sorted(r for r in pmn_refs if r in km_fns)
    km_seen, km_refs = closure(km_roots, km_fns, km_src, r"\b(_[kK][mM]_\w+)\b")
    need_vars = {r for r in km_refs | pmn_refs if r in km_vars}
    need_consts = {r for r in km_refs | pmn_refs if r in km_consts}
    unknown = sorted(r for r in (km_refs | pmn_refs) if r.lower().startswith("_km_") and r not in km_fns
                     and r not in km_vars and r not in km_consts)
    if unknown:
        print(f"vendor_crmath: unresolved kimiya names {', '.join(unknown)}", file=sys.stderr)
        return 1
    order_km = sorted(km_seen, key=lambda n: km_fns[n][0])
    order_pmn = sorted(pmn_seen, key=lambda n: pmn_fns[n][0])
    order_vars = sorted(need_vars, key=lambda n: km_vars[n][0])
    n_tables = sum(1 for n in order_vars if n in km_tables)
    order_consts = sorted(need_consts, key=lambda n: km_consts[n][0])
    km_origin = f"kimiya {KIMIYA_TAG} (tag {KIMIYA_TAG}, {km_commit})"
    pmn_origin = f"pramana {PRAMANA_TAG} (tag {PRAMANA_TAG}, {pmn_commit})"
    upstream = [
        "# UPSTREAM(L1): ganita:docs/development/issues/2026-11-09-correctly-rounded-exp-sin-cos-hypot.md",
        "#   replace with ganita's correctly rounded tier once it has one; parity: every class C row at 0 ulp",
    ]
    data_head = [
        "# crmath_data.cyr — the tables of jantu's correctly rounded primitives, vendored from",
        f"# {km_origin} src/mathx_data.cyr, where they are generated from MPFR 4.2.2.",
        "# GENERATED by scripts/vendor_crmath.py: do not edit. Regenerate: python3 -I -B scripts/vendor_crmath.py .",
        "# (--check verifies it against ../kimiya and ../pramana)",
        "#",
    ] + ([
        f"# The {n_tables} tables and {len(order_vars) - n_tables} scalars src/crmath.cyr reads, renamed `_KM_` → "
        "`_JNT_KM_`. kimiya is GPL-3.0-only, as",
        "# jantu is. Each table is a `const` string literal, copied byte for byte from kimiya's but for its name: its",
        "# 64-bit words little-endian, word i = load64(NAME + 8·i), read without `&` (a const has no storage). The",
        "# compiler stores identical literals once and counts none as static data, so every vendor's renamed copy shares",
        "# one stored copy of the bytes (kimiya's docs/architecture/001-vendored-mathx.md).",
    ] if n_tables else [
        # kimiya before 2.0.2: the tables are `var` arrays, counted with the scalars.
        f"# The {len(order_vars)} tables src/crmath.cyr reads, renamed `_KM_` → `_JNT_KM_`. kimiya is GPL-3.0-only, "
        "as jantu is.",
    ]) + upstream + ["", ""]
    fns_head = [
        f"# crmath.cyr — jantu's correctly rounded f64 primitives, vendored from {km_origin}",
        f"# src/mathx.cyr and {pmn_origin} src/crmath_ext.cyr. GENERATED by scripts/vendor_crmath.py:",
        "# do not edit. Regenerate: python3 -I -B scripts/vendor_crmath.py .   (--check verifies it against the tags)",
        "#",
        "# Port plan §8.1 and ADR 003: `_jnt_km_cr_exp`, `_jnt_km_cr_pow`, `_jnt_km_cr_sin` and `_jnt_km_cr_cos` are",
        "# kimiya's `_km_cr_*` renamed (`_km_` → `_jnt_km_`, `_KM_` → `_JNT_KM_`), with their `_fast` and `_acc` paths and",
        "# the accurate-path internals src/crf32.cyr's midpoint tie-break reads; `_jnt_pmn_cr_log1p` is pramana's",
        "# `_pmn_cr_log1p` (`_pmn_` → `_jnt_pmn_`), on kimiya's ln core. Each is two-phase (Ziv): a fast path with a",
        "# proven error bound and a rounding test, then a triple-double accurate path.",
        f"# {len(order_km)} kimiya functions in kimiya's source order, then {len(order_pmn)} of pramana's in its order; "
        "the ADR",
        "# and section numbers in the comments below are theirs. The tables are src/crmath_data.cyr. kimiya and pramana",
        "# are GPL-3.0-only, as jantu is.",
    ] + upstream + ["", ""]
    # Only the vendored text is renamed: the headers name the originals.
    data_text = "\n".join(data_head) + rename("".join(km_data[km_vars[n][0]:km_vars[n][1]] + "\n"
                                                      for n in order_vars))
    body = ("".join(km_src[km_consts[n][0]:km_consts[n][1]] + "\n" for n in order_consts)
            + "".join(km_src[km_fns[n][0]:km_fns[n][1]] + "\n" for n in order_km)
            + "# ── log1p, from pramana's src/crmath_ext.cyr ──\n\n"
            + "".join(pmn_src[pmn_fns[n][0]:pmn_fns[n][1]] + "\n" for n in order_pmn))
    fns_text = "\n".join(fns_head) + rename(body)
    data_text = data_text.rstrip("\n") + "\n"
    fns_text = fns_text.rstrip("\n") + "\n"
    # Each table's line must be kimiya's byte for byte but for the name: identical literals are stored once in a
    # program, so a changed literal text would make a second stored copy of the bytes beside every other vendor's.
    jnt_lines = {ln.split(" ", 2)[1]: ln for ln in data_text.split("\n") if ln.startswith("const ")}
    for n in order_vars:
        if n not in km_tables:
            continue
        km_line = next(ln for ln in km_data.split("\n") if ln.startswith(f"const {n} "))
        ours = jnt_lines.get(rename(n))
        if ours is None or ours[len(f"const {rename(n)}"):] != km_line[len(f"const {n}"):]:
            print(f"vendor_crmath: {rename(n)}'s line is not kimiya's {n} byte for byte", file=sys.stderr)
            return 1
    tables = f"{n_tables} tables, {len(order_vars) - n_tables} scalars" if n_tables else f"{len(order_vars)} tables"
    summary = (f"{len(order_km)} kimiya functions, {len(order_pmn)} pramana functions, {tables}, "
               f"{len(order_consts)} constants")
    if CHECK:
        stale = []
        for path, text in ((OUT_DATA, data_text), (OUT_FNS, fns_text)):
            try:
                with open(path, encoding="utf-8") as f:
                    if f.read() != text:
                        stale.append(os.path.relpath(path, ROOT))
            except FileNotFoundError:
                stale.append(os.path.relpath(path, ROOT))
        if stale:
            print(f"vendor_crmath: {', '.join(stale)} stale (regenerate: python3 -I -B scripts/vendor_crmath.py .)")
            return 1
        print(f"vendor_crmath: ok ({km_origin}, {pmn_origin}: {summary})")
        return 0
    for path, text in ((OUT_DATA, data_text), (OUT_FNS, fns_text)):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {os.path.relpath(path, ROOT)}: {text.count(chr(10))} lines")
    print(f"{summary} from {km_origin} and {pmn_origin}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

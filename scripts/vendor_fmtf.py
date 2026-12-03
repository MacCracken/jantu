"""Vendors selah's shortest-digit float printer as jantu's src/fmtf.cyr (D6, D13, ADR 004; port plan P7).

The source is selah 1.0.1's src/fmtf.cyr (tag `1.0.1`, from a sibling checkout at ../selah): impetus's Burger & Dybvig
printer generalised over the format as pravash's is, so it prints binary32 in its own shortest digits too, in Rust's
Display and Debug forms and serde_json 1.0.154's (zmij) form. jantu needs both precisions: the f32 tier writes
serde_json's f32 text (byte-identical to 1.x, D6) and the f64 tier its f64 text. The copy is mechanical: selah's
header is replaced by jantu's and `_sl_` / `_SL_` become `_jnt_` / `_JNT_`. Nothing else changes. Usage, from the repo
root:

    python3 -I -B scripts/vendor_fmtf.py .            # write src/fmtf.cyr from ../selah's tag 1.0.1
    python3 -I -B scripts/vendor_fmtf.py . --check    # exit 1 when src/fmtf.cyr differs from what the tag gives

Without ../selah (CI checks out jantu alone), `--check` reports "unverified" and exits 0. Stdlib only.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ".")
CHECK = "--check" in sys.argv
SELAH = os.path.join(os.path.dirname(ROOT), "selah")
TAG = "1.0.1"
TARGET = os.path.join(ROOT, "src", "fmtf.cyr")

HEADER = """\
# fmtf.cyr — float text as Rust prints it: the shortest round-trip digits, in Rust's Display and Debug forms and
# serde_json's, for binary32 and binary64 (D6, D13, ADR 004).
#
# VENDORED mechanically from selah {tag}'s src/fmtf.cyr (tag {tag}, {commit}) by scripts/vendor_fmtf.py; regenerate it
# there, never edit it here. The only changes from selah's: this header, and `_sl_` / `_SL_` read as `_jnt_` / `_JNT_`.
# selah's file is impetus's printer (its ADR 0010: Burger & Dybvig's free-format algorithm, "Printing Floating-Point
# Numbers Quickly and Accurately", 1996, on a small exact bignum), generalised over the format as pravash's is.
# UPSTREAM(L12): cyrius issue 2026-11-13-derive-debug-and-shortest-float-digits; replace with the stdlib's printer
#   once it ships, with src/debug.cyr's f64 Debug form; parity: every JSON and Debug row unchanged.
#
# Forms (each appends to a str_builder), as selah documents them:
# - `_jnt_fmt_f32_display`, `_jnt_fmt_f64_display`: Rust's `{{}}` — always positional, no ".0", `NaN`, `inf`, `-inf`.
# - `_jnt_fmt_f32_json`, `_jnt_fmt_f64_json`: serde_json — positional while the decimal exponent is in −5..=15 (f64) or
#   −6..=12 (f32), with ".0" on an integer; otherwise `d.ddde±x`; `null` for NaN and ±∞.
# - `_jnt_fmt_f32_debug`: Rust's `{{:?}}` for an f32.
# Probe P7 (scripts/probes/p7_json.cyr) checks every form against scripts/probes/p7_json.py's model on three targets,
# and that model against the Rust text selah recorded (its tests/golden/fmtf.tsv, read as data).
"""


def main():
    if not os.path.isdir(os.path.join(SELAH, ".git")):
        if CHECK:
            print("vendor_fmtf: unverified (../selah is not checked out)")
            return 0
        print("vendor_fmtf: ../selah not found", file=sys.stderr)
        return 1
    try:
        src = subprocess.run(["git", "-C", SELAH, "show", f"{TAG}:src/fmtf.cyr"], capture_output=True, text=True,
                             check=True).stdout
        commit = subprocess.run(["git", "-C", SELAH, "rev-parse", "--short", TAG], capture_output=True, text=True,
                                check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"vendor_fmtf: can't read selah's tag {TAG}: {e}", file=sys.stderr)
        return 1
    # selah's header is every leading comment line, up to the first blank line after it.
    lines = src.split("\n")
    k = 0
    while k < len(lines) and lines[k].startswith("#"):
        k += 1
    body = "\n".join(lines[k:])
    body = re.sub(r"\b_sl_", "_jnt_", body)
    body = re.sub(r"\b_SL_", "_JNT_", body)
    text = HEADER.format(tag=TAG, commit=commit) + body
    if CHECK:
        try:
            with open(TARGET, encoding="utf-8") as f:
                current = f.read()
        except FileNotFoundError:
            current = None
        if current != text:
            print("vendor_fmtf: src/fmtf.cyr stale (regenerate: python3 -I -B scripts/vendor_fmtf.py .)")
            return 1
        print(f"vendor_fmtf: ok (selah {TAG}, {commit})")
        return 0
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"wrote src/fmtf.cyr: {text.count(chr(10))} lines from selah {TAG} ({commit})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

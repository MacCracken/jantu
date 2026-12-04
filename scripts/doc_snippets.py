#!/usr/bin/env python3
"""Every Cyrius code block in the README and the guides builds and runs (M7 part 2).

    python3 -I -B scripts/doc_snippets.py .

Reads each fenced block tagged `cyrius` in README.md and docs/guides/*.md. A block that includes dist/jantu.cyr is a
whole program and is built as it is; any other block is a fragment, built inside a `main` after the bundle's include
(and `alloc_init()`), so each fragment must declare what it uses. Each program must build with no warning line of its
own, then run and exit 0; build/doc_snippets/ keeps the programs and their logs. A block tagged `cyrius no-check`
shows what not to write and is skipped, and the count says how many were. Exits 1 on any failure. Nothing here runs
Rust (ADR 001).
"""
import os
import re
import subprocess
import sys

root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
out = os.path.join(root, "build", "doc_snippets")
os.makedirs(out, exist_ok=True)
FENCE = re.compile(r"^```cyrius([^\n]*)\n(.*?)^```", re.M | re.S)


def sources():
    files = [os.path.join(root, "README.md")]
    gd = os.path.join(root, "docs", "guides")
    files += sorted(os.path.join(gd, f) for f in os.listdir(gd) if f.endswith(".md"))
    return files


def program(body, where):
    if 'include "dist/jantu.cyr"' in body:
        return body
    inner = "".join(("    " + line if line.strip() else "") + "\n" for line in body.splitlines())
    return (f'include "dist/jantu.cyr"\n\n# {where}, as a fragment inside main.\nfn main(): i64 {{\n    alloc_init();\n'
            f"{inner}    return 0;\n}}\n\nvar rc = main();\nsys_exit_group(rc);\n")


problems = []
built = skipped = 0
for path in sources():
    rel = os.path.relpath(path, root)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    for k, m in enumerate(FENCE.finditer(text)):
        line = text.count("\n", 0, m.start()) + 1
        where = f"{rel}:{line}"
        if "no-check" in m.group(1):
            skipped += 1
            continue
        stem = re.sub(r"[^A-Za-z0-9]+", "_", rel) + f"_{k}"
        src, exe = os.path.join(out, stem + ".cyr"), os.path.join(out, stem)
        with open(src, "w", encoding="utf-8") as f:
            f.write(program(m.group(2), where))
        b = subprocess.run(["cyrius", "build", src, exe], cwd=root, capture_output=True, text=True)
        log = b.stdout + b.stderr
        with open(exe + ".build", "w", encoding="utf-8") as f:
            f.write(log)
        warns = [w for w in log.splitlines() if "warning" in w.lower() and not w.startswith("warning:lib/")]
        if b.returncode != 0:
            problems.append(f"{where}: does not build ({stem}.build)")
            continue
        if warns:
            problems.append(f"{where}: {len(warns)} warning lines, the first: {warns[0]}")
            continue
        r = subprocess.run([exe], cwd=root, capture_output=True, text=True)
        if r.returncode != 0:
            problems.append(f"{where}: exits {r.returncode}")
            continue
        built += 1
for p in problems:
    print(f"doc snippets: {p}")
print(f"doc snippets: {built} built and run, {skipped} marked no-check, {len(problems)} problem(s)")
sys.exit(1 if problems else 0)

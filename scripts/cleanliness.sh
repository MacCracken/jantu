#!/usr/bin/env bash
# jantu — the cleanliness check's per-file part (CLAUDE.md): `cyrius fmt --check` and `cyrius lint` on every source,
# test, bench, fuzz harness, probe and example, the generated f64 tier included, and `cyrius doc --check` on every
# library file, both tiers, and every example. Prints each failure and the count, and exits 1 on any. scripts/gates.sh
# and CI both run it (2.0.1, audit T1); `cyrius vet`, `cyrius audit` and the build's warning count are theirs.
#
#   bash scripts/cleanliness.sh            # from anywhere; works on the repo it lives in
set -u
cd "$(dirname "$0")/.." || exit 2
fails=0
for f in src/*.cyr src/f64/*.cyr tests/*.tcyr tests/f64/*.tcyr tests/*.bcyr tests/f64/*.bcyr tests/*.fcyr tests/*.cyr tests/f64/*.cyr \
    scripts/probes/*.cyr docs/examples/*.cyr; do
    [ -f "$f" ] || continue
    cyrius fmt --check "$f" > /dev/null 2>&1 || { echo "fmt FAIL $f"; fails=$((fails + 1)); }
    # p1 (the math check) and p8 (float hygiene) hold the float traps on purpose: their diagnostics are what they measure.
    case "$f" in scripts/probes/p1_*|scripts/probes/p8_*) continue ;; esac
    cyrius lint "$f" 2>&1 | grep -E '^[1-9][0-9]* warnings?$|: warning' && { echo "  ^ lint $f"; fails=$((fails + 1)); }
done
for f in src/*.cyr src/f64/*.cyr docs/examples/*.cyr; do
    [ -f "$f" ] || continue
    cyrius doc --check "$f" 2>&1 | grep -E '[1-9][0-9]* undocumented' && { echo "  ^ doc $f"; fails=$((fails + 1)); }
done
echo "cleanliness: fmt, lint and doc per file: $fails failure(s)"
[ "$fails" -eq 0 ]

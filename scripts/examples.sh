#!/usr/bin/env bash
# jantu — the examples (port plan §7, M7): 1.2.0's four examples as docs/examples/<name>.cyr, each built on the [lib]
# bundle (dist/jantu.cyr, as a consumer builds) with no warning line of its own. Each one's output must be
# byte-identical to docs/examples/<name>.expected, which scripts/oracle/gen.py writes from the same calls on its
# model (gen.py --check proves the .expected files current).
#
#   bash scripts/examples.sh            # from the project root; exits 1 on any difference
#
# docs/examples/show.cyr is the examples' formatter (Rust's core::fmt text), included by each; it is not a program.
# Nothing here runs Rust (ADR 001).
set -u
cd "$(dirname "$0")/.."
mkdir -p build/examples
n=0
ok=0
for want in docs/examples/*.expected; do
    name=$(basename "$want" .expected)
    src="docs/examples/$name.cyr"
    n=$((n + 1))
    if [ ! -f "$src" ]; then
        echo "examples: $want has no $src"
        continue
    fi
    log="build/examples/$name.build"
    if ! cyrius build "$src" "build/examples/$name" > "$log" 2>&1; then
        tail -20 "$log"
        echo "examples: $src did not build"
        continue
    fi
    warns=$(grep -i warning "$log" | grep -vE '^warning:lib/' | wc -l)
    if [ "$warns" -ne 0 ]; then
        grep -i warning "$log" | grep -vE '^warning:lib/' | head -10
        echo "examples: $src builds with $warns warning lines"
        continue
    fi
    if ! "./build/examples/$name" > "build/examples/$name.out"; then
        echo "examples: build/examples/$name exited nonzero"
        continue
    fi
    if cmp -s "build/examples/$name.out" "$want"; then
        echo "examples: $name.expected identical ($(wc -l < "$want") lines)"
        ok=$((ok + 1))
    else
        diff "build/examples/$name.out" "$want" | head -10
        echo "examples: $name differs from $want"
    fi
done
echo "examples: $ok of $n identical"
[ "$n" -gt 0 ] && [ "$ok" -eq "$n" ]

#!/bin/bash
# Run the benchmark suite and append a labelled run to bench-history.csv.
# Each run starts with a header line: "# <UTC timestamp> v<VERSION> <git sha>[-dirty]".
set -euo pipefail
cd "$(dirname "$0")/.."
SHA="$(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
git diff --quiet HEAD 2>/dev/null || SHA="${SHA}-dirty"
{
  echo "# $(date -u +%Y-%m-%dT%H:%M:%SZ) v$(cat VERSION) ${SHA}"
  cargo bench --all-features --bench benchmarks -- --output-format bencher 2>/dev/null | grep '^test '
  echo
} | tee -a bench-history.csv

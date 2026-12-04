#!/usr/bin/env bash
# jantu — the M0 step 9 probes (port plan §5 step 9; write-ups in docs/development/port-parity.md §0, §4).
#
#   bash scripts/probes/run.sh            # build every probe, run each and print what it measures
#   bash scripts/probes/run.sh --gate     # what scripts/gates.sh runs
#
# - Every probe builds on x86_64 with no warning line, except p8, which holds the float traps on purpose and must give
#   exactly its 10 diagnostics; p8's exponent-literal trap (-D P12_EXPONENT) must be a compile error.
# - p0 (the f32 facts) checks its own facts and exits 1 if one changed, on x86_64 ELF, aarch64 (qemu) and x86_64 PE
#   (wine), one target at a time; its four compile-time variants must fail (or warn) with their messages.
# - p1 (the math check) is a measurement: its output is port-parity.md §0's, and the golden `math` rows gate the
#   helpers it motivates. It builds in --gate and runs outside it.
# - p2 (the exact fmod, 10^6 pairs per precision, then circadian's zeitgeber on 200,000 quadruples) must print exactly
#   scripts/probes/p2_fmod.py's lines on x86_64 ELF, aarch64 and PE.
# - p3 (the binary32 midpoint arguments): the committed list scripts/oracle/f32_midpoints.tsv must check against MPFR
#   (`p3_midpoints.py --check`), and a strided sample (every 2063rd binary32 pattern through each crf32 function, about
#   10^7 arguments) must hash the same on x86_64 ELF, aarch64 and PE. The full scan (`--scan`: all 2^32 inputs of the
#   one-argument functions and every positive powf base at the library's exponents, about 8 minutes on 8 processes)
#   runs by hand.
# - p12 (the binary32 exp's fast path, M2): a strided sample (every 4099th binary32 pattern, about 10^6 arguments) of
#   `_jnt_cr_expf` against its exact path must show no difference and print the same line on x86_64 ELF, aarch64 and
#   PE. The full scan (`p12_expf.py --scan`: all 2^32 patterns, about a minute on 12 processes) runs by hand.
# - p13 (the binary32 log1p's fast path, M4): the same for `_jnt_cr_log1pf` against its exact path, every 4099th
#   pattern on x86_64 ELF, aarch64 and PE. The full scan (`p13_log1pf.py --scan`, all 2^32 patterns) runs by hand.
# - p14 (the binary32 pow's fast path, M4): `_jnt_cr_powf` against its exact path at every 4099th binary32 x with
#   y = 0.75, and on 10^6 seeded (x, y) pairs, on x86_64 ELF, aarch64 and PE. The full runs (`p14_powf.py --scan`: all
#   2^32 x at six exponents; `--pairs`: 2^30 pairs) run by hand.
# - p15 (the binary32 sin's and cos's fast path, M5): `_jnt_cr_sinf` and `_jnt_cr_cosf` against their exact paths,
#   every 4099th pattern on x86_64 ELF, aarch64 and PE. The full scans (`p15_sincosf.py --scan`) run by hand.
# - p11's tests and bench (stress.rs's ten numeric #[test]s and its criterion group, in the f32 conventions, with their
#   `gen_f64.py --file` twins): one driver per tier; the tests must pass on x86_64 ELF, aarch64 and PE in both tiers,
#   and the benches build warning-free here and are timed outside --gate.
# - p4 (slice reductions), p7 (JSON and Debug text, 1.x reads) and p11 (stress.rs at both tiers, the f64 one through
#   `gen_f64.py --file`) check against their Python references' vectors, which this script writes first; p5 (soorat's
#   grid memory through the freelist) checks itself. Each must exit 0 on x86_64 ELF, aarch64 and PE, one target at a
#   time, and p4, p7 and p11 must print the same lines on all three (p5 prints the process's mapped size, which must not
#   move on native x86_64 ELF; under qemu and wine it is the emulator's). The two
#   vector drivers (p4, p11) carry their vectors as static tables, so "large static data" is their one allowed warning.
#   p7's `p7 form` lines (1.x documents' shapes through bayan's tree) must also equal its reference's forms.expect.
# - p6 (the f32 stall table, Python) and p9 (the cost of correct rounding) are measurements, outside --gate, as is p10's
#   stdlib-leaf table (which leaves a bare-metal or AGNOS build of a later module can use).
# - The Python model does not contract a·b − 1 into a fused multiply-add (P8's question; p0 asks it of Cyrius).
# - p10 (platforms) must build warning-free for x86_64 and aarch64 bare-metal ELF and AGNOS userspace.
# Everything is written under build/probes/ (gitignored), never /tmp. Nothing here compiles or runs Rust (ADR 001).
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 2
OUT=build/probes
mkdir -p "$OUT"
GATE=0
[ "${1:-}" = "--gate" ] && GATE=1
FAILED=()

# The Python references' vectors, and p11's generated f64 twin.
python3 -I -B scripts/probes/p4_slices.py "$OUT/p4/vectors.cyr" || FAILED+=("reference p4")
python3 -I -B scripts/probes/p7_json.py "$OUT/p7" | tail -2 || FAILED+=("reference p7")
python3 -I -B scripts/probes/p11_stress.py "$OUT/p11/vectors.cyr" || FAILED+=("reference p11")
python3 -I -B scripts/gen_f64.py . --file scripts/probes/p11_stress.cyr "$OUT/p11_stress64.cyr" || FAILED+=("gen_f64 p11")
python3 -I -B scripts/gen_f64.py . --file scripts/probes/p11_tests.cyr "$OUT/p11_tests64.cyr" || FAILED+=("gen_f64 p11 tests")
python3 -I -B scripts/gen_f64.py . --file scripts/probes/p11_bench.cyr "$OUT/p11_bench64.cyr" || FAILED+=("gen_f64 p11 bench")

# Every probe builds; only p8 warns, and exactly as often as it has diagnosed traps ("large static data" aside).
for p in p0_f32 p1_math p2_fmod p3_midpoints p4_slices p5_soorat_mem p7_json p8_float_hygiene p9_cost p11_driver p12_expf \
    p13_log1pf p14_powf p15_sincosf; do
    if ! cyrius build "scripts/probes/$p.cyr" "$OUT/$p" > "$OUT/$p.build" 2>&1; then
        FAILED+=("build $p")
        grep -vE '^note' "$OUT/$p.build" | head -5
        continue
    fi
    w=$(grep 'warning' "$OUT/$p.build" | grep -vc 'large static data')
    expect=0
    [ "$p" = p8_float_hygiene ] && expect=10
    echo "probe build $p: $w warning lines (expected $expect)"
    [ "$w" -eq "$expect" ] || FAILED+=("build $p: $w warning lines, expected $expect")
done
if cyrius build -D P12_EXPONENT scripts/probes/p8_float_hygiene.cyr "$OUT/p8e" > "$OUT/p8e.build" 2>&1; then
    FAILED+=("p8: an exponent literal compiled")
else
    grep -qE "expected ';', got identifier 'e'" "$OUT/p8e.build" || FAILED+=("p8: the exponent literal's error changed")
    echo "probe build p8 -D P12_EXPONENT: a compile error, as expected"
fi

# p0's compile-time facts: each variant must give its message.
variant() { # variant <define> <grep -E pattern> <error|warning>
    cyrius build -D "$1" scripts/probes/p0_f32.cyr "$OUT/p0v" > "$OUT/p0v.build" 2>&1
    local rc=$?
    if [ "$3" = error ] && [ "$rc" -eq 0 ]; then
        FAILED+=("p0 -D $1: compiled, expected a refusal")
        return
    fi
    if grep -qE "$2" "$OUT/p0v.build"; then
        echo "probe p0 -D $1: $3 as expected"
    else
        FAILED+=("p0 -D $1: the $3 message changed")
    fi
}
variant P0_F32_RETURN "type 'f32' cannot be a fn return type" error
variant P0_F32_CONST "a const takes no type annotation" error
variant P0_F32_GENERIC "unknown type 'f32' as a type argument" error
variant P0_F32_LITERAL "warning.*f32 arithmetic with a non-f32 right operand" warning

# p0's run-time facts on every target, one at a time; each run must print its summary line (wine can truncate).
cyrius build --aarch64 scripts/probes/p0_f32.cyr "$OUT/p0_f32-a64" > "$OUT/p0-a64.build" 2>&1 || FAILED+=("build p0 --aarch64")
cyrius build --win scripts/probes/p0_f32.cyr "$OUT/p0_f32.exe" > "$OUT/p0-pe.build" 2>&1 || FAILED+=("build p0 --win")
facts() { # facts <label> <cmd...>
    local label=$1
    shift
    "$@" > "$OUT/p0-$label.out" 2>&1
    local rc=$?
    local n
    n=$(grep -c '^ok ' "$OUT/p0-$label.out")
    if [ "$rc" -eq 0 ] && grep -q '^p0: 0 facts changed$' "$OUT/p0-$label.out"; then
        echo "probe p0 $label: $n facts hold"
    else
        FAILED+=("p0 $label (exit $rc)")
        grep -E '^FAILED' "$OUT/p0-$label.out" | head -5
    fi
}
facts elf "./$OUT/p0_f32"
facts aarch64 qemu-aarch64 "./$OUT/p0_f32-a64"
facts pe env WINEDEBUG=-all wine "./$OUT/p0_f32.exe"

# No FMA in the Python model: (1 + 2^-30)(1 - 2^-30) - 1 is +0 only when the product rounds first (P8; p0 for Cyrius).
if python3 -I -B -c 'import sys; a = 1.000000000931322574615478515625; b = 0.999999999068677425384521484375; sys.exit(0 if a * b - 1.0 == 0.0 else 1)'; then
    echo "probe p8 python: a*b - 1 rounds the product first (no FMA)"
else
    FAILED+=("python contracts a*b - 1 into an FMA")
fi

# p2 against its reference on every target, one at a time, every line (wine can truncate: the line counts must match).
python3 -I -B scripts/probes/p2_fmod.py > "$OUT/p2.ref" || FAILED+=("reference p2")
cyrius build --aarch64 scripts/probes/p2_fmod.cyr "$OUT/p2_fmod-a64" > "$OUT/p2-a64.build" 2>&1 || FAILED+=("build p2 --aarch64")
cyrius build --win scripts/probes/p2_fmod.cyr "$OUT/p2_fmod.exe" > "$OUT/p2-pe.build" 2>&1 || FAILED+=("build p2 --win")
against() { # against <label> <reference> <cmd...>
    local label=$1 ref=$2
    shift 2
    "$@" > "$OUT/$label.out" 2>&1 || FAILED+=("$label (exit $?)")
    if cmp -s "$OUT/$label.out" "$ref"; then
        echo "probe $label: identical to its reference ($(wc -l < "$ref") lines)"
    else
        FAILED+=("$label differs from its reference")
        diff "$OUT/$label.out" "$ref" | head -6
    fi
}
against p2-elf "$OUT/p2.ref" "./$OUT/p2_fmod"
against p2-aarch64 "$OUT/p2.ref" qemu-aarch64 "./$OUT/p2_fmod-a64"
against p2-pe "$OUT/p2.ref" env WINEDEBUG=-all wine "./$OUT/p2_fmod.exe"

# p4, p5, p7, p11 on every target, one at a time: each exits 0 with its summary line, and p4, p7 and p11 print the same
# lines everywhere (wine can truncate: the whole output is compared).
selfcheck() { # selfcheck <probe> <summary pattern> <same|own>
    local p=$1 pat=$2 mode=$3 label
    cyrius build --aarch64 "scripts/probes/$p.cyr" "$OUT/$p-a64" > "$OUT/$p-a64.build" 2>&1 || FAILED+=("build $p --aarch64")
    cyrius build --win "scripts/probes/$p.cyr" "$OUT/$p.exe" > "$OUT/$p-pe.build" 2>&1 || FAILED+=("build $p --win")
    for label in elf aarch64 pe; do
        local rc
        case $label in
            elf) "./$OUT/$p" > "$OUT/$p-$label.out" 2>&1; rc=$? ;;
            aarch64) qemu-aarch64 "./$OUT/$p-a64" > "$OUT/$p-$label.out" 2>&1; rc=$? ;;
            pe) env WINEDEBUG=-all wine "./$OUT/$p.exe" > "$OUT/$p-$label.out" 2>&1; rc=$?
                # wine can drop the tail of a program's output on a loaded host and still exit 0 (seen on p7 at a
                # load average of 16). A run shorter than ELF's gets one more try, named here; a real difference
                # repeats, and the comparison below still sees every line.
                if [ "$rc" -eq 0 ] && [ "$(wc -l < "$OUT/$p-$label.out")" -lt "$(wc -l < "$OUT/$p-elf.out")" ]; then
                    echo "probe $p pe: output truncated ($(wc -l < "$OUT/$p-$label.out") of" \
                        "$(wc -l < "$OUT/$p-elf.out") lines), run again"
                    env WINEDEBUG=-all wine "./$OUT/$p.exe" > "$OUT/$p-$label.out" 2>&1; rc=$?
                fi ;;
        esac
        if [ "$rc" -eq 0 ] && ! grep -q 'FAILED' "$OUT/$p-$label.out" && grep -qE "$pat" "$OUT/$p-$label.out"; then
            echo "probe $p $label: $(grep -E "$pat" "$OUT/$p-$label.out" | tail -1)"
        else
            FAILED+=("$p $label (exit $rc)")
            grep -E 'FAILED|^  ' "$OUT/$p-$label.out" | head -5
        fi
        if [ "$p" = p5_soorat_mem ] && [ "$label" = elf ]; then
            # Native only: under qemu-user and wine /proc/self/statm describes the emulator's process.
            local vm
            vm=$(grep -E '^p5 address space before and after' "$OUT/$p-$label.out" | sed -E 's/.*: ([0-9]+) ([0-9]+)$/\1 \2/')
            if [ -n "$vm" ] && [ "${vm% *}" = "${vm#* }" ]; then
                echo "probe $p $label: no address-space growth over 10,000 cycles (${vm% *} pages)"
            else
                FAILED+=("$p $label: the address space moved over 10,000 cycles (${vm:-unreadable})")
            fi
            vm=$(grep -E '^p5 field address space before and after' "$OUT/$p-$label.out" \
                | sed -E 's/.*: ([0-9]+) ([0-9]+)$/\1 \2/')
            if [ -n "$vm" ] && [ "${vm% *}" = "${vm#* }" ]; then
                echo "probe $p $label: no address-space growth over 10,000 field cycles (${vm% *} pages)"
            else
                FAILED+=("$p $label: the address space moved over 10,000 field cycles (${vm:-unreadable})")
            fi
        fi
        if [ "$mode" = same ] && [ "$label" != elf ] && ! cmp -s "$OUT/$p-elf.out" "$OUT/$p-$label.out"; then
            FAILED+=("$p $label: its output differs from x86_64 ELF's")
        fi
    done
}
selfcheck p4_slices '^p4: 0 differences$' same
selfcheck p5_soorat_mem '^p5 a freed 4,096-byte class block is reused on every one of 10,000 cycles: ok$' own
selfcheck p7_json '^p7: differences 0$' same
if grep '^p7 form ' "$OUT/p7_json-elf.out" | cmp -s - "$OUT/p7/forms.expect"; then
    echo "probe p7_json forms: $(wc -l < "$OUT/p7/forms.expect") documents, the trees its reference expects"
else
    FAILED+=("p7 forms differ from forms.expect")
    grep '^p7 form ' "$OUT/p7_json-elf.out" | diff - "$OUT/p7/forms.expect" | head -6
fi
selfcheck p11_driver '^p11: 0 differences$' same

# p11's tests and bench in both tiers: a driver per tier includes the stdlib leaf, the math files, the tier's stress
# module and the tier's test or bench file.
p11driver() { # p11driver <driver> <stdlib leaf> <module> <file> <entry fn>
    printf 'include "%s"\ninclude "src/crmath_data.cyr"\ninclude "src/crmath.cyr"\ninclude "src/crf32.cyr"\n' "$2" > "$1"
    printf 'include "src/mathx.cyr"\ninclude "%s"\ninclude "%s"\nalloc_init();\nvar p11_rc = %s();\n' "$3" "$4" "$5" >> "$1"
    printf 'sys_exit_group(p11_rc);\n' >> "$1"
}
p11driver "$OUT/p11t32.cyr" lib/assert.cyr scripts/probes/p11_stress.cyr scripts/probes/p11_tests.cyr p11t_run
p11driver "$OUT/p11t64.cyr" lib/assert.cyr "$OUT/p11_stress64.cyr" "$OUT/p11_tests64.cyr" p11t_run
p11driver "$OUT/p11b32.cyr" lib/bench.cyr scripts/probes/p11_stress.cyr scripts/probes/p11_bench.cyr p11b_run
p11driver "$OUT/p11b64.cyr" lib/bench.cyr "$OUT/p11_stress64.cyr" "$OUT/p11_bench64.cyr" p11b_run
for d in p11t32 p11t64 p11b32 p11b64; do
    if cyrius build "$OUT/$d.cyr" "$OUT/$d" > "$OUT/$d.build" 2>&1; then
        w=$(grep -c 'warning' "$OUT/$d.build")
        [ "$w" -eq 0 ] || FAILED+=("build $d: $w warning lines")
    else
        FAILED+=("build $d")
        grep -vE '^note' "$OUT/$d.build" | head -3
    fi
done
for d in p11t32 p11t64; do
    cyrius build --aarch64 "$OUT/$d.cyr" "$OUT/$d-a64" > "$OUT/$d-a64.build" 2>&1 || FAILED+=("build $d --aarch64")
    cyrius build --win "$OUT/$d.cyr" "$OUT/$d.exe" > "$OUT/$d-pe.build" 2>&1 || FAILED+=("build $d --win")
    for label in elf aarch64 pe; do
        case $label in
            elf) "./$OUT/$d" > "$OUT/$d-$label.out" 2>&1 ;;
            aarch64) qemu-aarch64 "./$OUT/$d-a64" > "$OUT/$d-$label.out" 2>&1 ;;
            pe) env WINEDEBUG=-all wine "./$OUT/$d.exe" > "$OUT/$d-$label.out" 2>&1 ;;
        esac
        rc=$?
        if [ "$rc" -eq 0 ] && grep -qE '^[1-9][0-9]* passed, 0 failed' "$OUT/$d-$label.out"; then
            echo "probe $d $label: $(grep -E 'passed' "$OUT/$d-$label.out" | tail -1)"
        else
            FAILED+=("$d $label (exit $rc)")
            grep -E 'FAIL' "$OUT/$d-$label.out" | head -5
        fi
    done
done

# p3: the committed midpoint list against MPFR.
if python3 -I -B scripts/probes/p3_midpoints.py --check > "$OUT/p3-check.out" 2>&1; then
    tail -1 "$OUT/p3-check.out"
else
    FAILED+=("p3 --check")
    tail -5 "$OUT/p3-check.out"
fi

# p3's strided sample on every target, one at a time: the five crf32 functions (powf at 0.75) over every 2063rd
# binary32 pattern, each result hashed; the lines must be the same everywhere.
cyrius build --aarch64 scripts/probes/p3_midpoints.cyr "$OUT/p3_midpoints-a64" > "$OUT/p3-a64.build" 2>&1 || FAILED+=("build p3 --aarch64")
cyrius build --win scripts/probes/p3_midpoints.cyr "$OUT/p3_midpoints.exe" > "$OUT/p3-pe.build" 2>&1 || FAILED+=("build p3 --win")
p3sample() { # p3sample <label> <cmd...>
    local label=$1 f
    shift
    : > "$OUT/p3-sample-$label.out"
    for f in 0 1 2 3 4; do
        env P3_FN=$f P3_START=0 P3_END=4294967296 P3_STEP=2063 P3_HASH=1 P3_Y=1061158912 "$@" \
            >> "$OUT/p3-sample-$label.out" 2>&1 || FAILED+=("p3 sample $label fn $f")
    done
}
p3sample elf "./$OUT/p3_midpoints"
p3sample aarch64 qemu-aarch64 "./$OUT/p3_midpoints-a64"
p3sample pe env WINEDEBUG=-all wine "./$OUT/p3_midpoints.exe"
n=$(grep -c '^p3 hash ' "$OUT/p3-sample-elf.out")
if [ "$n" -eq 5 ] && cmp -s "$OUT/p3-sample-elf.out" "$OUT/p3-sample-aarch64.out" \
    && cmp -s "$OUT/p3-sample-elf.out" "$OUT/p3-sample-pe.out"; then
    echo "probe p3 sample: $(awk '/^p3 [0-9]/ {s += $(NF-1)} END {print s}' "$OUT/p3-sample-elf.out") arguments, the same 5 hashes on ELF, aarch64 and PE"
else
    FAILED+=("p3 sample: the hashes differ across targets ($n hash lines on ELF)")
    diff "$OUT/p3-sample-elf.out" "$OUT/p3-sample-aarch64.out" | head -4
    diff "$OUT/p3-sample-elf.out" "$OUT/p3-sample-pe.out" | head -4
fi

# p12's strided sample on every target, one at a time: the fast binary32 exp against its exact path, every 4099th
# pattern; no difference, and the same line everywhere (the fast path's largest error and its fallbacks included).
cyrius build --aarch64 scripts/probes/p12_expf.cyr "$OUT/p12_expf-a64" > "$OUT/p12-a64.build" 2>&1 || FAILED+=("build p12 --aarch64")
cyrius build --win scripts/probes/p12_expf.cyr "$OUT/p12_expf.exe" > "$OUT/p12-pe.build" 2>&1 || FAILED+=("build p12 --win")
p12sample() { # p12sample <label> <cmd...>
    local label=$1
    shift
    env P12_START=0 P12_END=4294967296 P12_STEP=4099 "$@" > "$OUT/p12-sample-$label.out" 2>&1 \
        || FAILED+=("p12 sample $label")
}
p12sample elf "./$OUT/p12_expf"
p12sample aarch64 qemu-aarch64 "./$OUT/p12_expf-a64"
p12sample pe env WINEDEBUG=-all wine "./$OUT/p12_expf.exe"
if grep -q ' 0 differ, ' "$OUT/p12-sample-elf.out" && cmp -s "$OUT/p12-sample-elf.out" "$OUT/p12-sample-aarch64.out" \
    && cmp -s "$OUT/p12-sample-elf.out" "$OUT/p12-sample-pe.out"; then
    echo "probe p12 sample: $(cat "$OUT/p12-sample-elf.out"), the same on ELF, aarch64 and PE"
else
    FAILED+=("p12 sample: a difference, or the targets disagree")
    head -3 "$OUT/p12-sample-elf.out" "$OUT/p12-sample-aarch64.out" "$OUT/p12-sample-pe.out"
fi

# p13's strided sample on every target, one at a time: the fast binary32 log1p against its exact path, every 4099th
# pattern; no difference, and the same line on all three.
cyrius build --aarch64 scripts/probes/p13_log1pf.cyr "$OUT/p13_log1pf-a64" > "$OUT/p13-a64.build" 2>&1 \
    || FAILED+=("build p13 --aarch64")
cyrius build --win scripts/probes/p13_log1pf.cyr "$OUT/p13_log1pf.exe" > "$OUT/p13-pe.build" 2>&1 || FAILED+=("build p13 --win")
p13sample() { # p13sample <label> <cmd...>
    local label=$1
    shift
    env P13_START=0 P13_END=4294967296 P13_STEP=4099 "$@" > "$OUT/p13-sample-$label.out" 2>&1 \
        || FAILED+=("p13 sample $label")
}
p13sample elf "./$OUT/p13_log1pf"
p13sample aarch64 qemu-aarch64 "./$OUT/p13_log1pf-a64"
p13sample pe env WINEDEBUG=-all wine "./$OUT/p13_log1pf.exe"
if grep -q ' 0 differ, ' "$OUT/p13-sample-elf.out" && cmp -s "$OUT/p13-sample-elf.out" "$OUT/p13-sample-aarch64.out" \
    && cmp -s "$OUT/p13-sample-elf.out" "$OUT/p13-sample-pe.out"; then
    echo "probe p13 sample: $(cat "$OUT/p13-sample-elf.out"), the same on ELF, aarch64 and PE"
else
    FAILED+=("p13 sample: a difference, or the targets disagree")
    head -3 "$OUT/p13-sample-elf.out" "$OUT/p13-sample-aarch64.out" "$OUT/p13-sample-pe.out"
fi

# p14's samples on every target, one at a time: the fast binary32 pow against its exact path, every 4099th x at
# y = 0.75 and 10^6 seeded (x, y) pairs; no difference, and the same lines on all three.
cyrius build --aarch64 scripts/probes/p14_powf.cyr "$OUT/p14_powf-a64" > "$OUT/p14-a64.build" 2>&1 \
    || FAILED+=("build p14 --aarch64")
cyrius build --win scripts/probes/p14_powf.cyr "$OUT/p14_powf.exe" > "$OUT/p14-pe.build" 2>&1 \
    || FAILED+=("build p14 --win")
p14sample() { # p14sample <label> <cmd...>
    local label=$1
    shift
    { env P14_Y=1061158912 P14_START=0 P14_END=4294967296 P14_STEP=4099 "$@" \
        && env P14_PAIRS=1000000 P14_SEED=7 "$@"; } > "$OUT/p14-sample-$label.out" 2>&1 || FAILED+=("p14 sample $label")
}
p14sample elf "./$OUT/p14_powf"
p14sample aarch64 qemu-aarch64 "./$OUT/p14_powf-a64"
p14sample pe env WINEDEBUG=-all wine "./$OUT/p14_powf.exe"
if [ "$(grep -c ' 0 differ, ' "$OUT/p14-sample-elf.out")" = 2 ] \
    && cmp -s "$OUT/p14-sample-elf.out" "$OUT/p14-sample-aarch64.out" \
    && cmp -s "$OUT/p14-sample-elf.out" "$OUT/p14-sample-pe.out"; then
    echo "probe p14 samples: $(tr '\n' ';' < "$OUT/p14-sample-elf.out") the same on ELF, aarch64 and PE"
else
    FAILED+=("p14 samples: a difference, or the targets disagree")
    head -3 "$OUT/p14-sample-elf.out" "$OUT/p14-sample-aarch64.out" "$OUT/p14-sample-pe.out"
fi

# p15's samples on every target, one at a time: the fast binary32 sin and cos against their exact paths, every 4099th
# pattern; no difference, and the same lines on all three.
cyrius build --aarch64 scripts/probes/p15_sincosf.cyr "$OUT/p15_sincosf-a64" > "$OUT/p15-a64.build" 2>&1 \
    || FAILED+=("build p15 --aarch64")
cyrius build --win scripts/probes/p15_sincosf.cyr "$OUT/p15_sincosf.exe" > "$OUT/p15-pe.build" 2>&1 \
    || FAILED+=("build p15 --win")
p15sample() { # p15sample <label> <cmd...>
    local label=$1
    shift
    { env P15_FN=0 P15_START=0 P15_END=4294967296 P15_STEP=4099 "$@" \
        && env P15_FN=1 P15_START=0 P15_END=4294967296 P15_STEP=4099 "$@"; } > "$OUT/p15-sample-$label.out" 2>&1 \
        || FAILED+=("p15 sample $label")
}
p15sample elf "./$OUT/p15_sincosf"
p15sample aarch64 qemu-aarch64 "./$OUT/p15_sincosf-a64"
p15sample pe env WINEDEBUG=-all wine "./$OUT/p15_sincosf.exe"
if [ "$(grep -c ' 0 differ, ' "$OUT/p15-sample-elf.out")" = 2 ] \
    && cmp -s "$OUT/p15-sample-elf.out" "$OUT/p15-sample-aarch64.out" \
    && cmp -s "$OUT/p15-sample-elf.out" "$OUT/p15-sample-pe.out"; then
    echo "probe p15 samples: $(tr '\n' ';' < "$OUT/p15-sample-elf.out") the same on ELF, aarch64 and PE"
else
    FAILED+=("p15 samples: a difference, or the targets disagree")
    head -3 "$OUT/p15-sample-elf.out" "$OUT/p15-sample-aarch64.out" "$OUT/p15-sample-pe.out"
fi

# p10: the library on the bare-metal and AGNOS targets, warning-free.
for t in --target=x86_64-bare-metal-elf --target=aarch64-bare-metal-elf --agnos; do
    if cyrius build $t scripts/probes/p10_platforms.cyr "$OUT/p10" > "$OUT/p10.build" 2>&1; then
        w=$(grep -c 'warning' "$OUT/p10.build")
        echo "probe p10 $t: builds, $w warning lines"
        [ "$w" -eq 0 ] || FAILED+=("p10 $t: $w warning lines")
    else
        FAILED+=("p10 $t: does not build")
        grep -vE '^note' "$OUT/p10.build" | head -3
    fi
done

# The measurements (outside --gate).
if [ "$GATE" -eq 0 ]; then
    echo "=== p1 (the math check; port-parity.md §0)"
    "./$OUT/p1_math" | tail -25
    echo "=== p8 (float hygiene: what the unflagged traps compute)"
    "./$OUT/p8_float_hygiene" | tail -8
    echo "=== p6 (the f32 stall table; ADR 005)"
    python3 -I -B scripts/probes/p6_f32_stall.py
    echo "=== p10 (the stdlib leaves on bare metal and AGNOS: builds, rc and warning lines)"
    for leaf in ALLOC FREELIST STRB BAYAN FMTF PRINT; do
        for inc in "" P10_INCLUDE_STDLIB; do
            line="  $leaf${inc:+ (named includes)}:"
            for t in --target=x86_64-bare-metal-elf --target=aarch64-bare-metal-elf --agnos; do
                cyrius build -D "P10_LEAF_$leaf" ${inc:+-D $inc} $t scripts/probes/p10_platforms.cyr "$OUT/p10l" \
                    > "$OUT/p10l.build" 2>&1
                line="$line ${t#--target=} rc $? w $(grep -c warning "$OUT/p10l.build");"
            done
            echo "$line"
        done
    done
    echo "=== p11 (stress's criterion group in both tiers; Rust 1.2.0's recover: 20 ns)"
    "./$OUT/p11b32" | grep -E 'avg'
    "./$OUT/p11b64" | grep -E 'avg'
    echo "=== p9 (the cost of correct rounding)"
    "./$OUT/p9_cost" | grep -E 'avg' 
fi

if [ "${#FAILED[@]}" -gt 0 ]; then
    echo "probes FAILED: ${#FAILED[@]}"
    printf '  %s\n' "${FAILED[@]}"
    exit 1
fi
echo "probes: all ok"

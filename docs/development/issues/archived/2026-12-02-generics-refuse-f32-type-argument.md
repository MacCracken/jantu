<!-- FILED 2026-12-02 as cyrius docs/development/issues/2026-12-02-generics-refuse-f32-type-argument.md, with a Placement line, a Related line and sharira's section added. Do not file again. -->

# Generics refuse `f32` as a type argument, so one source cannot serve both float precisions

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). cyrius 6.7.21 takes `f32` as a type argument, and
`scripts/probes/p0_f32.cyr` pins that a generic body gives the binary32 result. jantu keeps its generated f64 tier:
the two tiers' structs and functions are public under their own names (ADR 005), so generic bodies would still need a
second set of names over them. Whether to write them is a decision for the roadmap, no longer a gap in the language.
It was opened as a feature request, verified on cyrius 6.7.18 (x86_64), 2026-12-02.
**Discovered:** 2026-12-02, by jantu's Rust → Cyrius port (probe P0, `jantu/scripts/probes/p0_f32.cyr -D P0_F32_GENERIC`;
port plan §0.3, ledger L5).
**Severity:** Low–medium. Nothing is wrong; a library that serves both precisions must generate one tier from the
other.

## Summary

```cyrius
fn p0_twice<T>(x: T): T { var r: T = x + x; return r; }
fn p0_generic(): i64 { var a: f32 = 1.5; var b: f32 = p0_twice<f32>(a); return load32(&b); }
# error: unknown type 'f32' as a type argument
```

`f64` and the integer types are accepted. jantu 2.0.0 ships an f32 tier with 1.2.0's types, and 2.1.0 adds an f64
tier with the same formulas (its ADR 005). With `f32` refused, the f64 tier cannot be a generic instance.

## What the port does meanwhile

The f32 tier is written by hand to a set of conventions:
- literals as `f32_from(<decimal>)`;
- results as bits in an `i64`, marked `# f32`;
- transcendentals through `_jnt_cr_<fn>f`.

`jantu/scripts/gen_f64.py` rewrites each f32 module, test and bench into its f64 twin, and refuses anything outside
the rules. Probe P11 shows it works on a real module (`jantu/docs/development/port-parity.md` §4.7): stress.rs's numeric
surface, its tests and its bench give 0 differences in both tiers against their models, on three targets.

The cost is a second source of truth: a transform script, a second bundle (`[lib.f64]`), and comments that the
transform rewrites along with the code.

## Ask

Accept `f32` as a type argument wherever `f64` is accepted. Arithmetic and comparisons on a `T` value should be typed
by the argument, and a `T` return should come back as the argument's type. That part depends on `: f32` returns
(issue 2026-11-15-f32-returns-consts-and-f16). jantu would then replace `gen_f64.py` with generic functions
instantiated at both precisions.

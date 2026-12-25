<!-- Draft for cyrius: appended to docs/development/issues/2026-11-11-f64-min-max-drop-nan-only-as-first-operand.md -->

**Status:** CLOSED 2026-12-24, in jantu 2.2.0 (cyrius 6.7.24). `lib/math.cyr` has Rust's float surface at both widths
since cyrius 6.7.21. jantu takes `f32_fmod`, `f64_fmod` (6.7.21) and `f32_from_i64` (6.7.23) from it. It keeps its own
`_jnt_max`, `_jnt_min`, `_jnt_clamp`, `_jnt_is_nan`, `_jnt_is_finite`, `_jnt_abs` and their f64 twins: they are
inlined into the caller, which the stdlib's are not, and with two NaN operands they give the first, as Rust does,
where `f64_max` and `f64_min` give the second.

## Also needed: jantu (2026-12-02, cyrius 6.7.18), at f32 as well

jantu (Rust 1.2.0 → Cyrius 2.0.0) is f32 throughout, and its 2.1.0 adds a generated f64 tier. 1.2.0 calls:
- `.clamp(` 97 times, `.max(` 19 times and `.min(` twice;
- `clamp01` = `x.max(0.0).min(1.0)`, its NaN-sanitising clamp for `DriveLevel` and `HierarchyPosition`;
- `is_nan`, `is_finite`, and a saturating `as usize` in soorat's grid binning.

All of them are needed at both precisions.

**Measured** (`jantu/docs/development/port-parity.md` §3a, shadow lines on the golden rows). Against Rust's semantics:
- `f64_min` and `f64_max` each differ on 45 rows, all with a NaN second operand;
- `f64_to` for `as usize` differs on 25 rows (negatives, and 2⁶³ and past);
- `f64_clamp` agrees on all 272.

ganita's f32 `min` and `max` differ from Rust on NaN too, so jantu cannot use them either.

**Stand-ins** (`jantu/src/mathx.cyr`, ledger L3). `_jnt_max`, `_jnt_min`, `_jnt_clamp`, `_jnt_clamp01`, `_jnt_is_nan`,
`_jnt_is_finite`, `_jnt_abs`, `_jnt_to_usize` and `_jnt_of_int`, each with an f64 twin. The golden `math` rows gate them
on four targets.

**Ask.** The surface this issue asks for, at f32 too: `f32_min`, `f32_max`, `f32_clamp`, `f32_is_nan`, `f32_is_finite`
and a saturating f32 → unsigned conversion, with Rust's NaN and signed-zero rules.

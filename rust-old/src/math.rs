//! Float math shims.
//!
//! `core` provides no transcendental `f32` functions. With the `std` feature,
//! jantu uses the platform's float intrinsics (fastest). Without it, it falls
//! back to [`libm`], which keeps the crate genuinely `no_std` (no hidden
//! reliance on a dependency linking `std`) and gives bit-identical results on
//! every platform.
//!
//! `sqrt` always goes through `libm`: IEEE 754 square root is correctly
//! rounded, so both paths agree bit-for-bit, and `libm` lowers it to the
//! hardware instruction on targets that have one.

/// Pick the `std` intrinsic when available, otherwise the `libm` routine.
macro_rules! std_or_libm {
    ($(#[$m:meta])* $name:ident($($arg:ident),+) => $method:ident / $libm:ident) => {
        $(#[$m])*
        #[inline(always)]
        pub(crate) fn $name($($arg: f32),+) -> f32 {
            #[cfg(feature = "std")]
            {
                std_or_libm!(@std $method $($arg),+)
            }
            #[cfg(not(feature = "std"))]
            {
                libm::$libm($($arg),+)
            }
        }
    };
    (@std $method:ident $x:ident) => { $x.$method() };
    (@std $method:ident $x:ident, $y:ident) => { $x.$method($y) };
}

std_or_libm!(
    /// `e^x`.
    exp(x) => exp / expf
);
std_or_libm!(
    /// Natural logarithm `ln(1 + x)`, accurate for small `x`.
    ln_1p(x) => ln_1p / log1pf
);
std_or_libm!(
    /// Cosine of `x` (radians).
    cos(x) => cos / cosf
);
std_or_libm!(
    /// Sine of `x` (radians).
    sin(x) => sin / sinf
);
std_or_libm!(
    /// `x^y`.
    powf(x, y) => powf / powf
);

/// Square root (correctly rounded on every path).
#[inline(always)]
pub(crate) fn sqrt(x: f32) -> f32 {
    libm::sqrtf(x)
}

/// Smallest integer greater than or equal to `x`.
#[cfg(feature = "soorat-compat")]
#[inline(always)]
pub(crate) fn ceil(x: f32) -> f32 {
    libm::ceilf(x)
}

/// Clamp to `[0, 1]`, mapping NaN to `0.0`.
///
/// `f32::clamp` propagates NaN; `f32::max` returns the non-NaN operand, so this
/// form sanitizes NaN at no extra cost. Used by the clamped newtypes to uphold
/// their `[0, 1]` invariant.
#[inline(always)]
#[expect(
    clippy::manual_clamp,
    reason = "f32::clamp propagates NaN; max/min deliberately map NaN to 0.0"
)]
pub(crate) fn clamp01(x: f32) -> f32 {
    x.max(0.0).min(1.0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn matches_reference_values() {
        assert!((exp(1.0) - core::f32::consts::E).abs() < 1e-6);
        assert!((ln_1p(core::f32::consts::E - 1.0) - 1.0).abs() < 1e-6);
        assert!((cos(0.0) - 1.0).abs() < 1e-6);
        assert!(sin(core::f32::consts::PI).abs() < 1e-6);
        assert!((sqrt(16.0) - 4.0).abs() < 1e-6);
        assert!((powf(2.0, 10.0) - 1024.0).abs() < 1e-3);
    }

    #[test]
    fn std_and_libm_paths_agree() {
        // Whichever path this build uses must match libm to within a few ULP.
        for i in -40..=40 {
            let x = i as f32 * 0.37;
            let close = |a: f32, b: f32| (a - b).abs() <= 4.0 * f32::EPSILON * a.abs().max(1.0);
            assert!(close(exp(x * 0.25), libm::expf(x * 0.25)), "exp({x})");
            assert!(close(cos(x), libm::cosf(x)), "cos({x})");
            assert!(close(sin(x), libm::sinf(x)), "sin({x})");
            if x > -1.0 {
                assert!(close(ln_1p(x), libm::log1pf(x)), "ln_1p({x})");
            }
            if x > 0.0 {
                assert!(close(powf(x, 0.75), libm::powf(x, 0.75)), "powf({x})");
            }
        }
    }

    #[test]
    fn clamp01_sanitizes() {
        assert_eq!(clamp01(f32::NAN), 0.0);
        assert_eq!(clamp01(-1.0), 0.0);
        assert_eq!(clamp01(2.0), 1.0);
        assert_eq!(clamp01(f32::INFINITY), 1.0);
        assert_eq!(clamp01(f32::NEG_INFINITY), 0.0);
        assert_eq!(clamp01(0.25), 0.25);
    }
}

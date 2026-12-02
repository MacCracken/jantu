use crate::math;
use serde::{Deserialize, Serialize};

/// Pack hunting coordination phase.
///
/// # Examples
///
/// ```
/// use jantu::pack::HuntPhase;
///
/// let phase = HuntPhase::Stalking;
/// assert_ne!(phase, HuntPhase::Feeding);
/// ```
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[non_exhaustive]
pub enum HuntPhase {
    /// Scanning for prey.
    Searching,
    /// Approaching undetected.
    Stalking,
    /// Active pursuit.
    Chasing,
    /// Surrounding the prey.
    Encircling,
    /// The kill attempt.
    Attack,
    /// Post-kill consumption.
    Feeding,
}

/// Pack hunting success probability based on pack size and prey size ratio.
///
/// ```
/// use jantu::pack::hunt_success_probability;
///
/// let small_pack = hunt_success_probability(2, 1.0);
/// let large_pack = hunt_success_probability(8, 1.0);
/// assert!(large_pack > small_pack);
/// assert!(hunt_success_probability(100, 0.1) <= 0.95); // capped
/// ```
#[must_use]
pub fn hunt_success_probability(pack_size: u32, prey_difficulty: f32) -> f32 {
    // Saturating exponential: more pack members → higher success, diminishing returns
    let size_factor = 1.0 - math::exp(-0.3 * pack_size as f32);
    // Negative difficulty would divide by ~0 or flip the sign.
    (size_factor / (prey_difficulty.max(0.0) + 0.01)).clamp(0.0, 0.95)
}

/// Food share based on dominance hierarchy.
///
/// Each pack member `i` of `n` carries weight `i/n + 0.1`; a member's share is
/// `(rank + 0.1) / Σ weights`. Constant time for any pack size.
///
/// ```
/// use jantu::pack::food_share;
///
/// let alpha = food_share(0.9, 5);
/// let omega = food_share(0.1, 5);
/// assert!(alpha > omega);
/// ```
#[must_use]
pub fn food_share(rank: f32, pack_size: u32) -> f32 {
    if pack_size == 0 {
        return 0.0;
    }
    // Higher rank gets disproportionately more.
    // Σ_{i=0}^{n-1} (i/n + 0.1) = (n - 1)/2 + 0.1·n — closed form of the
    // arithmetic series (previously an O(n) loop: ~4·10⁹ iterations at u32::MAX).
    let n = pack_size as f32;
    let total_weight = (n - 1.0) * 0.5 + 0.1 * n;
    (rank + 0.1) / total_weight
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn serde_roundtrip_hunt_phase() {
        for p in [
            HuntPhase::Searching,
            HuntPhase::Stalking,
            HuntPhase::Chasing,
            HuntPhase::Encircling,
            HuntPhase::Attack,
            HuntPhase::Feeding,
        ] {
            let json = serde_json::to_string(&p).unwrap();
            let p2: HuntPhase = serde_json::from_str(&json).unwrap();
            assert_eq!(p, p2);
        }
    }

    #[test]
    fn larger_pack_better_success() {
        let small = hunt_success_probability(2, 1.0);
        let large = hunt_success_probability(8, 1.0);
        assert!(large > small);
    }

    #[test]
    fn harder_prey_lower_success() {
        let easy = hunt_success_probability(5, 0.5);
        let hard = hunt_success_probability(5, 2.0);
        assert!(easy > hard);
    }

    #[test]
    fn alpha_gets_more_food() {
        let alpha_share = food_share(0.9, 5);
        let omega_share = food_share(0.1, 5);
        assert!(alpha_share > omega_share);
    }

    #[test]
    fn success_capped_at_95() {
        let prob = hunt_success_probability(100, 0.1);
        assert!(prob <= 0.95);
    }

    #[test]
    fn negative_difficulty_does_not_blow_up() {
        let p = hunt_success_probability(5, -0.01);
        assert!((0.0..=0.95).contains(&p));
        assert_eq!(p, hunt_success_probability(5, 0.0));
    }

    #[test]
    fn food_share_closed_form_matches_series() {
        // The O(1) closed form must agree with the original O(n) summation.
        for n in 1..=500u32 {
            let series: f32 = (0..n).map(|i| i as f32 / n as f32 + 0.1).sum();
            for rank in [0.0, 0.3, 1.0] {
                let expected = (rank + 0.1) / series;
                let got = food_share(rank, n);
                assert!(
                    ((got - expected) / expected).abs() < 1e-4,
                    "n={n} rank={rank}: got {got}, expected {expected}"
                );
            }
        }
    }

    #[test]
    fn food_share_huge_pack_is_constant_time_and_finite() {
        let s = food_share(1.0, u32::MAX);
        assert!(s.is_finite() && s > 0.0);
        assert_eq!(food_share(0.5, 0), 0.0);
    }
}

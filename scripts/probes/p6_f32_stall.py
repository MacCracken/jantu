"""Probe 6 (port plan §5 step 9, P6): what binary32 costs jantu's stateful updates, in both tiers — ADR 005's evidence.

    python3 -I -B scripts/probes/p6_f32_stall.py            # the tables, as Markdown

Every stateful update of jantu 1.2.0 (rust-old/src, read as text) is modelled in the source's operation order, once
with every operation rounded to binary32 and exp correctly rounded to binary32 (the f32 tier, which is 1.2.0's
arithmetic with correct rounding), and once in binary64 (the f64 tier), with MPFR's exp (scripts/oracle/mpfr_ref.py).
Two measurements:
- **Stall thresholds**: the parameter below which one update no longer moves the state at all (the per-step change
  is under half an ulp of the state), found by bisection on the model itself, at dt = 1/60, 1/30, 0.1 and 1.
- **Rate errors**: the effective rate over 1,000 steps against the exact one, at chosen points near the thresholds.

The updates (rust-old/src):
- stress.rs `recover(dt, safety)`: acute *= exp(−0.1·(0.5 + 0.5·safety)·dt); chronic *= exp(−0.005·safety·resilience·dt);
  resilience += 0.01·dt·safety·(1 − acute), clamped to 1;
- stress.rs `apply_stressor(i)`: chronic += i·0.05·(2 − resilience);
- habituation.rs `decay(dt, params)`: habituation *= exp(−habituation_decay·dt), sensitization *= exp(−sensitization_decay·dt);
  `expose(i, params)`: sensitization += sensitization_rate·i (no ceiling);
- memory.rs `forget(dt)`: strength *= exp(−0.01/(1 + 0.2·reinforcement_count)·dt);
- instinct.rs `DriveLevel::increase(a)` / `decrease(a)`: level ± a, clamped;
- territory.rs `TerritoryMark::decay(r)`: strength − r, floored at 0;
- swarm.rs `Pheromone::evaporate(r)`: strength *= 1 − r.
Nothing here runs Rust (ADR 001).
"""
import importlib.util
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("mpfr_ref", ROOT / "scripts" / "oracle" / "mpfr_ref.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

DTS = [("1/60", 1.0 / 60.0), ("1/30", 1.0 / 30.0), ("0.1", 0.1), ("1", 1.0)]


class Tier:
    def __init__(self, width):
        self.r = M.f32 if width == 32 else (lambda x: x)
        self.exp = (lambda x: M.expf(M.f32(x))) if width == 32 else M.exp
        self.name = f"f{width}"


T32, T64 = Tier(32), Tier(64)


def decay_factor(t, k, dt):
    """exp(−k·dt) as the tier computes it: k·dt rounded, negated, exp rounded."""
    r = t.r
    return t.exp(-r(r(k) * r(dt)))


def stall_k(t, dt):
    """The largest decay rate k at which one `x *= exp(−k·dt)` step leaves x = 0.75 unchanged."""
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        x = t.r(0.75)
        if t.r(x * decay_factor(t, mid, dt)) == x:
            lo = mid
        else:
            hi = mid
    return lo


def stall_add(t, x0):
    """The largest increment a at which x0 + a rounds back to x0 (the tier's half-ulp, from below)."""
    lo, hi = 0.0, 1.0
    x = t.r(x0)
    for _ in range(200):
        mid = (lo + hi) / 2
        if t.r(x + t.r(mid)) == x:
            lo = mid
        else:
            hi = mid
    return lo


def eff_decay_rate(t, k, dt, n=1000, x0=0.5):
    """The effective decay rate over n steps of x *= exp(−k·dt), and the exact k."""
    x = t.r(x0)
    f = decay_factor(t, k, dt)
    for _ in range(n):
        x = t.r(x * f)
    return -math.log(x / x0) / (n * dt) if x > 0 else math.inf


def eff_add(t, x0, a, n=1000):
    """The effective per-step increment over n steps of x += a."""
    x = t.r(x0)
    for _ in range(n):
        x = t.r(x + t.r(a))
    return (x - t.r(x0)) / n


def sci(v):
    return f"{v:.3g}"


def main():
    out = ["## P6: binary32 stall thresholds and rate errors (both tiers)", ""]
    out += ["### Stall thresholds", "",
            "One update leaves the state unchanged below these values (state near 0.75 for decays, at the value "
            "shown for additions).", "",
            "| Update | Parameter | dt | f32 tier | f64 tier |", "|---|---|---|---|---|"]
    for label, dt in DTS:
        k32, k64 = stall_k(T32, dt), stall_k(T64, dt)
        out.append(f"| any `x *= exp(−k·dt)` decay | rate k | {label} | k ≤ {sci(k32)} | k ≤ {sci(k64)} |")
    for label, dt in DTS:
        k32, k64 = stall_k(T32, dt), stall_k(T64, dt)
        c32 = math.ceil((0.01 / k32 - 1) / 0.2)
        c64 = math.ceil((0.01 / k64 - 1) / 0.2)
        out.append(f"| memory `forget`: k = 0.01/(1 + 0.2·count) | reinforcement count | {label} | ≥ {c32:,} | "
                   f"≥ {c64:,} |")
    for label, dt in DTS:
        k32, k64 = stall_k(T32, dt), stall_k(T64, dt)
        out.append(f"| stress `recover`, chronic: k = 0.005·safety·resilience | safety·resilience | {label} | "
                   f"≤ {sci(k32 / 0.005)} | ≤ {sci(k64 / 0.005)} |")
    for label, dt in DTS:
        a32, a64 = stall_add(T32, 0.75), stall_add(T64, 0.75)
        out.append(f"| stress `recover`, resilience += 0.01·dt·safety·(1 − acute), at 0.75 | safety·(1 − acute) | "
                   f"{label} | ≤ {sci(a32 / (0.01 * dt))} | ≤ {sci(a64 / (0.01 * dt))} |")
    for x0 in (0.1, 0.5, 0.75):
        a32, a64 = stall_add(T32, x0), stall_add(T64, x0)
        out.append(f"| `DriveLevel` ± a, `TerritoryMark::decay(a)`, at {x0} | amount a per call | any | ≤ {sci(a32)} | "
                   f"≤ {sci(a64)} |")
    a32, a64 = stall_add(T32, 0.5), stall_add(T64, 0.5)
    out.append(f"| stress `apply_stressor`: chronic += 0.05·i·(2 − resilience), at 0.5, resilience 1 | intensity i | — | "
               f"≤ {sci(a32 / 0.05)} | ≤ {sci(a64 / 0.05)} |")
    for s0 in (1.0, 10.0, 100.0):
        a32, a64 = stall_add(T32, s0), stall_add(T64, s0)
        out.append(f"| habituation `expose`: sensitization += 0.3·i, at {s0:g} (no ceiling) | intensity i | — | "
                   f"≤ {sci(a32 / 0.3)} | ≤ {sci(a64 / 0.3)} |")
    e32 = max(r for r in (2.0 ** -k for k in range(20, 30)) if M.f32(1.0 - M.f32(r)) == 1.0)
    out.append(f"| pheromone `evaporate(r)`: x *= 1 − r | rate r | any | ≤ {sci(e32)} (1 − r rounds to 1) | "
               f"≤ {sci(2.0 ** -54)} |")
    out += ["", "### Rate errors over 1,000 steps (effective rate against exact)", "",
            "| Update | Point | dt | f32 tier | f64 tier |", "|---|---|---|---|---|"]
    for count in (1_000, 10_000, 100_000):
        k = 0.01 / (1 + 0.2 * count)
        for label, dt in DTS[:1] + DTS[2:3]:
            r32, r64 = eff_decay_rate(T32, k, dt), eff_decay_rate(T64, k, dt)
            out.append(f"| memory `forget` | count {count:,} (k = {sci(k)}) | {label} | {100 * (r32 / k - 1):+.1f}% | "
                       f"{100 * (r64 / k - 1):+.1g}% |")
    for safety in (0.01, 0.001, 0.0002):
        for label, dt in DTS[:1] + DTS[2:3]:
            a = 0.01 * dt * safety
            e32, e64 = eff_add(T32, 0.75, a), eff_add(T64, 0.75, a)
            out.append(f"| stress resilience gain | safety {safety:g}, acute 0 | {label} | "
                       f"{100 * (e32 / a - 1):+.1f}% | {100 * (e64 / a - 1):+.1g}% |")
    for k, what in ((0.003, "habituation decay (default 0.003)"), (0.05, "sensitization decay (default 0.05)"),
                    (0.1, "acute stress, safety 1"), (0.005 * 0.1 * 0.5, "chronic stress, safety 0.1, resilience 0.5")):
        for label, dt in DTS[:1]:
            r32, r64 = eff_decay_rate(T32, k, dt), eff_decay_rate(T64, k, dt)
            out.append(f"| {what} | k = {sci(k)} | {label} | {100 * (r32 / k - 1):+.2f}% | {100 * (r64 / k - 1):+.1g}% |")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())

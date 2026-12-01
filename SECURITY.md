# Security Policy

## Supported Versions

| Version | Supported          |
|---------|--------------------|
| 1.2.x   | Yes                |
| < 1.2   | No                 |

## Reporting a Vulnerability

If you discover a security vulnerability in Jantu, please report it responsibly:

1. **Do not** open a public issue
2. Use [GitHub Security Advisories](https://github.com/MacCracken/jantu/security/advisories) to report privately
3. Include steps to reproduce if possible

### Response SLA

| Severity | Acknowledgement | Fix Target  |
|----------|----------------|-------------|
| Critical | 48 hours       | 14 days     |
| High     | 48 hours       | 30 days     |
| Moderate | 5 days         | Next release |
| Low      | 5 days         | Next release |

We follow coordinated disclosure. Reporters are credited unless they prefer anonymity.

## Scope

This policy covers the `jantu` crate and its published API. Optional features (`logging`, `soorat-compat`) extend the scope to their respective integration points.

## Security Practices

- **Zero `unsafe` code** — no unsafe blocks anywhere in the crate
- **Zero `unwrap`/`panic`** — all errors return `Result`, all inputs clamped to valid ranges, allocations bounded
- **`cargo audit`** run as part of the standard check suite
- **`cargo deny`** enforces license and source restrictions (crates.io only)
- **`no_std` by default** — minimal attack surface; no I/O, no networking, no filesystem. Verified on a bare-metal target (`thumbv7em-none-eabihf`) in CI
- **Minimal dependencies** — 3 required crates (serde, thiserror, libm), none of which pull in `std` by default

## Per-Module Risk Assessment

| Module | Risk | Mitigation |
|--------|------|------------|
| All math functions | f32 precision limits | All outputs clamped to documented ranges; `no_std` builds use `libm` (no hidden `std` dependency) |
| `instinct` / `social` | Clamped newtypes (`DriveLevel`, `HierarchyPosition`) fed NaN or out-of-range values, including via deserialization of untrusted input | Constructors, mutators and `Deserialize` all clamp to [0.0, 1.0]; NaN maps to 0.0 |
| `instinct` | Priority overflow from extreme multipliers | `priority` clamped to [0.0, 1.0] |
| `survival` / `contagion` | `partial_cmp` returning `None` for NaN | Fallback to `Ordering::Equal` |
| `integration::soorat` | Grid allocation sized by caller-supplied floats (`SwarmField::from_agents`) | Non-finite/inverted bounds rejected; overflow-checked cell count capped at `SwarmField::MAX_CELLS` (2048²) |
| `integration::soorat` | Out-of-grid or NaN agent positions | Rejected before the float→int cast (no saturation into cell 0) |
| `pack` | `food_share` cost proportional to pack size | Closed-form O(1) computation |
| `lifecycle` / `migration` | Zero/negative/NaN mass | Early return with 0.0 |
| `circadian` | Zero/non-finite period; un-normalized phases | Early return; full modular phase wrap |
| `coevolution` | Negative handling time pole in Type II response | Handling time floored at 0 |
| `genetics` | Mutation accumulation drift | All trait values clamped to [0.0, 1.0] |
| `stress` | Resilience depletion spiral | Resilience clamped to [0.0, 1.0], recovery possible |
| `logging` | Double initialization when the host already installed a subscriber | `init()` never panics; `try_init()` reports it |

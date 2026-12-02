//! Soorat integration — visualization data structures for creature behavior.
//!
//! Provides structured types that soorat can render: agent positions,
//! territory boundaries, migration paths, social graphs, and swarm fields.

use alloc::string::String;
use alloc::vec::Vec;
use serde::{Deserialize, Serialize};

// ── Agent positions ────────────────────────────────────────────────────────

/// Creature agent data for instanced particle/sprite rendering.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AgentField {
    /// Agent states.
    pub agents: Vec<AgentViz>,
}

/// A single creature agent for rendering.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AgentViz {
    /// World-space position `[x, y, z]`.
    pub position: [f32; 3],
    /// Heading direction `[dx, dy, dz]` (unit vector).
    pub heading: [f32; 3],
    /// Current behavioral state name (e.g. "Foraging", "Fleeing", "Resting").
    pub state: String,
    /// Speed (m/s).
    pub speed: f32,
    /// Alertness level (0.0–1.0) for visual indicator.
    pub alertness: f32,
}

// ── Territory boundaries ───────────────────────────────────────────────────

/// Territory region data for colored overlay rendering.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TerritoryMap {
    /// Territory regions.
    pub territories: Vec<TerritoryRegion>,
}

/// A single territory region.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TerritoryRegion {
    /// Center position `[x, z]` in world space.
    pub center: [f32; 2],
    /// Approximate radius (m).
    pub radius: f32,
    /// Owner agent index.
    pub owner_id: u32,
    /// Territory strength (0.0–1.0) for opacity.
    pub strength: f32,
}

// ── Migration paths ────────────────────────────────────────────────────────

/// Migration waypoint sequence for animated line rendering.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MigrationPath {
    /// Waypoints `[x, y, z]` along the migration route.
    pub waypoints: Vec<[f32; 3]>,
    /// Timestamp (normalized 0.0–1.0 through the year) at each waypoint.
    pub timestamps: Vec<f32>,
    /// Species or group label.
    pub label: String,
}

// ── Social graph ───────────────────────────────────────────────────────────

/// Social relationship graph for node-link visualization.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SocialGraph {
    /// Agents as nodes.
    pub nodes: Vec<SocialNode>,
    /// Relationships as edges.
    pub edges: Vec<SocialEdge>,
}

/// A node in the social graph.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SocialNode {
    /// Agent index.
    pub id: u32,
    /// Position `[x, z]` for layout.
    pub position: [f32; 2],
    /// Social rank (0.0 = lowest, 1.0 = alpha).
    pub rank: f32,
    /// Role label (e.g. "Alpha", "Subordinate", "Sentinel").
    pub role: String,
}

/// An edge in the social graph.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SocialEdge {
    /// Source agent index.
    pub from: u32,
    /// Target agent index.
    pub to: u32,
    /// Relationship type (e.g. "Dominance", "Affiliation", "Kin").
    pub relation: String,
    /// Strength (0.0–1.0) for edge width.
    pub strength: f32,
}

// ── Swarm density field ────────────────────────────────────────────────────

/// Swarm density/velocity field for heatmap/flow rendering.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SwarmField {
    /// Density at each grid point (agents per cell).
    /// Flattened row-major: `density[z * nx + x]`.
    pub density: Vec<f32>,
    /// Average velocity at each grid point `[vx, vz]`.
    pub velocity: Vec<[f32; 2]>,
    /// Grid dimensions (nx, nz).
    pub dimensions: [usize; 2],
    /// Cell size in metres.
    pub cell_size: f32,
    /// Maximum density for normalization.
    pub max_density: f32,
}

impl SwarmField {
    /// Maximum number of grid cells [`from_agents`](Self::from_agents) will
    /// allocate (2048 × 2048). Larger requested grids produce an empty field
    /// rather than an unbounded allocation sized by caller-supplied floats.
    pub const MAX_CELLS: usize = 2048 * 2048;

    /// Create from a list of agent positions and velocities on a grid.
    ///
    /// The grid covers `[grid_min, grid_max)` in square cells of `cell_size`.
    /// Positions and velocities are paired by index (extra entries in the longer
    /// slice are ignored). Agents outside the grid or with non-finite positions
    /// are skipped. Each cell's velocity is the mean of the agents in it.
    ///
    /// Returns an empty field (no cells, `dimensions == [0, 0]`) when
    /// `cell_size` is not a positive finite number, the bounds are non-finite or
    /// inverted, or the grid would exceed [`MAX_CELLS`](Self::MAX_CELLS).
    ///
    /// ```
    /// use jantu::integration::soorat::SwarmField;
    ///
    /// let positions = [[1.0, 1.0], [1.5, 0.5], [3.0, 3.0]];
    /// let velocities = [[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0]];
    /// let field = SwarmField::from_agents(&positions, &velocities, [0.0, 0.0], [4.0, 4.0], 2.0);
    /// assert_eq!(field.dimensions, [2, 2]);
    /// assert_eq!(field.density[0], 2.0); // two agents share cell (0, 0)
    /// assert_eq!(field.velocity[0], [0.5, 0.5]);
    /// assert_eq!(field.max_density, 2.0);
    /// ```
    #[must_use]
    pub fn from_agents(
        positions: &[[f32; 2]],
        velocities: &[[f32; 2]],
        grid_min: [f32; 2],
        grid_max: [f32; 2],
        cell_size: f32,
    ) -> Self {
        let empty = || Self {
            density: Vec::new(),
            velocity: Vec::new(),
            dimensions: [0, 0],
            cell_size,
            max_density: 0.0,
        };
        if !(cell_size.is_finite() && cell_size > 0.0) {
            return empty();
        }
        let (Some(nx), Some(nz)) = (
            axis_cells(grid_min[0], grid_max[0], cell_size),
            axis_cells(grid_min[1], grid_max[1], cell_size),
        ) else {
            return empty();
        };
        let Some(count) = nx.checked_mul(nz).filter(|&c| c <= Self::MAX_CELLS) else {
            return empty();
        };

        let mut density = alloc::vec![0.0_f32; count];
        let mut vel_sum = alloc::vec![[0.0_f32; 2]; count];

        for (p, v) in positions.iter().zip(velocities) {
            let fx = (p[0] - grid_min[0]) / cell_size;
            let fz = (p[1] - grid_min[1]) / cell_size;
            // Reject negatives and NaN *before* the float→int cast, which would
            // otherwise saturate them to cell 0. +inf saturates to usize::MAX and
            // fails the bounds check below.
            if fx >= 0.0 && fz >= 0.0 {
                let (ix, iz) = (fx as usize, fz as usize);
                if ix < nx && iz < nz {
                    let idx = iz * nx + ix;
                    density[idx] += 1.0;
                    vel_sum[idx][0] += v[0];
                    vel_sum[idx][1] += v[1];
                }
            }
        }

        let max_density = density.iter().copied().fold(0.0_f32, f32::max);
        let velocity: Vec<[f32; 2]> = density
            .iter()
            .zip(&vel_sum)
            .map(|(&d, vs)| {
                if d > 0.0 {
                    [vs[0] / d, vs[1] / d]
                } else {
                    [0.0, 0.0]
                }
            })
            .collect();

        Self {
            density,
            velocity,
            dimensions: [nx, nz],
            cell_size,
            max_density,
        }
    }
}

/// Number of cells along one axis, or `None` for non-finite/inverted bounds or
/// an axis longer than [`SwarmField::MAX_CELLS`]. A zero-extent axis gets one cell.
fn axis_cells(min: f32, max: f32, cell_size: f32) -> Option<usize> {
    let extent = max - min;
    if !extent.is_finite() || extent < 0.0 {
        return None;
    }
    let cells = crate::math::ceil(extent / cell_size);
    if cells > SwarmField::MAX_CELLS as f32 {
        return None;
    }
    Some((cells as usize).max(1))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn agent_field_manual() {
        let field = AgentField {
            agents: vec![AgentViz {
                position: [1.0, 0.0, 2.0],
                heading: [1.0, 0.0, 0.0],
                state: String::from("Foraging"),
                speed: 1.5,
                alertness: 0.3,
            }],
        };
        assert_eq!(field.agents.len(), 1);
    }

    #[test]
    fn territory_map_manual() {
        let map = TerritoryMap {
            territories: vec![TerritoryRegion {
                center: [50.0, 50.0],
                radius: 20.0,
                owner_id: 0,
                strength: 0.8,
            }],
        };
        assert_eq!(map.territories.len(), 1);
    }

    #[test]
    fn migration_path_manual() {
        let path = MigrationPath {
            waypoints: vec![[0.0, 0.0, 0.0], [100.0, 0.0, 50.0]],
            timestamps: vec![0.0, 0.5],
            label: String::from("caribou"),
        };
        assert_eq!(path.waypoints.len(), 2);
    }

    #[test]
    fn social_graph_manual() {
        let graph = SocialGraph {
            nodes: vec![
                SocialNode {
                    id: 0,
                    position: [0.0, 0.0],
                    rank: 1.0,
                    role: String::from("Alpha"),
                },
                SocialNode {
                    id: 1,
                    position: [1.0, 0.0],
                    rank: 0.5,
                    role: String::from("Beta"),
                },
            ],
            edges: vec![SocialEdge {
                from: 0,
                to: 1,
                relation: String::from("Dominance"),
                strength: 0.9,
            }],
        };
        assert_eq!(graph.nodes.len(), 2);
        assert_eq!(graph.edges.len(), 1);
    }

    #[test]
    fn swarm_field_from_agents() {
        let positions = [[1.0, 1.0], [1.5, 1.5], [5.0, 5.0]];
        let velocities = [[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0]];
        let field = SwarmField::from_agents(&positions, &velocities, [0.0, 0.0], [10.0, 10.0], 2.0);
        assert_eq!(field.dimensions, [5, 5]);
        assert!(field.max_density >= 1.0);
    }

    #[test]
    fn swarm_field_empty() {
        let field = SwarmField::from_agents(&[], &[], [0.0, 0.0], [10.0, 10.0], 2.0);
        assert_eq!(field.max_density, 0.0);
    }

    #[test]
    fn swarm_field_zero_cell_size() {
        let field = SwarmField::from_agents(&[], &[], [0.0, 0.0], [10.0, 10.0], 0.0);
        assert!(field.density.is_empty());
    }

    #[test]
    fn agent_field_serializes() {
        let field = AgentField { agents: Vec::new() };
        let json = serde_json::to_string(&field);
        assert!(json.is_ok());
    }

    #[test]
    fn swarm_field_ignores_agents_outside_grid() {
        // Regression: negative offsets used to saturate to cell 0 on the
        // float→usize cast, so out-of-grid agents were counted in row/col 0.
        let positions = [[-5.0, 1.0], [1.0, -0.5], [-100.0, -100.0], [11.0, 1.0]];
        let velocities = [[1.0, 1.0]; 4];
        let field = SwarmField::from_agents(&positions, &velocities, [0.0, 0.0], [10.0, 10.0], 2.0);
        assert_eq!(field.dimensions, [5, 5]);
        assert!(field.density.iter().all(|&d| d == 0.0));
        assert_eq!(field.max_density, 0.0);
    }

    #[test]
    fn swarm_field_ignores_non_finite_positions() {
        let positions = [[f32::NAN, 1.0], [1.0, f32::INFINITY], [1.0, 1.0]];
        let velocities = [[2.0, 0.0]; 3];
        let field = SwarmField::from_agents(&positions, &velocities, [0.0, 0.0], [4.0, 4.0], 2.0);
        assert_eq!(field.density.iter().sum::<f32>(), 1.0);
        assert_eq!(field.density[0], 1.0);
    }

    #[test]
    fn swarm_field_averages_velocity_per_cell() {
        let positions = [[0.5, 0.5], [1.5, 1.5], [3.0, 3.0]];
        let velocities = [[2.0, 0.0], [0.0, 4.0], [-1.0, -1.0]];
        let field = SwarmField::from_agents(&positions, &velocities, [0.0, 0.0], [4.0, 4.0], 2.0);
        assert_eq!(field.velocity[0], [1.0, 2.0]);
        assert_eq!(field.velocity[3], [-1.0, -1.0]);
        assert_eq!(field.velocity[1], [0.0, 0.0]);
        assert_eq!(field.max_density, 2.0);
    }

    #[test]
    fn swarm_field_rejects_oversized_grid() {
        // Regression: tiny cell sizes used to overflow `nx * nz` (debug panic)
        // or request a multi-gigabyte allocation (abort).
        let field =
            SwarmField::from_agents(&[[1.0, 1.0]], &[[0.0, 0.0]], [0.0, 0.0], [1e6, 1e6], 1e-3);
        assert!(field.density.is_empty());
        assert_eq!(field.dimensions, [0, 0]);
        // Exactly at the cap is allowed.
        let field = SwarmField::from_agents(&[], &[], [0.0, 0.0], [2048.0, 2048.0], 1.0);
        assert_eq!(field.density.len(), SwarmField::MAX_CELLS);
        // One axis past the cap is rejected even if the product would wrap.
        let field = SwarmField::from_agents(&[], &[], [0.0, 0.0], [f32::MAX, 1.0], 1.0);
        assert!(field.density.is_empty());
    }

    #[test]
    fn swarm_field_rejects_bad_bounds_and_cell_size() {
        let bad: [([f32; 2], [f32; 2], f32); 6] = [
            ([0.0, 0.0], [10.0, 10.0], f32::NAN),
            ([0.0, 0.0], [10.0, 10.0], f32::INFINITY),
            ([0.0, 0.0], [10.0, 10.0], -1.0),
            ([10.0, 0.0], [0.0, 10.0], 1.0), // inverted
            ([f32::NAN, 0.0], [10.0, 10.0], 1.0),
            ([f32::NEG_INFINITY, 0.0], [10.0, 10.0], 1.0),
        ];
        for (min, max, cell) in bad {
            let field = SwarmField::from_agents(&[[1.0, 1.0]], &[[0.0, 0.0]], min, max, cell);
            assert!(
                field.density.is_empty(),
                "min={min:?} max={max:?} cell={cell}"
            );
            assert_eq!(field.dimensions, [0, 0]);
        }
    }

    #[test]
    fn swarm_field_dimensions_match_buffer_len() {
        // Zero-extent axis gets one cell so dimensions agree with density.len().
        let field =
            SwarmField::from_agents(&[[0.0, 0.0]], &[[1.0, 0.0]], [0.0, 0.0], [0.0, 4.0], 2.0);
        assert_eq!(field.dimensions, [1, 2]);
        assert_eq!(
            field.density.len(),
            field.dimensions[0] * field.dimensions[1]
        );
        assert_eq!(field.velocity.len(), field.density.len());
        assert_eq!(field.density[0], 1.0);
    }

    #[test]
    fn serde_roundtrip_all_soorat_types() {
        fn rt<T: Serialize + for<'de> Deserialize<'de> + PartialEq + core::fmt::Debug>(v: &T) {
            let json = serde_json::to_string(v).unwrap();
            let back: T = serde_json::from_str(&json).unwrap();
            assert_eq!(*v, back);
        }
        rt(&AgentField {
            agents: vec![AgentViz {
                position: [1.0, 0.0, 2.0],
                heading: [0.0, 0.0, 1.0],
                state: String::from("Fleeing"),
                speed: 3.0,
                alertness: 0.9,
            }],
        });
        rt(&TerritoryMap {
            territories: vec![TerritoryRegion {
                center: [5.0, 5.0],
                radius: 2.0,
                owner_id: 7,
                strength: 0.4,
            }],
        });
        rt(&MigrationPath {
            waypoints: vec![[0.0, 0.0, 0.0], [1.0, 2.0, 3.0]],
            timestamps: vec![0.0, 1.0],
            label: String::from("arctic tern"),
        });
        rt(&SocialGraph {
            nodes: vec![SocialNode {
                id: 1,
                position: [0.0, 1.0],
                rank: 0.8,
                role: String::from("Sentinel"),
            }],
            edges: vec![SocialEdge {
                from: 1,
                to: 2,
                relation: String::from("Affiliation"),
                strength: 0.5,
            }],
        });
        rt(&SwarmField::from_agents(
            &[[1.0, 1.0]],
            &[[0.5, -0.5]],
            [0.0, 0.0],
            [4.0, 4.0],
            2.0,
        ));
    }
}

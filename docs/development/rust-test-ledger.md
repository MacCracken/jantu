# Rust-test ledger

> **Generated** by `python3 -I -B scripts/rust_test_ledger.py .`; `--check` gates it (port plan §6.2). Every
> test of the frozen Rust spec (`rust-old/`, jantu 1.2.0) ports to a Cyrius test whose doc comment names it
> (`# rust <file>: <test>`), at its module's milestone: its unit and integration tests by fn name, its doc tests as
> `doc <item>`. Nothing is deferred: a test not ported yet is one whose milestone hasn't come, or one a later part
> of its milestone ports (listed below). The golden corpus (`tests/golden/`) checks every ported function on its
> grid besides. Each example (`rust-old/examples/`) ports as `docs/examples/<name>.cyr`, its output gated against
> `<name>.expected` by `scripts/examples.sh`.

**363 Rust tests** (258 unit and integration, 105 doc): 363 ported; none left.

| Rust file | Tests | Doc tests | Ported | Due, unported | Later part | Later (milestone) |
|---|---:|---:|---:|---:|---:|---|
| `src/bridge.rs` | 11 | 0 | 11 | 0 | 0 | — |
| `src/circadian.rs` | 15 | 4 | 19 | 0 | 0 | — |
| `src/coevolution.rs` | 13 | 7 | 20 | 0 | 0 | — |
| `src/contagion.rs` | 10 | 5 | 15 | 0 | 0 | — |
| `src/error.rs` | 3 | 1 | 4 | 0 | 0 | — |
| `src/foraging.rs` | 10 | 5 | 15 | 0 | 0 | — |
| `src/gametheory.rs` | 13 | 6 | 19 | 0 | 0 | — |
| `src/genetics.rs` | 11 | 5 | 16 | 0 | 0 | — |
| `src/habituation.rs` | 11 | 4 | 15 | 0 | 0 | — |
| `src/instinct.rs` | 12 | 8 | 20 | 0 | 0 | — |
| `src/integration/soorat.rs` | 15 | 1 | 16 | 0 | 0 | — |
| `src/kin.rs` | 9 | 4 | 13 | 0 | 0 | — |
| `src/landscape.rs` | 9 | 5 | 14 | 0 | 0 | — |
| `src/lifecycle.rs` | 6 | 5 | 11 | 0 | 0 | — |
| `src/logging.rs` | 1 | 1 | 2 | 0 | 0 | — |
| `src/math.rs` | 3 | 0 | 3 | 0 | 0 | — |
| `src/mating.rs` | 12 | 6 | 18 | 0 | 0 | — |
| `src/memory.rs` | 14 | 5 | 19 | 0 | 0 | — |
| `src/migration.rs` | 15 | 6 | 21 | 0 | 0 | — |
| `src/pack.rs` | 8 | 3 | 11 | 0 | 0 | — |
| `src/signals.rs` | 13 | 7 | 20 | 0 | 0 | — |
| `src/social.rs` | 8 | 3 | 11 | 0 | 0 | — |
| `src/stress.rs` | 12 | 4 | 16 | 0 | 0 | — |
| `src/survival.rs` | 6 | 3 | 9 | 0 | 0 | — |
| `src/swarm.rs` | 7 | 5 | 12 | 0 | 0 | — |
| `src/territory.rs` | 5 | 2 | 7 | 0 | 0 | — |
| `tests/integration.rs` | 6 | 0 | 6 | 0 | 0 | — |
| **Total** | **258** | **105** | **363** | **0** | **0** | |

## The examples

| Rust example | Cyrius example | Expected output |
|---|---|---|
| `examples/basic.rs` | `docs/examples/basic.cyr` | `docs/examples/basic.expected` |
| `examples/breeding.rs` | `docs/examples/breeding.cyr` | `docs/examples/breeding.expected` |
| `examples/ecosystem.rs` | `docs/examples/ecosystem.cyr` | `docs/examples/ecosystem.expected` |
| `examples/social_group.rs` | `docs/examples/social_group.cyr` | `docs/examples/social_group.expected` |

## Where each is ported

| Rust test | Cyrius test |
|---|---|
| `src/bridge.rs` `alarm_intensity_scales` | `tests/bridge.tcyr` `alarm_intensity_scales` |
| `src/bridge.rs` `canopy_concealment` | `tests/bridge.tcyr` `canopy_concealment` |
| `src/bridge.rs` `food_foraging_weight` | `tests/bridge.tcyr` `food_foraging_weight` |
| `src/bridge.rs` `footstep_params_basic` | `tests/bridge.tcyr` `footstep_params_basic` |
| `src/bridge.rs` `footstep_params_zero_size` | `tests/bridge.tcyr` `footstep_params_zero_size` |
| `src/bridge.rs` `group_spread_basic` | `tests/bridge.tcyr` `group_spread_basic` |
| `src/bridge.rs` `group_spread_zero` | `tests/bridge.tcyr` `group_spread_zero` |
| `src/bridge.rs` `precipitation_shelter` | `tests/bridge.tcyr` `precipitation_shelter` |
| `src/bridge.rs` `target_direction_basic` | `tests/bridge.tcyr` `target_direction_basic` |
| `src/bridge.rs` `temperature_activity_extreme` | `tests/bridge.tcyr` `temperature_activity_extreme` |
| `src/bridge.rs` `temperature_activity_optimal` | `tests/bridge.tcyr` `temperature_activity_optimal` |
| `src/circadian.rs` `activity_within_bounds` | `tests/circadian.tcyr` `activity_within_bounds` |
| `src/circadian.rs` `cathemeral_always_one` | `tests/circadian.tcyr` `cathemeral_always_one` |
| `src/circadian.rs` `crepuscular_peaks_at_dawn_and_dusk` | `tests/circadian.tcyr` `crepuscular_peaks_at_dawn_and_dusk` |
| `src/circadian.rs` `custom_period` | `tests/circadian.tcyr` `custom_period` |
| `src/circadian.rs` `diurnal_peak_at_noon` | `tests/circadian.tcyr` `diurnal_peak_at_noon` |
| `src/circadian.rs` `doc ActivityPattern` | `tests/circadian.tcyr` `doc_activity_pattern` |
| `src/circadian.rs` `doc CircadianClock` | `tests/circadian.tcyr` `doc_circadian_clock` |
| `src/circadian.rs` `doc CircadianClock::drive_modifier` | `tests/circadian.tcyr` `doc_drive_modifier` |
| `src/circadian.rs` `doc zeitgeber_correction` | `tests/circadian.tcyr` `doc_zeitgeber_correction` |
| `src/circadian.rs` `nocturnal_peak_at_midnight` | `tests/circadian.tcyr` `nocturnal_peak_at_midnight` |
| `src/circadian.rs` `non_finite_period_safe` | `tests/circadian.tcyr` `non_finite_period_safe` |
| `src/circadian.rs` `rest_drive_inverse_of_activity` | `tests/circadian.tcyr` `rest_drive_inverse_of_activity` |
| `src/circadian.rs` `serde_roundtrip_activity_pattern` | `tests/circadian.tcyr` `serde_roundtrip_activity_pattern` |
| `src/circadian.rs` `serde_roundtrip_circadian_clock` | `tests/circadian.tcyr` `serde_roundtrip_circadian_clock` |
| `src/circadian.rs` `zeitgeber_correction_bounded_by_half_period` | `tests/circadian.tcyr` `zeitgeber_correction_bounded_by_half_period` |
| `src/circadian.rs` `zeitgeber_entrains_toward_light` | `tests/circadian.tcyr` `zeitgeber_entrains_toward_light` |
| `src/circadian.rs` `zeitgeber_wraps_around_cycle` | `tests/circadian.tcyr` `zeitgeber_wraps_around_cycle` |
| `src/circadian.rs` `zeitgeber_wraps_unnormalized_phases` | `tests/circadian.tcyr` `zeitgeber_wraps_unnormalized_phases` |
| `src/circadian.rs` `zero_period_safe` | `tests/circadian.tcyr` `zero_period_safe` |
| `src/coevolution.rs` `doc ArmsRaceTrait` | `tests/coevolution.tcyr` `doc_arms_race_trait` |
| `src/coevolution.rs` `doc EcologicalRole` | `tests/coevolution.tcyr` `doc_ecological_role` |
| `src/coevolution.rs` `doc TraitMatchup` | `tests/coevolution.tcyr` `doc_trait_matchup` |
| `src/coevolution.rs` `doc encounter_rate` | `tests/coevolution.tcyr` `doc_encounter_rate` |
| `src/coevolution.rs` `doc functional_response_type2` | `tests/coevolution.tcyr` `doc_functional_response_type2` |
| `src/coevolution.rs` `doc red_queen_balance` | `tests/coevolution.tcyr` `doc_red_queen_balance` |
| `src/coevolution.rs` `doc trait_pressure` | `tests/coevolution.tcyr` `doc_trait_pressure` |
| `src/coevolution.rs` `encounter_rate_proportional` | `tests/coevolution.tcyr` `encounter_rate_proportional` |
| `src/coevolution.rs` `encounter_rate_zero_density` | `tests/coevolution.tcyr` `encounter_rate_zero_density` |
| `src/coevolution.rs` `holling_type2_saturates` | `tests/coevolution.tcyr` `holling_type2_saturates` |
| `src/coevolution.rs` `holling_type2_zero_safe` | `tests/coevolution.tcyr` `holling_type2_zero_safe` |
| `src/coevolution.rs` `no_pressure_when_ahead` | `tests/coevolution.tcyr` `no_pressure_when_ahead` |
| `src/coevolution.rs` `predator_advantage_when_faster` | `tests/coevolution.tcyr` `predator_advantage_when_faster` |
| `src/coevolution.rs` `prey_advantage_when_better_camouflaged` | `tests/coevolution.tcyr` `prey_advantage_when_better_camouflaged` |
| `src/coevolution.rs` `red_queen_predator_gaining` | `tests/coevolution.tcyr` `red_queen_predator_gaining` |
| `src/coevolution.rs` `red_queen_stasis` | `tests/coevolution.tcyr` `red_queen_stasis` |
| `src/coevolution.rs` `serde_roundtrip_arms_race_trait` | `tests/coevolution.tcyr` `serde_roundtrip_arms_race_trait` |
| `src/coevolution.rs` `serde_roundtrip_ecological_role` | `tests/coevolution.tcyr` `serde_roundtrip_ecological_role` |
| `src/coevolution.rs` `serde_roundtrip_trait_matchup` | `tests/coevolution.tcyr` `serde_roundtrip_trait_matchup` |
| `src/coevolution.rs` `trait_pressure_increases_with_deficit` | `tests/coevolution.tcyr` `trait_pressure_increases_with_deficit` |
| `src/contagion.rs` `aggregate_empty_returns_none` | `tests/contagion.tcyr` `aggregate_empty_returns_none` |
| `src/contagion.rs` `aggregate_fear_dominates` | `tests/contagion.tcyr` `aggregate_fear_dominates` |
| `src/contagion.rs` `beyond_range_no_influence` | `tests/contagion.tcyr` `beyond_range_no_influence` |
| `src/contagion.rs` `close_creatures_more_influenced` | `tests/contagion.tcyr` `close_creatures_more_influenced` |
| `src/contagion.rs` `contagion_transfer_amplified_by_match` | `tests/contagion.tcyr` `contagion_transfer_amplified_by_match` |
| `src/contagion.rs` `contagion_transfer_clamped` | `tests/contagion.tcyr` `contagion_transfer_clamped` |
| `src/contagion.rs` `doc EmotionalState` | `tests/contagion.tcyr` `doc_emotional_state` |
| `src/contagion.rs` `doc Susceptibility` | `tests/contagion.tcyr` `doc_susceptibility` |
| `src/contagion.rs` `doc aggregate_pressure` | `tests/contagion.tcyr` `doc_aggregate_pressure` |
| `src/contagion.rs` `doc contagion_transfer` | `tests/contagion.tcyr` `doc_contagion_transfer` |
| `src/contagion.rs` `doc emotional_influence` | `tests/contagion.tcyr` `doc_emotional_influence` |
| `src/contagion.rs` `higher_rank_more_contagious` | `tests/contagion.tcyr` `higher_rank_more_contagious` |
| `src/contagion.rs` `serde_roundtrip_emotional_state` | `tests/contagion.tcyr` `serde_roundtrip_emotional_state` |
| `src/contagion.rs` `serde_roundtrip_susceptibility` | `tests/contagion.tcyr` `serde_roundtrip_susceptibility` |
| `src/contagion.rs` `susceptibility_rank_effect` | `tests/contagion.tcyr` `susceptibility_rank_effect` |
| `src/error.rs` `doc JantuError` | `tests/error.tcyr` `doc_jantu_error` |
| `src/error.rs` `error_display` | `tests/error.tcyr` `error_display` |
| `src/error.rs` `implements_core_error` | `tests/error.tcyr` `implements_core_error` |
| `src/error.rs` `serde_roundtrip_jantu_error` | `tests/error.tcyr` `serde_roundtrip_jantu_error` |
| `src/foraging.rs` `doc PreyItem` | `tests/foraging.tcyr` `doc_prey_item` |
| `src/foraging.rs` `doc giving_up_density` | `tests/foraging.tcyr` `doc_giving_up_density` |
| `src/foraging.rs` `doc should_leave_patch` | `tests/foraging.tcyr` `doc_should_leave_patch` |
| `src/foraging.rs` `doc should_pursue` | `tests/foraging.tcyr` `doc_should_pursue` |
| `src/foraging.rs` `doc vigilance_fraction` | `tests/foraging.tcyr` `doc_vigilance_fraction` |
| `src/foraging.rs` `group_reduces_vigilance` | `tests/foraging.tcyr` `group_reduces_vigilance` |
| `src/foraging.rs` `higher_risk_higher_gud` | `tests/foraging.tcyr` `higher_risk_higher_gud` |
| `src/foraging.rs` `hunger_reduces_vigilance` | `tests/foraging.tcyr` `hunger_reduces_vigilance` |
| `src/foraging.rs` `leave_depleted_patch` | `tests/foraging.tcyr` `leave_depleted_patch` |
| `src/foraging.rs` `optimal_diet_includes_profitable` | `tests/foraging.tcyr` `optimal_diet_includes_profitable` |
| `src/foraging.rs` `optimal_diet_rejects_poor` | `tests/foraging.tcyr` `optimal_diet_rejects_poor` |
| `src/foraging.rs` `profitability_zero_handling` | `tests/foraging.tcyr` `profitability_zero_handling` |
| `src/foraging.rs` `serde_roundtrip_prey_item` | `tests/foraging.tcyr` `serde_roundtrip_prey_item` |
| `src/foraging.rs` `stay_in_rich_patch` | `tests/foraging.tcyr` `stay_in_rich_patch` |
| `src/foraging.rs` `zero_risk_zero_cost_zero_gud` | `tests/foraging.tcyr` `zero_risk_zero_cost_zero_gud` |
| `src/gametheory.rs` `bourgeois_intruder_retreats` | `tests/gametheory.tcyr` `bourgeois_intruder_retreats` |
| `src/gametheory.rs` `bourgeois_owner_wins` | `tests/gametheory.tcyr` `bourgeois_owner_wins` |
| `src/gametheory.rs` `doc ContestStrategy` | `tests/gametheory.tcyr` `doc_contest_strategy` |
| `src/gametheory.rs` `doc bourgeois_payoff` | `tests/gametheory.tcyr` `doc_bourgeois_payoff` |
| `src/gametheory.rs` `doc hawk_dove_ess` | `tests/gametheory.tcyr` `doc_hawk_dove_ess` |
| `src/gametheory.rs` `doc hawk_dove_payoff` | `tests/gametheory.tcyr` `doc_hawk_dove_payoff` |
| `src/gametheory.rs` `doc producer_payoff` | `tests/gametheory.tcyr` `doc_producer_payoff` |
| `src/gametheory.rs` `doc war_of_attrition_duration` | `tests/gametheory.tcyr` `doc_war_of_attrition_duration` |
| `src/gametheory.rs` `dove_v_dove_splits` | `tests/gametheory.tcyr` `dove_v_dove_splits` |
| `src/gametheory.rs` `hawk_dove_ess_cheap_resource` | `tests/gametheory.tcyr` `hawk_dove_ess_cheap_resource` |
| `src/gametheory.rs` `hawk_dove_ess_expensive_resource` | `tests/gametheory.tcyr` `hawk_dove_ess_expensive_resource` |
| `src/gametheory.rs` `hawk_dove_ess_zero_cost` | `tests/gametheory.tcyr` `hawk_dove_ess_zero_cost` |
| `src/gametheory.rs` `hawk_v_dove_wins` | `tests/gametheory.tcyr` `hawk_v_dove_wins` |
| `src/gametheory.rs` `hawk_v_hawk_costly` | `tests/gametheory.tcyr` `hawk_v_hawk_costly` |
| `src/gametheory.rs` `producer_more_scroungers_less_payoff` | `tests/gametheory.tcyr` `producer_more_scroungers_less_payoff` |
| `src/gametheory.rs` `producer_no_scroungers_keeps_all` | `tests/gametheory.tcyr` `producer_no_scroungers_keeps_all` |
| `src/gametheory.rs` `serde_roundtrip_contest_strategy` | `tests/gametheory.tcyr` `serde_roundtrip_contest_strategy` |
| `src/gametheory.rs` `war_even_longer_than_mismatch` | `tests/gametheory.tcyr` `war_even_longer_than_mismatch` |
| `src/gametheory.rs` `war_zero_strength_instant` | `tests/gametheory.tcyr` `war_zero_strength_instant` |
| `src/genetics.rs` `crossover_produces_valid_genome` | `tests/genetics.tcyr` `crossover_produces_valid_genome` |
| `src/genetics.rs` `doc BehavioralGenome` | `tests/genetics.tcyr` `doc_behavioral_genome` |
| `src/genetics.rs` `doc HeritableTrait` | `tests/genetics.tcyr` `doc_heritable_trait` |
| `src/genetics.rs` `doc crossover` | `tests/genetics.tcyr` `doc_crossover` |
| `src/genetics.rs` `doc genome_fitness` | `tests/genetics.tcyr` `doc_genome_fitness` |
| `src/genetics.rs` `doc inherit_trait` | `tests/genetics.tcyr` `doc_inherit_trait` |
| `src/genetics.rs` `fitness_bounded` | `tests/genetics.tcyr` `fitness_bounded` |
| `src/genetics.rs` `fitness_responds_to_environment` | `tests/genetics.tcyr` `fitness_responds_to_environment` |
| `src/genetics.rs` `high_heritability_tracks_genotype` | `tests/genetics.tcyr` `high_heritability_tracks_genotype` |
| `src/genetics.rs` `inheritance_clamps` | `tests/genetics.tcyr` `inheritance_clamps` |
| `src/genetics.rs` `inheritance_midparent` | `tests/genetics.tcyr` `inheritance_midparent` |
| `src/genetics.rs` `inheritance_with_mutation` | `tests/genetics.tcyr` `inheritance_with_mutation` |
| `src/genetics.rs` `phenotype_blends_genetics_and_environment` | `tests/genetics.tcyr` `phenotype_blends_genetics_and_environment` |
| `src/genetics.rs` `serde_roundtrip_behavioral_genome` | `tests/genetics.tcyr` `serde_roundtrip_behavioral_genome` |
| `src/genetics.rs` `serde_roundtrip_heritable_trait` | `tests/genetics.tcyr` `serde_roundtrip_heritable_trait` |
| `src/genetics.rs` `zero_heritability_tracks_environment` | `tests/genetics.tcyr` `zero_heritability_tracks_environment` |
| `src/habituation.rs` `dishabituation_boosts_response` | `tests/habituation.tcyr` `dishabituation_boosts_response` |
| `src/habituation.rs` `doc HabituationParams` | `tests/habituation.tcyr` `doc_habituation_params` |
| `src/habituation.rs` `doc StimulusResponse` | `tests/habituation.tcyr` `doc_stimulus_response` |
| `src/habituation.rs` `doc dishabituation_boost` | `tests/habituation.tcyr` `doc_dishabituation_boost` |
| `src/habituation.rs` `doc generalized_habituation` | `tests/habituation.tcyr` `doc_generalized_habituation` |
| `src/habituation.rs` `exposure_count_tracks` | `tests/habituation.tcyr` `exposure_count_tracks` |
| `src/habituation.rs` `fresh_stimulus_baseline_response` | `tests/habituation.tcyr` `fresh_stimulus_baseline_response` |
| `src/habituation.rs` `generalization_gradient` | `tests/habituation.tcyr` `generalization_gradient` |
| `src/habituation.rs` `habituation_caps_at_max` | `tests/habituation.tcyr` `habituation_caps_at_max` |
| `src/habituation.rs` `high_intensity_sensitizes` | `tests/habituation.tcyr` `high_intensity_sensitizes` |
| `src/habituation.rs` `repeated_low_intensity_habituates` | `tests/habituation.tcyr` `repeated_low_intensity_habituates` |
| `src/habituation.rs` `sensitization_decays_faster_than_habituation` | `tests/habituation.tcyr` `sensitization_decays_faster_than_habituation` |
| `src/habituation.rs` `serde_roundtrip_habituation_params` | `tests/habituation.tcyr` `serde_roundtrip_habituation_params` |
| `src/habituation.rs` `serde_roundtrip_stimulus_response` | `tests/habituation.tcyr` `serde_roundtrip_stimulus_response` |
| `src/habituation.rs` `spontaneous_recovery` | `tests/habituation.tcyr` `spontaneous_recovery` |
| `src/instinct.rs` `doc DriveLevel` | `tests/instinct.tcyr` `doc_drive_level` |
| `src/instinct.rs` `doc DriveLevel::decrease` | `tests/instinct.tcyr` `doc_drive_level_decrease` |
| `src/instinct.rs` `doc DriveLevel::increase` | `tests/instinct.tcyr` `doc_drive_level_increase` |
| `src/instinct.rs` `doc Instinct` | `tests/instinct.tcyr` `doc_instinct` |
| `src/instinct.rs` `doc Instinct::update_priority_with` | `tests/instinct.tcyr` `doc_instinct_update_priority_with` |
| `src/instinct.rs` `doc InstinctType` | `tests/instinct.tcyr` `doc_instinct_type` |
| `src/instinct.rs` `doc PriorityWeights` | `tests/instinct.tcyr` `doc_priority_weights` |
| `src/instinct.rs` `doc dominant_instinct` | `tests/instinct.tcyr` `doc_dominant_instinct` |
| `src/instinct.rs` `dominant_instinct_selection` | `tests/instinct.tcyr` `dominant_instinct_selection` |
| `src/instinct.rs` `drive_critical` | `tests/instinct.tcyr` `drive_critical` |
| `src/instinct.rs` `drive_increase_decrease` | `tests/instinct.tcyr` `drive_increase_decrease` |
| `src/instinct.rs` `drive_level_clamps` | `tests/instinct.tcyr` `drive_level_clamps` |
| `src/instinct.rs` `drive_level_deserialize_clamps_untrusted_input` | `tests/instinct.tcyr` `drive_level_deserialize_clamps_untrusted_input` |
| `src/instinct.rs` `drive_level_nan_becomes_zero` | `tests/instinct.tcyr` `drive_level_nan_becomes_zero` |
| `src/instinct.rs` `drive_sated` | `tests/instinct.tcyr` `drive_sated` |
| `src/instinct.rs` `fear_highest_priority` | `tests/instinct.tcyr` `fear_highest_priority` |
| `src/instinct.rs` `serde_roundtrip_drive_level` | `tests/instinct.tcyr` `serde_roundtrip_drive_level` |
| `src/instinct.rs` `serde_roundtrip_instinct` | `tests/instinct.tcyr` `serde_roundtrip_instinct` |
| `src/instinct.rs` `serde_roundtrip_instinct_type` | `tests/instinct.tcyr` `serde_roundtrip_instinct_type` |
| `src/instinct.rs` `serde_roundtrip_priority_weights` | `tests/instinct.tcyr` `serde_roundtrip_priority_weights` |
| `src/integration/soorat.rs` `agent_field_manual` | `tests/soorat.tcyr` `agent_field_manual` |
| `src/integration/soorat.rs` `agent_field_serializes` | `tests/soorat.tcyr` `agent_field_serializes` |
| `src/integration/soorat.rs` `doc SwarmField::from_agents` | `tests/soorat.tcyr` `doc_from_agents` |
| `src/integration/soorat.rs` `migration_path_manual` | `tests/soorat.tcyr` `migration_path_manual` |
| `src/integration/soorat.rs` `serde_roundtrip_all_soorat_types` | `tests/soorat.tcyr` `serde_roundtrip_all_soorat_types` |
| `src/integration/soorat.rs` `social_graph_manual` | `tests/soorat.tcyr` `social_graph_manual` |
| `src/integration/soorat.rs` `swarm_field_averages_velocity_per_cell` | `tests/soorat.tcyr` `swarm_field_averages_velocity_per_cell` |
| `src/integration/soorat.rs` `swarm_field_dimensions_match_buffer_len` | `tests/soorat.tcyr` `swarm_field_dimensions_match_buffer_len` |
| `src/integration/soorat.rs` `swarm_field_empty` | `tests/soorat.tcyr` `swarm_field_empty` |
| `src/integration/soorat.rs` `swarm_field_from_agents` | `tests/soorat.tcyr` `swarm_field_from_agents` |
| `src/integration/soorat.rs` `swarm_field_ignores_agents_outside_grid` | `tests/soorat.tcyr` `swarm_field_ignores_agents_outside_grid` |
| `src/integration/soorat.rs` `swarm_field_ignores_non_finite_positions` | `tests/soorat.tcyr` `swarm_field_ignores_non_finite_positions` |
| `src/integration/soorat.rs` `swarm_field_rejects_bad_bounds_and_cell_size` | `tests/soorat.tcyr` `swarm_field_rejects_bad_bounds_and_cell_size` |
| `src/integration/soorat.rs` `swarm_field_rejects_oversized_grid` | `tests/soorat.tcyr` `swarm_field_rejects_oversized_grid` |
| `src/integration/soorat.rs` `swarm_field_zero_cell_size` | `tests/soorat.tcyr` `swarm_field_zero_cell_size` |
| `src/integration/soorat.rs` `territory_map_manual` | `tests/soorat.tcyr` `territory_map_manual` |
| `src/kin.rs` `alarm_call_related_group` | `tests/kin.tcyr` `alarm_call_related_group` |
| `src/kin.rs` `alarm_call_unrelated_no` | `tests/kin.tcyr` `alarm_call_unrelated_no` |
| `src/kin.rs` `doc Relatedness` | `tests/kin.tcyr` `doc_relatedness` |
| `src/kin.rs` `doc hamiltons_rule` | `tests/kin.tcyr` `doc_hamiltons_rule` |
| `src/kin.rs` `doc inclusive_fitness` | `tests/kin.tcyr` `doc_inclusive_fitness` |
| `src/kin.rs` `doc should_alarm_call` | `tests/kin.tcyr` `doc_should_alarm_call` |
| `src/kin.rs` `hamiltons_rule_rejects_costly` | `tests/kin.tcyr` `hamiltons_rule_rejects_costly` |
| `src/kin.rs` `hamiltons_rule_sibling_altruism` | `tests/kin.tcyr` `hamiltons_rule_sibling_altruism` |
| `src/kin.rs` `hamiltons_rule_unrelated_never` | `tests/kin.tcyr` `hamiltons_rule_unrelated_never` |
| `src/kin.rs` `haplodiploid_super_sisters` | `tests/kin.tcyr` `haplodiploid_super_sisters` |
| `src/kin.rs` `inclusive_fitness_combines` | `tests/kin.tcyr` `inclusive_fitness_combines` |
| `src/kin.rs` `inclusive_fitness_zero_relatedness` | `tests/kin.tcyr` `inclusive_fitness_zero_relatedness` |
| `src/kin.rs` `serde_roundtrip_relatedness` | `tests/kin.tcyr` `serde_roundtrip_relatedness` |
| `src/landscape.rs` `doc HabitatType` | `tests/landscape.tcyr` `doc_habitat_type` |
| `src/landscape.rs` `doc fear_foraging_efficiency` | `tests/landscape.tcyr` `doc_fear_foraging_efficiency` |
| `src/landscape.rs` `doc group_dilution` | `tests/landscape.tcyr` `doc_group_dilution` |
| `src/landscape.rs` `doc net_habitat_value` | `tests/landscape.tcyr` `doc_net_habitat_value` |
| `src/landscape.rs` `doc perceived_risk` | `tests/landscape.tcyr` `doc_perceived_risk` |
| `src/landscape.rs` `exposed_riskier_than_hidden` | `tests/landscape.tcyr` `exposed_riskier_than_hidden` |
| `src/landscape.rs` `fear_reduces_foraging` | `tests/landscape.tcyr` `fear_reduces_foraging` |
| `src/landscape.rs` `group_dilution_effect` | `tests/landscape.tcyr` `group_dilution_effect` |
| `src/landscape.rs` `group_dilution_no_predators` | `tests/landscape.tcyr` `group_dilution_no_predators` |
| `src/landscape.rs` `hunger_overrides_fear` | `tests/landscape.tcyr` `hunger_overrides_fear` |
| `src/landscape.rs` `net_value_dangerous_low` | `tests/landscape.tcyr` `net_value_dangerous_low` |
| `src/landscape.rs` `net_value_safe_positive` | `tests/landscape.tcyr` `net_value_safe_positive` |
| `src/landscape.rs` `no_predators_low_risk` | `tests/landscape.tcyr` `no_predators_low_risk` |
| `src/landscape.rs` `serde_roundtrip_habitat_type` | `tests/landscape.tcyr` `serde_roundtrip_habitat_type` |
| `src/lifecycle.rs` `doc LifeStage` | `tests/lifecycle.tcyr` `doc_life_stage` |
| `src/lifecycle.rs` `doc allometric_scale` | `tests/lifecycle.tcyr` `doc_allometric_scale` |
| `src/lifecycle.rs` `doc basal_metabolic_rate` | `tests/lifecycle.tcyr` `doc_basal_metabolic_rate` |
| `src/lifecycle.rs` `doc estimated_lifespan_years` | `tests/lifecycle.tcyr` `doc_estimated_lifespan_years` |
| `src/lifecycle.rs` `doc heart_rate_bpm` | `tests/lifecycle.tcyr` `doc_heart_rate_bpm` |
| `src/lifecycle.rs` `kleiber_three_quarter_power` | `tests/lifecycle.tcyr` `kleiber_three_quarter_power` |
| `src/lifecycle.rs` `larger_animal_higher_bmr` | `tests/lifecycle.tcyr` `larger_animal_higher_bmr` |
| `src/lifecycle.rs` `larger_animal_lives_longer` | `tests/lifecycle.tcyr` `larger_animal_lives_longer` |
| `src/lifecycle.rs` `serde_roundtrip_life_stage` | `tests/lifecycle.tcyr` `serde_roundtrip_life_stage` |
| `src/lifecycle.rs` `smaller_animal_faster_heart` | `tests/lifecycle.tcyr` `smaller_animal_faster_heart` |
| `src/lifecycle.rs` `zero_mass_safe` | `tests/lifecycle.tcyr` `zero_mass_safe` |
| `src/logging.rs` `doc try_init` | `tests/logging.tcyr` `doc_try_init` |
| `src/logging.rs` `repeated_init_does_not_panic` | `tests/logging.tcyr` `repeated_init_does_not_panic` |
| `src/math.rs` `clamp01_sanitizes` | `tests/math.tcyr` `clamp01_sanitizes` |
| `src/math.rs` `matches_reference_values` | `tests/math.tcyr` `matches_reference_values` |
| `src/math.rs` `std_and_libm_paths_agree` | `tests/math.tcyr` `std_and_libm_paths_agree` |
| `src/mating.rs` `attractiveness_bounded` | `tests/mating.tcyr` `attractiveness_bounded` |
| `src/mating.rs` `balanced_sex_ratio_low_pressure` | `tests/mating.tcyr` `balanced_sex_ratio_low_pressure` |
| `src/mating.rs` `display_cost_increases_with_intensity` | `tests/mating.tcyr` `display_cost_increases_with_intensity` |
| `src/mating.rs` `doc CourtshipPhase` | `tests/mating.tcyr` `doc_courtship_phase` |
| `src/mating.rs` `doc FitnessTraits` | `tests/mating.tcyr` `doc_fitness_traits` |
| `src/mating.rs` `doc MatingSystem` | `tests/mating.tcyr` `doc_mating_system` |
| `src/mating.rs` `doc display_cost` | `tests/mating.tcyr` `doc_display_cost` |
| `src/mating.rs` `doc mate_acceptance` | `tests/mating.tcyr` `doc_mate_acceptance` |
| `src/mating.rs` `doc selection_pressure` | `tests/mating.tcyr` `doc_selection_pressure` |
| `src/mating.rs` `good_mate_more_attractive` | `tests/mating.tcyr` `good_mate_more_attractive` |
| `src/mating.rs` `high_quality_accepted` | `tests/mating.tcyr` `high_quality_accepted` |
| `src/mating.rs` `low_quality_rejected` | `tests/mating.tcyr` `low_quality_rejected` |
| `src/mating.rs` `more_competition_pickier` | `tests/mating.tcyr` `more_competition_pickier` |
| `src/mating.rs` `poor_condition_costlier_display` | `tests/mating.tcyr` `poor_condition_costlier_display` |
| `src/mating.rs` `serde_roundtrip_courtship_phase` | `tests/mating.tcyr` `serde_roundtrip_courtship_phase` |
| `src/mating.rs` `serde_roundtrip_fitness_traits` | `tests/mating.tcyr` `serde_roundtrip_fitness_traits` |
| `src/mating.rs` `serde_roundtrip_mating_system` | `tests/mating.tcyr` `serde_roundtrip_mating_system` |
| `src/mating.rs` `zero_ratio_baseline` | `tests/mating.tcyr` `zero_ratio_baseline` |
| `src/memory.rs` `doc MemoryTrace` | `tests/memory.tcyr` `doc_memory_trace` |
| `src/memory.rs` `doc MemoryType` | `tests/memory.tcyr` `doc_memory_type` |
| `src/memory.rs` `doc neophobia_modifier` | `tests/memory.tcyr` `doc_neophobia_modifier` |
| `src/memory.rs` `doc social_recognition` | `tests/memory.tcyr` `doc_social_recognition` |
| `src/memory.rs` `doc spatial_reliability` | `tests/memory.tcyr` `doc_spatial_reliability` |
| `src/memory.rs` `forgetting_reduces_strength` | `tests/memory.tcyr` `forgetting_reduces_strength` |
| `src/memory.rs` `inaccessible_when_forgotten` | `tests/memory.tcyr` `inaccessible_when_forgotten` |
| `src/memory.rs` `neophobia_decreases_with_familiarity` | `tests/memory.tcyr` `neophobia_decreases_with_familiarity` |
| `src/memory.rs` `new_memory_has_strength` | `tests/memory.tcyr` `new_memory_has_strength` |
| `src/memory.rs` `reinforced_memories_decay_slower` | `tests/memory.tcyr` `reinforced_memories_decay_slower` |
| `src/memory.rs` `reinforcement_diminishing_returns` | `tests/memory.tcyr` `reinforcement_diminishing_returns` |
| `src/memory.rs` `reinforcement_increases_strength` | `tests/memory.tcyr` `reinforcement_increases_strength` |
| `src/memory.rs` `serde_roundtrip_memory_trace` | `tests/memory.tcyr` `serde_roundtrip_memory_trace` |
| `src/memory.rs` `serde_roundtrip_memory_type` | `tests/memory.tcyr` `serde_roundtrip_memory_type` |
| `src/memory.rs` `social_recognition_builds_with_encounters` | `tests/memory.tcyr` `social_recognition_builds_with_encounters` |
| `src/memory.rs` `social_recognition_decays_with_time` | `tests/memory.tcyr` `social_recognition_decays_with_time` |
| `src/memory.rs` `social_recognition_zero_encounters` | `tests/memory.tcyr` `social_recognition_zero_encounters` |
| `src/memory.rs` `spatial_reliability_depends_on_stability` | `tests/memory.tcyr` `spatial_reliability_depends_on_stability` |
| `src/memory.rs` `valence_classification` | `tests/memory.tcyr` `valence_classification` |
| `src/migration.rs` `doc MigrationPhase` | `tests/migration.tcyr` `doc_migration_phase` |
| `src/migration.rs` `doc NavigationMethod` | `tests/migration.tcyr` `doc_navigation_method` |
| `src/migration.rs` `doc Season` | `tests/migration.tcyr` `doc_season` |
| `src/migration.rs` `doc migration_energy_cost` | `tests/migration.tcyr` `doc_migration_energy_cost` |
| `src/migration.rs` `doc migratory_urge` | `tests/migration.tcyr` `doc_migratory_urge` |
| `src/migration.rs` `doc season_from_day` | `tests/migration.tcyr` `doc_season_from_day` |
| `src/migration.rs` `energy_cost_rejects_nan_mass` | `tests/migration.tcyr` `energy_cost_rejects_nan_mass` |
| `src/migration.rs` `facultative_responds_to_conditions` | `tests/migration.tcyr` `facultative_responds_to_conditions` |
| `src/migration.rs` `flight_cheaper_than_walking` | `tests/migration.tcyr` `flight_cheaper_than_walking` |
| `src/migration.rs` `headwind_increases_cost` | `tests/migration.tcyr` `headwind_increases_cost` |
| `src/migration.rs` `nomadic_follows_food` | `tests/migration.tcyr` `nomadic_follows_food` |
| `src/migration.rs` `obligate_always_has_urge` | `tests/migration.tcyr` `obligate_always_has_urge` |
| `src/migration.rs` `obligate_peaks_at_equinox_passages_not_solstices` | `tests/migration.tcyr` `obligate_peaks_at_equinox_passages_not_solstices` |
| `src/migration.rs` `partial_seasonal_component_peaks_at_passages` | `tests/migration.tcyr` `partial_seasonal_component_peaks_at_passages` |
| `src/migration.rs` `season_mapping` | `tests/migration.tcyr` `season_mapping` |
| `src/migration.rs` `sedentary_never_migrates` | `tests/migration.tcyr` `sedentary_never_migrates` |
| `src/migration.rs` `serde_roundtrip_migration_phase` | `tests/migration.tcyr` `serde_roundtrip_migration_phase` |
| `src/migration.rs` `serde_roundtrip_migration_strategy` | `tests/migration.tcyr` `serde_roundtrip_migration_strategy` |
| `src/migration.rs` `serde_roundtrip_navigation_method` | `tests/migration.tcyr` `serde_roundtrip_navigation_method` |
| `src/migration.rs` `serde_roundtrip_season` | `tests/migration.tcyr` `serde_roundtrip_season` |
| `src/migration.rs` `zero_mass_safe` | `tests/migration.tcyr` `zero_mass_safe` |
| `src/pack.rs` `alpha_gets_more_food` | `tests/pack.tcyr` `alpha_gets_more_food` |
| `src/pack.rs` `doc HuntPhase` | `tests/pack.tcyr` `doc_hunt_phase` |
| `src/pack.rs` `doc food_share` | `tests/pack.tcyr` `doc_food_share` |
| `src/pack.rs` `doc hunt_success_probability` | `tests/pack.tcyr` `doc_hunt_success_probability` |
| `src/pack.rs` `food_share_closed_form_matches_series` | `tests/pack.tcyr` `food_share_closed_form_matches_series` |
| `src/pack.rs` `food_share_huge_pack_is_constant_time_and_finite` | `tests/pack.tcyr` `food_share_huge_pack_is_constant_time_and_finite` |
| `src/pack.rs` `harder_prey_lower_success` | `tests/pack.tcyr` `harder_prey_lower_success` |
| `src/pack.rs` `larger_pack_better_success` | `tests/pack.tcyr` `larger_pack_better_success` |
| `src/pack.rs` `negative_difficulty_does_not_blow_up` | `tests/pack.tcyr` `negative_difficulty_does_not_blow_up` |
| `src/pack.rs` `serde_roundtrip_hunt_phase` | `tests/pack.tcyr` `serde_roundtrip_hunt_phase` |
| `src/pack.rs` `success_capped_at_95` | `tests/pack.tcyr` `success_capped_at_95` |
| `src/signals.rs` `acoustic_travels_farthest` | `tests/signals.tcyr` `acoustic_travels_farthest` |
| `src/signals.rs` `detection_decreases_with_distance` | `tests/signals.tcyr` `detection_decreases_with_distance` |
| `src/signals.rs` `dishonest_stranger_weak_response` | `tests/signals.tcyr` `dishonest_stranger_weak_response` |
| `src/signals.rs` `doc Signal` | `tests/signals.tcyr` `doc_signal` |
| `src/signals.rs` `doc SignalFunction` | `tests/signals.tcyr` `doc_signal_function` |
| `src/signals.rs` `doc SignalModality` | `tests/signals.tcyr` `doc_signal_modality` |
| `src/signals.rs` `doc detection_probability` | `tests/signals.tcyr` `doc_detection_probability` |
| `src/signals.rs` `doc receiver_response` | `tests/signals.tcyr` `doc_receiver_response` |
| `src/signals.rs` `doc signal_cost` | `tests/signals.tcyr` `doc_signal_cost` |
| `src/signals.rs` `doc signal_range` | `tests/signals.tcyr` `doc_signal_range` |
| `src/signals.rs` `familiar_honest_signal_strong_response` | `tests/signals.tcyr` `familiar_honest_signal_strong_response` |
| `src/signals.rs` `honest_signals_cost_more` | `tests/signals.tcyr` `honest_signals_cost_more` |
| `src/signals.rs` `intense_signals_cost_more` | `tests/signals.tcyr` `intense_signals_cost_more` |
| `src/signals.rs` `irrelevant_signal_low_response` | `tests/signals.tcyr` `irrelevant_signal_low_response` |
| `src/signals.rs` `louder_signal_farther_range` | `tests/signals.tcyr` `louder_signal_farther_range` |
| `src/signals.rs` `noise_reduces_detection` | `tests/signals.tcyr` `noise_reduces_detection` |
| `src/signals.rs` `out_of_range_no_detection` | `tests/signals.tcyr` `out_of_range_no_detection` |
| `src/signals.rs` `serde_roundtrip_signal` | `tests/signals.tcyr` `serde_roundtrip_signal` |
| `src/signals.rs` `serde_roundtrip_signal_function` | `tests/signals.tcyr` `serde_roundtrip_signal_function` |
| `src/signals.rs` `serde_roundtrip_signal_modality` | `tests/signals.tcyr` `serde_roundtrip_signal_modality` |
| `src/social.rs` `aggression_can_overcome_rank` | `tests/social.tcyr` `aggression_can_overcome_rank` |
| `src/social.rs` `alpha_is_dominant` | `tests/social.tcyr` `alpha_is_dominant` |
| `src/social.rs` `contest_higher_wins` | `tests/social.tcyr` `contest_higher_wins` |
| `src/social.rs` `doc HierarchyPosition` | `tests/social.tcyr` `doc_hierarchy_position` |
| `src/social.rs` `doc SocialRole` | `tests/social.tcyr` `doc_social_role` |
| `src/social.rs` `doc group_cohesion` | `tests/social.tcyr` `doc_group_cohesion` |
| `src/social.rs` `hierarchy_position_sanitizes_nan_and_untrusted_input` | `tests/social.tcyr` `hierarchy_position_sanitizes_nan_and_untrusted_input` |
| `src/social.rs` `scattered_group_low_cohesion` | `tests/social.tcyr` `scattered_group_low_cohesion` |
| `src/social.rs` `serde_roundtrip_hierarchy_position` | `tests/social.tcyr` `serde_roundtrip_hierarchy_position` |
| `src/social.rs` `serde_roundtrip_social_role` | `tests/social.tcyr` `serde_roundtrip_social_role` |
| `src/social.rs` `tight_group_high_cohesion` | `tests/social.tcyr` `tight_group_high_cohesion` |
| `src/stress.rs` `behavioral_impact_bounded` | `tests/stress.tcyr` `behavioral_impact_bounded` |
| `src/stress.rs` `chronic_stress_amplifies_anxiety_drives` | `tests/stress.tcyr` `chronic_stress_amplifies_anxiety_drives` |
| `src/stress.rs` `chronic_stress_suppresses_immunity` | `tests/stress.tcyr` `chronic_stress_suppresses_immunity` |
| `src/stress.rs` `doc StressState` | `tests/stress.tcyr` `doc_stress_state` |
| `src/stress.rs` `doc StressorType` | `tests/stress.tcyr` `doc_stressor_type` |
| `src/stress.rs` `doc immune_function` | `tests/stress.tcyr` `doc_immune_function` |
| `src/stress.rs` `doc stress_drive_modifier` | `tests/stress.tcyr` `doc_stress_drive_modifier` |
| `src/stress.rs` `fresh_state_no_stress` | `tests/stress.tcyr` `fresh_state_no_stress` |
| `src/stress.rs` `no_stress_no_modifier` | `tests/stress.tcyr` `no_stress_no_modifier` |
| `src/stress.rs` `recovery_reduces_acute` | `tests/stress.tcyr` `recovery_reduces_acute` |
| `src/stress.rs` `repeated_stress_builds_chronic` | `tests/stress.tcyr` `repeated_stress_builds_chronic` |
| `src/stress.rs` `resilience_erodes` | `tests/stress.tcyr` `resilience_erodes` |
| `src/stress.rs` `safe_environment_aids_recovery` | `tests/stress.tcyr` `safe_environment_aids_recovery` |
| `src/stress.rs` `serde_roundtrip_stress_state` | `tests/stress.tcyr` `serde_roundtrip_stress_state` |
| `src/stress.rs` `serde_roundtrip_stressor_type` | `tests/stress.tcyr` `serde_roundtrip_stressor_type` |
| `src/stress.rs` `stressor_raises_acute` | `tests/stress.tcyr` `stressor_raises_acute` |
| `src/survival.rs` `aggressive_large_creature_fights` | `tests/survival.tcyr` `aggressive_large_creature_fights` |
| `src/survival.rs` `doc SurvivalState` | `tests/survival.tcyr` `doc_survival_state` |
| `src/survival.rs` `doc ThreatResponse` | `tests/survival.tcyr` `doc_threat_response` |
| `src/survival.rs` `doc select_threat_response` | `tests/survival.tcyr` `doc_select_threat_response` |
| `src/survival.rs` `fast_timid_creature_flees` | `tests/survival.tcyr` `fast_timid_creature_flees` |
| `src/survival.rs` `serde_roundtrip_survival_state` | `tests/survival.tcyr` `serde_roundtrip_survival_state` |
| `src/survival.rs` `serde_roundtrip_threat_response` | `tests/survival.tcyr` `serde_roundtrip_threat_response` |
| `src/survival.rs` `slow_small_freezes` | `tests/survival.tcyr` `slow_small_freezes` |
| `src/survival.rs` `submissive_low_rank_fawns` | `tests/survival.tcyr` `submissive_low_rank_fawns` |
| `src/swarm.rs` `doc Pheromone` | `tests/swarm.tcyr` `doc_pheromone` |
| `src/swarm.rs` `doc PheromoneType` | `tests/swarm.tcyr` `doc_pheromone_type` |
| `src/swarm.rs` `doc SwarmBehavior` | `tests/swarm.tcyr` `doc_swarm_behavior` |
| `src/swarm.rs` `doc path_selection_probability` | `tests/swarm.tcyr` `doc_path_selection_probability` |
| `src/swarm.rs` `doc quorum_reached` | `tests/swarm.tcyr` `doc_quorum_reached` |
| `src/swarm.rs` `path_selection_proportional` | `tests/swarm.tcyr` `path_selection_proportional` |
| `src/swarm.rs` `pheromone_evaporates` | `tests/swarm.tcyr` `pheromone_evaporates` |
| `src/swarm.rs` `quorum_empty_group` | `tests/swarm.tcyr` `quorum_empty_group` |
| `src/swarm.rs` `quorum_reached_majority` | `tests/swarm.tcyr` `quorum_reached_majority` |
| `src/swarm.rs` `serde_roundtrip_pheromone` | `tests/swarm.tcyr` `serde_roundtrip_pheromone` |
| `src/swarm.rs` `serde_roundtrip_pheromone_type` | `tests/swarm.tcyr` `serde_roundtrip_pheromone_type` |
| `src/swarm.rs` `serde_roundtrip_swarm_behavior` | `tests/swarm.tcyr` `serde_roundtrip_swarm_behavior` |
| `src/territory.rs` `doc TerritoryMark` | `tests/territory.tcyr` `doc_territory_mark` |
| `src/territory.rs` `doc territorial_response` | `tests/territory.tcyr` `doc_territorial_response` |
| `src/territory.rs` `mark_decays` | `tests/territory.tcyr` `mark_decays` |
| `src/territory.rs` `mark_decays_to_zero` | `tests/territory.tcyr` `mark_decays_to_zero` |
| `src/territory.rs` `serde_roundtrip_territory_mark` | `tests/territory.tcyr` `serde_roundtrip_territory_mark` |
| `src/territory.rs` `stronger_territory_more_aggressive` | `tests/territory.tcyr` `stronger_territory_more_aggressive` |
| `src/territory.rs` `weak_mark_inactive` | `tests/territory.tcyr` `weak_mark_inactive` |
| `tests/integration.rs` `allometric_scaling_consistency` | `tests/integration.tcyr` `allometric_scaling_consistency` |
| `tests/integration.rs` `alpha_predator_hunts_successfully` | `tests/integration.tcyr` `alpha_predator_hunts_successfully` |
| `tests/integration.rs` `fearful_fast_creature_flees` | `tests/integration.tcyr` `fearful_fast_creature_flees` |
| `tests/integration.rs` `social_dynamics` | `tests/integration.tcyr` `social_dynamics` |
| `tests/integration.rs` `swarm_decision_making` | `tests/integration.tcyr` `swarm_decision_making` |
| `tests/integration.rs` `territory_lifecycle` | `tests/integration.tcyr` `territory_lifecycle` |

# Model Evaluation Report

Tyre degradation and driver fatigue models, evaluated on heuristic labels computed from their own inputs.
The scores below are therefore expected to be near 100 % and do NOT measure predictive performance.
It is not medical validation. The pit stop model is evaluated on real pit entries in `pit_next_lap_report.md`.

- Rows evaluated: 3956
- Validation type: apparent validation (same data, heuristic labels)

## Tyre Degradation

Confusion matrix: `[[1863, 0, 0], [0, 1078, 0], [0, 0, 1015]]`

Top feature importances:
- tyre_wear_index: 1.0000
- degradation_rate: 0.0000
- speed_loss: 0.0000
- lap_consistency: 0.0000
- compound_performance_decay: 0.0000

## Driver Fatigue Overload

Confusion matrix: `[[2473, 0, 0], [0, 1483, 0], [0, 0, 0]]`

Top feature importances:
- overload_score: 1.0000
- race_duration: 0.0000
- braking_intensity: 0.0000
- lap_inconsistency: 0.0000
- high_speed_exposure: 0.0000
- temperature_stress: 0.0000
- humidity_stress: 0.0000
- performance_degradation: 0.0000

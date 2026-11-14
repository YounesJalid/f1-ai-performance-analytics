# Model Evaluation Report

This report evaluates MVP models on heuristic labels derived from public FastF1 telemetry. It is not medical validation.

- Rows evaluated: 3956
- Validation type: apparent validation on combined historical training frame

## Pitstop

Confusion matrix: `[[2473, 0], [0, 1483]]`

Top feature importances:
- tyre_age: 0.5412
- tyre_performance_drop: 0.2539
- average_sector_time: 0.0873
- lap_time_delta: 0.0591
- track_temperature: 0.0235
- air_temperature: 0.0171
- tyre_compound_encoded: 0.0153
- weather_condition: 0.0027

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

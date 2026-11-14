# Frontend Integration Guide

Base URL:

```text
http://127.0.0.1:8000
```

Use one of these datasets:

```text
2024_monaco_r
2024_silverstone_r
2024_monza_r
2023_bahrain_r
```

## Telemetry

```text
GET /telemetry?dataset=2024_monaco_r&driver_code=VER&limit=1000
```

Response shape:

```json
{
  "summary": {"frame_count": 1000, "duration_ms": 83000, "max_speed": 285},
  "frames": [{"t": 300, "distance": 22.4, "speed": 269, "throttle": 100, "brake": false, "rpm": 10718, "drs": 0}]
}
```

## Laps

```text
GET /laps?dataset=2024_monaco_r&driver_code=VER
```

## Drivers

```text
GET /drivers?dataset=2024_monaco_r
```

## Weather

```text
GET /weather?dataset=2024_monaco_r
```

## Prediction Payload

Use the same payload for all prediction endpoints:

```json
{
  "dataset": "2024_monaco_r",
  "driver_code": "VER",
  "current_lap": 24,
  "tyre_age": 21,
  "lap_time_delta": 1.4,
  "average_sector_time": 31.2,
  "tyre_compound": "MEDIUM",
  "track_temperature": 49.4,
  "air_temperature": 21.1,
  "humidity": 69,
  "wind_speed": 1.1,
  "rainfall": false,
  "gap_to_driver_ahead": 2.1,
  "gap_to_driver_behind": 4.0,
  "speed_loss": 4.0,
  "braking_intensity": 0.5,
  "high_speed_exposure": 0.7,
  "race_duration": 4200,
  "lap_inconsistency": 0.45,
  "stint_length": 21
}
```

## Pit Stop Prediction

```text
POST /pitstop-prediction
```

```json
{"action": "PIT_NOW", "best_pit_stop_lap": 24, "estimated_performance_gain": 3.75, "confidence": 0.99}
```

## Tyre Degradation

```text
POST /tyre-degradation
```

```json
{"category": "MEDIUM", "score": 1.0, "factors": {"tyre_wear_index": 2.9}}
```

## Fatigue Risk

```text
POST /fatigue-risk
```

This is driver fatigue and physical overload risk estimation, not medical injury prediction.

```json
{
  "category": "MEDIUM",
  "score": 0.52,
  "factors": {
    "overload_score": 0.52,
    "heart_rate_estimate": 158.4,
    "biometric_note": "simulated_demo_only"
  }
}
```

## Weather Impact

```text
POST /weather-impact
```

```json
{"weather_strategy_risk_score": 0.15, "recommended_tyre_strategy": "Stay on dry strategy", "factors": {}}
```

## Recommendations

```text
POST /recommendations
```

```json
[
  {"message": "Box this lap", "priority": "HIGH", "type": "PITSTOP", "timing_urgency": "NOW", "details": {}}
]
```

## Race Analysis

```text
POST /race-analysis
```

Use this endpoint for dashboard summary cards because it returns pit stop, tyre, fatigue, weather, and recommendations in one response.


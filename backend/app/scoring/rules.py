"""Rule-based scores for tyre degradation, driver overload and weather risk.

These are NOT machine learning models. Public F1 data has no ground truth for
"tyre degradation level", "driver fatigue" or "weather strategy risk", so each
score is a transparent weighted formula on telemetry proxies, with fixed,
hand-chosen weights and thresholds. They are meant to be explainable
indicators for the dashboard, not validated predictions.

The only trained model in the project is the next-lap pit stop classifier
(app/ml/pit_model.py).
"""

from __future__ import annotations

METHOD = "rule_based_score"

# Category thresholds on the 0..1 scores: score > high -> HIGH, > medium -> MEDIUM.
TYRE_THRESHOLDS = {"medium": 0.38, "high": 0.68}
FATIGUE_THRESHOLDS = {"medium": 0.4, "high": 0.7}
WEATHER_THRESHOLDS = {"prepare": 0.45, "switch": 0.65}

# Driver overload proxy: weight of each normalised factor (sum = 1.0).
FATIGUE_WEIGHTS = {
    "race_duration": 0.16,  # seconds, normalised by 7200 s (2 h)
    "braking_intensity": 0.17,
    "lap_inconsistency": 0.14,
    "high_speed_exposure": 0.14,
    "temperature_stress": 0.12,
    "humidity_stress": 0.08,
    "performance_degradation": 0.08,  # normalised by 3 s
    "tyre_degradation": 0.07,  # normalised by 4 (tyre wear index)
    "stint_length": 0.04,  # normalised by 35 laps
}
FATIGUE_SCALES = {"race_duration": 7200.0, "performance_degradation": 3.0, "tyre_degradation": 4.0, "stint_length": 35.0}


def categorize(score: float, medium: float, high: float) -> str:
    return "HIGH" if score > high else "MEDIUM" if score > medium else "LOW"


def tyre_degradation_score(tyre_wear_index: float, compound_performance_decay: float) -> float:
    """0..1 tyre degradation indicator.

    tyre_wear_index = tyre_age*0.08 + speed_loss*0.2 + lap_inconsistency
    compound_performance_decay = compound_code*0.15 + tyre_age*0.04
    (see app/services/feature_engineering.tyre_features)
    """
    return max(0.0, min(1.0, tyre_wear_index / 4 + compound_performance_decay / 5))


def fatigue_overload_score(features: dict[str, float]) -> float:
    """0..1 driver overload proxy: weighted sum of factors, each clipped to 0..1."""
    total = 0.0
    for name, weight in FATIGUE_WEIGHTS.items():
        value = float(features.get(name, 0.0)) / FATIGUE_SCALES.get(name, 1.0)
        total += min(max(value, 0.0), 1.0) * weight
    return min(1.0, total)


def weather_risk_score(track_temperature: float, wind_speed: float, rainfall: bool) -> float:
    """0..1 weather strategy risk: rain dominates, then distance to a 35 °C track and wind."""
    rain = 1.0 if rainfall else 0.0
    return max(0.0, min(1.0, rain * 0.55 + abs(track_temperature - 35) / 60 + max(wind_speed, 0.0) / 40))


def weather_strategy(score: float, rainfall: bool) -> str:
    if rainfall and score > WEATHER_THRESHOLDS["switch"]:
        return "Switch to INTERMEDIATE or WET depending on standing water"
    if score > WEATHER_THRESHOLDS["prepare"]:
        return "Prepare alternate compound and monitor radar"
    return "Stay on dry strategy"

import numpy as np
import pandas as pd

from app.ml.model_registry import save_model
from app.ml.predictors import FATIGUE_FEATURES, PIT_FEATURES, baseline_models


def train_from_frame(df: pd.DataFrame) -> dict[str, str]:
    models = baseline_models()
    output: dict[str, str] = {}

    df = df.copy().fillna(0)
    if "pit_in" not in df.columns:
        df["pit_in"] = df.get("PitInTime", 0).astype(str).ne("0")
    if "gap_to_driver_ahead" not in df.columns:
        df["gap_to_driver_ahead"] = 3.0
    if "gap_to_driver_behind" not in df.columns:
        df["gap_to_driver_behind"] = 3.0
    df["tyre_performance_drop"] = np.maximum(df["lap_time_delta"], 0) + df["tyre_age"] * 0.03 + df["speed_loss"] * 0.08
    df["weather_condition"] = df["rainfall"].astype(int)
    df["performance_degradation"] = np.maximum(df.get("performance_degradation", df["lap_time_delta"]), 0)
    df["tyre_degradation"] = df.get("tyre_degradation", df["tyre_age"] * 0.08 + df["speed_loss"] * 0.2 + df["lap_inconsistency"])
    df["stint_length"] = df.get("stint_length", df["tyre_age"])
    x_pit = df[PIT_FEATURES]
    y_pit = ((df["tyre_age"] >= 18) | (df["tyre_performance_drop"] > 1.8) | df["pit_in"].astype(bool)).astype(int)
    models["pitstop_classifier"].fit(x_pit, y_pit)
    models["pitstop_gain_regressor"].fit(x_pit, np.maximum(df["tyre_performance_drop"] * 1.6, 0.1))

    tyre_x = pd.DataFrame(
        {
            "degradation_rate": np.maximum(df["lap_time_delta"], 0) / np.maximum(df["tyre_age"], 1),
            "speed_loss": df["speed_loss"],
            "lap_consistency": np.maximum(0, 1 - df["lap_inconsistency"]),
            "tyre_wear_index": df["tyre_age"] * 0.08 + df["speed_loss"] * 0.2 + df["lap_inconsistency"],
            "compound_performance_decay": df["tyre_compound_encoded"] * 0.15 + df["tyre_age"] * 0.04,
        }
    )
    tyre_y = pd.cut(tyre_x["tyre_wear_index"], bins=[-1, 1.6, 3.0, 100], labels=["LOW", "MEDIUM", "HIGH"])
    models["tyre_degradation_classifier"].fit(tyre_x, tyre_y)

    fatigue_x = pd.DataFrame(
        {
            "race_duration": df["lap_number"] * 90,
            "braking_intensity": 0.25 + df["lap_inconsistency"].clip(0, 1) * 0.2,
            "lap_inconsistency": df["lap_inconsistency"],
            "high_speed_exposure": 0.55,
            "temperature_stress": np.maximum(df["track_temperature"] - 35, 0) / 25,
            "humidity_stress": np.maximum(df["humidity"] - 60, 0) / 40,
            "performance_degradation": df["performance_degradation"],
            "tyre_degradation": df["tyre_degradation"],
            "stint_length": df["stint_length"],
            "overload_score": 0.0,
        }
    )
    fatigue_x["overload_score"] = (
        np.minimum(fatigue_x["race_duration"] / 7200, 1) * 0.16
        + fatigue_x["braking_intensity"].clip(0, 1) * 0.17
        + fatigue_x["lap_inconsistency"].clip(0, 1) * 0.14
        + fatigue_x["high_speed_exposure"].clip(0, 1) * 0.14
        + fatigue_x["temperature_stress"].clip(0, 1) * 0.12
        + fatigue_x["humidity_stress"].clip(0, 1) * 0.08
        + (fatigue_x["performance_degradation"] / 3).clip(0, 1) * 0.08
        + (fatigue_x["tyre_degradation"] / 4).clip(0, 1) * 0.07
        + (fatigue_x["stint_length"] / 35).clip(0, 1) * 0.04
    )
    fatigue_x = fatigue_x[FATIGUE_FEATURES]
    fatigue_score = fatigue_x["overload_score"].clip(0, 1)
    fatigue_y = pd.cut(fatigue_score, bins=[-1, 0.4, 0.7, 1.01], labels=["LOW", "MEDIUM", "HIGH"]).astype(str)
    models["fatigue_classifier"].fit(fatigue_x, fatigue_y)

    weather_x = pd.DataFrame(
        {
            "rainfall_impact": df["rainfall"].astype(int),
            "track_temp_effect": abs(df["track_temperature"] - 35) / 25,
            "humidity_effect": np.maximum(df["humidity"] - 65, 0) / 35,
            "wind_effect": np.minimum(df["wind_speed"] / 15, 1),
            "weather_risk_score": 0.0,
        }
    )
    weather_y = np.minimum(1.0, weather_x["rainfall_impact"] * 0.55 + weather_x["track_temp_effect"] * 0.3 + weather_x["wind_effect"] * 0.15)
    models["weather_strategy_regressor"].fit(weather_x, weather_y)

    for name, model in models.items():
        output[name] = str(save_model(name, model))
    return output

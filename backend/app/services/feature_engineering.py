import numpy as np
import pandas as pd

from app.scoring.rules import weather_risk_score


COMPOUND_MAP = {"SOFT": 3, "MEDIUM": 2, "HARD": 1, "INTERMEDIATE": 4, "WET": 5, "UNKNOWN": 0}


def encode_compound(compound: str | None) -> int:
    return COMPOUND_MAP.get((compound or "UNKNOWN").upper(), 0)


def stint_length_or_tyre_age(payload: dict) -> float:
    """Stint length, falling back to tyre age when the field is absent or null."""
    stint_length = payload.get("stint_length")
    if stint_length is None:
        stint_length = payload.get("tyre_age") or 0
    return float(stint_length)


def pitstop_features(payload: dict) -> dict[str, float]:
    tyre_age = float(payload.get("tyre_age", 0))
    lap_delta = float(payload.get("lap_time_delta", 0))
    speed_loss = float(payload.get("speed_loss", 0))
    compound = payload.get("tyre_compound", payload.get("compound", "UNKNOWN"))
    return {
        "tyre_age": tyre_age,
        "lap_time_delta": lap_delta,
        "average_sector_time": float(payload.get("average_sector_time", 30)),
        "tyre_compound_encoded": float(encode_compound(compound)),
        "track_temperature": float(payload.get("track_temperature", 35)),
        "air_temperature": float(payload.get("air_temperature", 25)),
        "weather_condition": float(payload.get("rainfall", False)),
        "gap_to_driver_ahead": float(payload.get("gap_to_driver_ahead", 3)),
        "gap_to_driver_behind": float(payload.get("gap_to_driver_behind", 3)),
        "tyre_performance_drop": max(lap_delta, 0) + max(speed_loss, 0) * 0.08 + tyre_age * 0.03,
    }


def tyre_features(payload: dict) -> dict[str, float]:
    tyre_age = float(payload.get("tyre_age", 0))
    speed_loss = float(payload.get("speed_loss", 0))
    lap_inconsistency = float(payload.get("lap_inconsistency", 0))
    return {
        "degradation_rate": max(float(payload.get("lap_time_delta", 0)), 0) / max(tyre_age, 1),
        "speed_loss": speed_loss,
        "lap_consistency": max(0.0, 1.0 - lap_inconsistency),
        "tyre_wear_index": tyre_age * 0.08 + speed_loss * 0.2 + lap_inconsistency,
        "compound_performance_decay": encode_compound(payload.get("tyre_compound")) * 0.15 + tyre_age * 0.04,
    }


def fatigue_features(payload: dict) -> dict[str, float]:
    lap_inconsistency = float(payload.get("lap_inconsistency", 0))
    braking = float(payload.get("braking_intensity", 0))
    high_speed = float(payload.get("high_speed_exposure", 0))
    track_temp = float(payload.get("track_temperature", payload.get("air_temperature", 25)))
    humidity = float(payload.get("humidity", 50))
    performance_degradation = max(float(payload.get("lap_time_delta", 0)), 0) + max(float(payload.get("speed_loss", 0)), 0) * 0.08
    tyre_degradation = tyre_features(payload)["tyre_wear_index"]
    stint_length = stint_length_or_tyre_age(payload)
    # Public F1 data does not include real driver heart-rate or recovery data.
    # This overload estimate therefore uses telemetry/race-context proxies only.
    return {
        "race_duration": float(payload.get("race_duration", 0)),
        "braking_intensity": braking,
        "lap_inconsistency": lap_inconsistency,
        "high_speed_exposure": high_speed,
        "temperature_stress": max(track_temp - 35, 0) / 25,
        "humidity_stress": max(humidity - 60, 0) / 40,
        "performance_degradation": performance_degradation,
        "tyre_degradation": tyre_degradation,
        "stint_length": stint_length,
        "overload_score": 0.0,
    }


def weather_features(payload: dict) -> dict[str, float]:
    rainfall = 1.0 if payload.get("rainfall", False) else 0.0
    track_temp = float(payload.get("track_temperature", 35))
    humidity = float(payload.get("humidity", 50))
    wind = float(payload.get("wind_speed", 3))
    return {
        "rainfall_impact": rainfall,
        "track_temp_effect": abs(track_temp - 35) / 25,
        "humidity_effect": max(humidity - 65, 0) / 35,
        "wind_effect": min(wind / 15, 1),
        "weather_risk_score": weather_risk_score(track_temp, wind, bool(rainfall)),
    }


def build_training_frame(laps: pd.DataFrame, weather: pd.DataFrame | None = None) -> pd.DataFrame:
    df = laps.copy().sort_values(["driver_code", "lap_number"])
    df["lap_time_delta"] = df.groupby("driver_code")["lap_time_seconds"].transform(lambda s: s - s.rolling(3, min_periods=1).mean())
    df["average_sector_time"] = df[["sector1_seconds", "sector2_seconds", "sector3_seconds"]].mean(axis=1)
    df["tyre_compound_encoded"] = df["compound"].map(encode_compound)
    df["speed_loss"] = np.maximum(df["lap_time_delta"], 0) * 2.5
    df["lap_inconsistency"] = df.groupby("driver_code")["lap_time_seconds"].transform(lambda s: s.rolling(4, min_periods=1).std()).fillna(0)
    df["performance_degradation"] = np.maximum(df["lap_time_delta"], 0) + df["speed_loss"] * 0.08
    df["tyre_degradation"] = df["tyre_age"] * 0.08 + df["speed_loss"] * 0.2 + df["lap_inconsistency"]
    df["stint_length"] = df["tyre_age"]
    df["track_temperature"] = 35.0 if weather is None or weather.empty else float(weather.get("TrackTemp", pd.Series([35])).mean())
    df["air_temperature"] = 25.0 if weather is None or weather.empty else float(weather.get("AirTemp", pd.Series([25])).mean())
    df["humidity"] = 50.0 if weather is None or weather.empty else float(weather.get("Humidity", pd.Series([50])).mean())
    df["wind_speed"] = 3.0 if weather is None or weather.empty else float(weather.get("WindSpeed", pd.Series([3])).mean())
    df["rainfall"] = False if weather is None or weather.empty else bool(weather.get("Rainfall", pd.Series([False])).any())
    return df.fillna(0)

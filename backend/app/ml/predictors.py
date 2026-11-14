import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.tree import DecisionTreeClassifier

from app.ml.model_registry import load_model
from app.services.biometrics import simulate_biometrics
from app.services.feature_engineering import fatigue_features, pitstop_features, tyre_features, weather_features


PIT_FEATURES = [
    "tyre_age",
    "lap_time_delta",
    "average_sector_time",
    "tyre_compound_encoded",
    "track_temperature",
    "air_temperature",
    "weather_condition",
    "gap_to_driver_ahead",
    "gap_to_driver_behind",
    "tyre_performance_drop",
]

FATIGUE_FEATURES = [
    "race_duration",
    "braking_intensity",
    "lap_inconsistency",
    "high_speed_exposure",
    "temperature_stress",
    "humidity_stress",
    "performance_degradation",
    "tyre_degradation",
    "stint_length",
    "overload_score",
]


def _row(features: dict[str, float], order: list[str]) -> pd.DataFrame:
    return pd.DataFrame([{name: float(features.get(name, 0)) for name in order}])


def _feature_order(model: object, fallback: list[str]) -> list[str]:
    names = getattr(model, "feature_names_in_", None)
    return list(names) if names is not None else fallback


def predict_pitstop(payload: dict) -> dict:
    features = pitstop_features(payload)
    classifier = load_model("pitstop_classifier")
    regressor = load_model("pitstop_gain_regressor")
    x = _row(features, PIT_FEATURES)
    if classifier is None:
        risk = features["tyre_performance_drop"] + max(features["tyre_age"] - 16, 0) * 0.08
        pit_now = risk > 1.8 or bool(payload.get("rainfall", False))
        confidence = min(0.95, 0.55 + abs(risk - 1.8) / 5)
    else:
        pit_now = bool(classifier.predict(x)[0])
        confidence = float(np.max(classifier.predict_proba(x))) if hasattr(classifier, "predict_proba") else 0.75
    gain = float(regressor.predict(x)[0]) if regressor is not None else round(max(features["tyre_performance_drop"] * 1.6, 0.2), 2)
    current_lap = int(payload.get("current_lap", 1))
    best_lap = current_lap if pit_now else current_lap + max(1, int(6 - min(features["tyre_age"] / 5, 5)))
    return {
        "action": "PIT_NOW" if pit_now else "STAY_OUT",
        "best_pit_stop_lap": best_lap,
        "estimated_performance_gain": round(gain, 2),
        "confidence": round(confidence, 2),
    }


def predict_tyre_degradation(payload: dict) -> dict:
    features = tyre_features(payload)
    model = load_model("tyre_degradation_classifier")
    x = _row(features, list(features.keys()))
    if model is not None:
        category = str(model.predict(x)[0])
        score = float(np.max(model.predict_proba(x))) if hasattr(model, "predict_proba") else 0.7
    else:
        score = min(1.0, features["tyre_wear_index"] / 4 + features["compound_performance_decay"] / 5)
        category = "HIGH" if score > 0.68 else "MEDIUM" if score > 0.38 else "LOW"
    return {"category": category, "score": round(score, 2), "factors": features}


def predict_fatigue(payload: dict) -> dict:
    features = fatigue_features(payload)
    raw_score = (
        min(features["race_duration"] / 7200, 1) * 0.16
        + min(features["braking_intensity"], 1) * 0.17
        + min(features["lap_inconsistency"], 1) * 0.14
        + min(features["high_speed_exposure"], 1) * 0.14
        + min(features["temperature_stress"], 1) * 0.12
        + min(features["humidity_stress"], 1) * 0.08
        + min(features["performance_degradation"] / 3, 1) * 0.08
        + min(features["tyre_degradation"] / 4, 1) * 0.07
        + min(features["stint_length"] / 35, 1) * 0.04
    )
    features["overload_score"] = min(1.0, raw_score)
    model = load_model("fatigue_classifier")
    if model is not None:
        x = _row(features, _feature_order(model, FATIGUE_FEATURES))
        category = str(model.predict(x)[0])
    else:
        category = "HIGH" if features["overload_score"] > 0.7 else "MEDIUM" if features["overload_score"] > 0.4 else "LOW"
    factors = {**features, **simulate_biometrics(payload), "biometric_note": "simulated_demo_only"}
    return {"category": category, "score": round(features["overload_score"], 2), "factors": factors}


def predict_weather(payload: dict) -> dict:
    features = weather_features(payload)
    model = load_model("weather_strategy_regressor")
    x = _row(features, list(features.keys()))
    score = float(model.predict(x)[0]) if model is not None else features["weather_risk_score"]
    score = max(0.0, min(1.0, score))
    if payload.get("rainfall", False) and score > 0.65:
        strategy = "Switch to INTERMEDIATE or WET depending on standing water"
    elif score > 0.45:
        strategy = "Prepare alternate compound and monitor radar"
    else:
        strategy = "Stay on dry strategy"
    return {"weather_strategy_risk_score": round(score, 2), "recommended_tyre_strategy": strategy, "factors": features}


def baseline_models() -> dict:
    return {
        "pitstop_classifier": RandomForestClassifier(n_estimators=80, random_state=42),
        "pitstop_gain_regressor": RandomForestRegressor(n_estimators=80, random_state=42),
        "tyre_degradation_classifier": DecisionTreeClassifier(max_depth=5, random_state=42),
        "fatigue_classifier": DecisionTreeClassifier(max_depth=4, random_state=42),
        "weather_strategy_regressor": LinearRegression(),
    }

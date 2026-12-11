"""Prediction entry points used by the API.

- predict_pitstop: next-lap pit stop classifier trained on real FastF1 pit
  entries (app/ml/pit_model.py), with a tyre-age rule fallback.
- predict_tyre_degradation, predict_fatigue, predict_weather: rule-based
  scores (app/scoring/rules.py), not machine learning models.
"""

import pandas as pd

from app.ml.model_registry import load_model
from app.ml.pit_dataset import features_from_payload
from app.ml.pit_model import MODEL_NAME as PIT_MODEL_NAME
from app.scoring import rules
from app.services.biometrics import simulate_biometrics
from app.services.feature_engineering import fatigue_features, pitstop_features, tyre_features, weather_features

# Per-compound tyre-age thresholds of the rule baseline, as fitted on the 2024
# season by scripts/train_pit_model.py. Used only when no trained model exists.
PIT_RULE_FALLBACK_THRESHOLDS = {"SOFT": 14, "MEDIUM": 25, "HARD": 19, "WET": 24, "OTHER": 24}


def predict_pitstop(payload: dict) -> dict:
    """Pit-on-next-lap decision from the classifier trained on real FastF1 pit entries.

    Without a trained model (fresh clone), falls back to the tyre-age rule
    baseline. The performance gain is a rule-based estimate, not a model output.
    """
    features = pitstop_features(payload)
    current_lap = int(payload.get("current_lap", 1))
    bundle = load_model(PIT_MODEL_NAME)
    if isinstance(bundle, dict) and "model" in bundle:
        x = pd.DataFrame([features_from_payload(payload)])[bundle["features"]]
        probability = float(bundle["model"].predict_proba(x)[0, 1])
        threshold = float(bundle["threshold"])
        pit_now = probability >= threshold
        confidence = probability if pit_now else 1 - probability
        source = PIT_MODEL_NAME
    else:
        compound = str(payload.get("tyre_compound", "UNKNOWN")).upper()
        compound = "WET" if compound == "INTERMEDIATE" else compound
        threshold = float(PIT_RULE_FALLBACK_THRESHOLDS.get(compound, PIT_RULE_FALLBACK_THRESHOLDS["OTHER"]))
        pit_now = features["tyre_age"] >= threshold
        probability = None
        confidence = 0.5
        source = "tyre_age_rule_fallback"
    # Rule-based estimates (not model outputs): the classifier only predicts
    # whether the driver pits on the next lap.
    gain = round(max(features["tyre_performance_drop"] * 1.6, 0.2), 2)
    best_lap = current_lap + 1 if pit_now else current_lap + max(1, int(6 - min(features["tyre_age"] / 5, 5)))
    # The suggested lap cannot fall after the chequered flag; with no lap left, there is nothing to pit for.
    total_laps = payload.get("total_laps")
    if total_laps:
        total_laps = int(total_laps)
        if current_lap >= total_laps:
            pit_now = False
        best_lap = min(best_lap, total_laps)
    return {
        "action": "PIT_NOW" if pit_now else "STAY_OUT",
        "best_pit_stop_lap": best_lap,
        "estimated_performance_gain": gain,
        "confidence": round(confidence, 2),
        "pit_next_lap_probability": None if probability is None else round(probability, 3),
        "decision_threshold": round(threshold, 3),
        "model_source": source,
        "estimate_method": "rule_based",
    }


def predict_tyre_degradation(payload: dict) -> dict:
    features = tyre_features(payload)
    score = rules.tyre_degradation_score(features["tyre_wear_index"], features["compound_performance_decay"])
    category = rules.categorize(score, **rules.TYRE_THRESHOLDS)
    return {"category": category, "score": round(score, 2), "factors": features, "method": rules.METHOD}


def predict_fatigue(payload: dict) -> dict:
    features = fatigue_features(payload)
    features["overload_score"] = rules.fatigue_overload_score(features)
    category = rules.categorize(features["overload_score"], **rules.FATIGUE_THRESHOLDS)
    factors = {**features, **simulate_biometrics(payload), "biometric_note": "simulated_demo_only"}
    return {"category": category, "score": round(features["overload_score"], 2), "factors": factors, "method": rules.METHOD}


def predict_weather(payload: dict) -> dict:
    features = weather_features(payload)
    score = features["weather_risk_score"]
    return {
        "weather_strategy_risk_score": round(score, 2),
        "recommended_tyre_strategy": rules.weather_strategy(score, bool(payload.get("rainfall", False))),
        "factors": features,
        "method": rules.METHOD,
    }

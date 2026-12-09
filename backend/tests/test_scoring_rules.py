import pytest

import app.ml.predictors as predictors
from app.scoring import rules

BASE = {
    "current_lap": 24,
    "tyre_age": 12,
    "lap_time_delta": 0.5,
    "tyre_compound": "MEDIUM",
    "track_temperature": 38,
    "humidity": 55,
    "wind_speed": 4,
    "rainfall": False,
    "speed_loss": 1.0,
    "braking_intensity": 0.4,
    "high_speed_exposure": 0.5,
    "race_duration": 3000,
    "lap_inconsistency": 0.3,
}


def test_categorize_thresholds() -> None:
    assert rules.categorize(0.38, **rules.TYRE_THRESHOLDS) == "LOW"
    assert rules.categorize(0.39, **rules.TYRE_THRESHOLDS) == "MEDIUM"
    assert rules.categorize(0.69, **rules.TYRE_THRESHOLDS) == "HIGH"


def test_fatigue_weights_sum_to_one() -> None:
    assert sum(rules.FATIGUE_WEIGHTS.values()) == pytest.approx(1.0)


@pytest.mark.parametrize(
    "predict, score_key, field, low, high",
    [
        (predictors.predict_tyre_degradation, "score", "tyre_age", 2, 30),
        (predictors.predict_tyre_degradation, "score", "speed_loss", 0, 6),
        (predictors.predict_fatigue, "score", "race_duration", 600, 6000),
        (predictors.predict_fatigue, "score", "track_temperature", 30, 50),
        (predictors.predict_fatigue, "score", "braking_intensity", 0.1, 0.9),
        (predictors.predict_weather, "weather_strategy_risk_score", "wind_speed", 0, 12),
        (predictors.predict_weather, "weather_strategy_risk_score", "track_temperature", 36, 50),
        (predictors.predict_weather, "weather_strategy_risk_score", "rainfall", False, True),
    ],
)
def test_scores_are_bounded_and_monotonic(predict, score_key, field, low, high) -> None:
    low_score = predict({**BASE, field: low})[score_key]
    high_score = predict({**BASE, field: high})[score_key]
    assert 0 <= low_score <= 1 and 0 <= high_score <= 1
    assert high_score >= low_score


def test_extreme_inputs_stay_in_range() -> None:
    extreme = {**BASE, "tyre_age": 200, "speed_loss": 50, "lap_inconsistency": 10, "race_duration": 99999,
               "track_temperature": 70, "humidity": 100, "wind_speed": 80, "rainfall": True}
    assert predictors.predict_tyre_degradation(extreme)["category"] == "HIGH"
    assert predictors.predict_fatigue(extreme)["score"] <= 1
    assert predictors.predict_weather(extreme)["weather_strategy_risk_score"] == 1


def test_responses_declare_rule_based_method() -> None:
    for predict in (predictors.predict_tyre_degradation, predictors.predict_fatigue, predictors.predict_weather):
        assert predict(BASE)["method"] == rules.METHOD


def test_scores_do_not_depend_on_saved_models(monkeypatch) -> None:
    before = [p(BASE) for p in (predictors.predict_tyre_degradation, predictors.predict_fatigue, predictors.predict_weather)]
    monkeypatch.setattr(predictors, "load_model", lambda name: (_ for _ in ()).throw(AssertionError(name)))
    after = [p(BASE) for p in (predictors.predict_tyre_degradation, predictors.predict_fatigue, predictors.predict_weather)]
    assert before == after


def test_weather_strategy_levels() -> None:
    assert rules.weather_strategy(0.9, rainfall=True).startswith("Switch")
    assert rules.weather_strategy(0.5, rainfall=False).startswith("Prepare")
    assert rules.weather_strategy(0.1, rainfall=False) == "Stay on dry strategy"

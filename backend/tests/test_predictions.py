from app.ml.predictors import predict_fatigue, predict_pitstop, predict_tyre_degradation, predict_weather


PAYLOAD = {
    "driver_code": "VER",
    "current_lap": 24,
    "tyre_age": 21,
    "lap_time_delta": 1.4,
    "average_sector_time": 31.2,
    "tyre_compound": "MEDIUM",
    "track_temperature": 42,
    "air_temperature": 31,
    "humidity": 55,
    "wind_speed": 5,
    "rainfall": False,
    "gap_to_driver_ahead": 2.1,
    "gap_to_driver_behind": 4.0,
    "speed_loss": 4.0,
    "braking_intensity": 0.5,
    "high_speed_exposure": 0.7,
    "race_duration": 4200,
    "lap_inconsistency": 0.45,
}


def test_pitstop_prediction_shape() -> None:
    result = predict_pitstop(PAYLOAD)
    assert result["action"] in {"PIT_NOW", "STAY_OUT"}
    assert result["best_pit_stop_lap"] >= PAYLOAD["current_lap"]


def test_category_predictions_shape() -> None:
    assert predict_tyre_degradation(PAYLOAD)["category"] in {"LOW", "MEDIUM", "HIGH"}
    assert predict_fatigue(PAYLOAD)["category"] in {"LOW", "MEDIUM", "HIGH"}


def test_weather_prediction_shape() -> None:
    result = predict_weather(PAYLOAD)
    assert 0 <= result["weather_strategy_risk_score"] <= 1


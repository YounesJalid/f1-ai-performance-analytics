from app.ml.predictors import predict_fatigue


def test_fatigue_overload_uses_proxy_and_simulated_biometrics() -> None:
    result = predict_fatigue(
        {
            "race_duration": 5400,
            "braking_intensity": 0.7,
            "lap_inconsistency": 0.6,
            "high_speed_exposure": 0.8,
            "track_temperature": 45,
            "humidity": 72,
            "lap_time_delta": 1.8,
            "speed_loss": 4.0,
            "tyre_age": 24,
            "stint_length": 24,
        }
    )
    assert result["category"] in {"LOW", "MEDIUM", "HIGH"}
    assert "overload_score" in result["factors"]
    assert result["factors"]["biometric_note"] == "simulated_demo_only"
    assert "heart_rate_estimate" in result["factors"]


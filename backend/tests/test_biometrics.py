from app.services.biometrics import simulate_biometrics


def test_simulated_biometrics_are_bounded_demo_values() -> None:
    values = simulate_biometrics(
        {
            "braking_intensity": 0.6,
            "high_speed_exposure": 0.7,
            "race_duration": 5000,
            "track_temperature": 48,
            "humidity": 70,
            "lap_time_delta": 1.2,
            "speed_loss": 3.0,
            "stint_length": 22,
        }
    )
    assert 100 <= values["heart_rate_estimate"] <= 190
    assert 0 <= values["heat_stress_index"] <= 1
    assert 0 <= values["physical_load_score"] <= 1
    assert 0 <= values["recovery_need_score"] <= 1


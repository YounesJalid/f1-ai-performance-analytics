from app.services.recommendation_engine import build_recommendations


def test_recommendations_include_race_engineer_message() -> None:
    recommendations = build_recommendations(
        {
            "current_lap": 25,
            "tyre_age": 24,
            "lap_time_delta": 1.8,
            "average_sector_time": 31,
            "tyre_compound": "MEDIUM",
            "track_temperature": 45,
            "air_temperature": 28,
            "humidity": 65,
            "wind_speed": 3,
            "rainfall": False,
            "gap_to_driver_ahead": 2,
            "gap_to_driver_behind": 3,
            "speed_loss": 4,
            "braking_intensity": 0.6,
            "high_speed_exposure": 0.7,
            "race_duration": 4800,
            "lap_inconsistency": 0.4,
        }
    )
    assert recommendations
    assert {"message", "priority", "type", "timing_urgency"}.issubset(recommendations[0])

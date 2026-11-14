import pandas as pd

from scripts.evaluate_models import _fatigue_frame, _prepare, _tyre_frame


def test_evaluation_helpers_build_expected_frames() -> None:
    df = pd.DataFrame(
        [
            {
                "lap_time_delta": 0.4,
                "tyre_age": 8,
                "speed_loss": 1.0,
                "lap_inconsistency": 0.2,
                "tyre_compound_encoded": 2,
                "rainfall": False,
                "lap_number": 8,
                "track_temperature": 39,
                "humidity": 62,
                "PitInTime": 0,
            }
        ]
    )
    prepared = _prepare(df)
    tyre_x, tyre_y = _tyre_frame(prepared)
    fatigue_x, fatigue_y = _fatigue_frame(prepared)
    assert "tyre_wear_index" in tyre_x.columns
    assert tyre_y.iloc[0] in {"LOW", "MEDIUM", "HIGH"}
    assert "overload_score" in fatigue_x.columns
    assert fatigue_y.iloc[0] in {"LOW", "MEDIUM", "HIGH"}


import pandas as pd

from app.services.preprocessing import clean_laps


def test_clean_laps_normalizes_fastf1_columns() -> None:
    df = pd.DataFrame(
        {
            "Driver": ["VER", "VER"],
            "LapNumber": [1, 2],
            "LapTime": [pd.Timedelta(seconds=92), pd.Timedelta(seconds=91)],
            "Compound": ["SOFT", None],
        }
    )
    cleaned = clean_laps(df)
    assert list(cleaned["driver_code"]) == ["VER", "VER"]
    assert cleaned["lap_time_seconds"].iloc[0] == 92
    assert cleaned["compound"].iloc[1] == "UNKNOWN"


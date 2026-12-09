"""Gap to leader must come from lap end times, not from summing filtered laps."""

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.services.race_gaps import gap_to_leader


def _laps(rows: list[tuple[str, int, float]]) -> pd.DataFrame:
    """rows: (driver, lap, session time at lap end in seconds), Time as FastF1 strings."""
    frame = pd.DataFrame(rows, columns=["driver_code", "lap_number", "end"])
    frame["Time"] = pd.to_timedelta(frame.pop("end"), unit="s").astype(str)
    return frame


def _gap(frame: pd.DataFrame, driver: str, lap: int) -> float:
    gaps = gap_to_leader(frame)
    return gaps[(frame.driver_code == driver) & (frame.lap_number == lap)].iloc[0]


def test_gap_is_difference_of_lap_end_times() -> None:
    frame = _laps([("VER", 1, 100.0), ("NOR", 1, 101.5), ("VER", 2, 190.0), ("NOR", 2, 190.8)])
    assert _gap(frame, "VER", 2) == 0.0
    assert _gap(frame, "NOR", 1) == 1.5
    assert _gap(frame, "NOR", 2) == 0.8


def test_missing_lap_does_not_shift_later_gaps() -> None:
    # NOR's pit lap 2 was filtered out of laps.csv: summing lap times would put
    # NOR ~90 s ahead from lap 3 on. End times keep the real 5 s gap.
    frame = _laps([("VER", 1, 100.0), ("VER", 2, 190.0), ("VER", 3, 280.0),
                   ("NOR", 1, 101.0), ("NOR", 3, 285.0)])
    assert _gap(frame, "NOR", 3) == 5.0
    assert (gap_to_leader(frame) >= 0).all()


def test_missing_leader_lap_uses_interpolated_reference() -> None:
    # VER's lap 2 is missing; without interpolation NOR would look like the leader.
    frame = _laps([("VER", 1, 100.0), ("VER", 3, 280.0),
                   ("NOR", 1, 102.0), ("NOR", 2, 194.0), ("NOR", 3, 284.0)])
    assert _gap(frame, "NOR", 2) == 4.0


def test_missing_time_gives_nan() -> None:
    frame = _laps([("VER", 1, 100.0), ("NOR", 1, 101.0)])
    frame.loc[1, "Time"] = np.nan
    gaps = gap_to_leader(frame)
    assert gaps.iloc[0] == 0.0 and np.isnan(gaps.iloc[1])
    assert gap_to_leader(frame.drop(columns="Time")).isna().all()


def test_routes_use_lap_end_times(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "processed_data_dir", str(tmp_path))
    (tmp_path / "2024_testgp_r").mkdir()
    frame = _laps([("VER", 1, 100.0), ("VER", 2, 190.0), ("VER", 3, 280.0),
                   ("NOR", 1, 101.0), ("NOR", 3, 285.0)])
    frame["lap_time_seconds"] = [100.0, 90.0, 90.0, 101.0, 92.0]
    frame.to_csv(tmp_path / "2024_testgp_r" / "laps.csv", index=False)
    client = TestClient(app)

    chart = client.get("/gap-chart?dataset=2024_testgp_r").json()["rows"]
    assert next(r for r in chart if r["driver"] == "NOR" and r["lap"] == 3)["gap"] == 5.0

    seq = client.get("/race-sequence?dataset=2024_testgp_r&limit=1").json()["rows"]
    assert len(seq) == 1 and seq[0]["gap_to_leader"] is not None  # computed before the limit

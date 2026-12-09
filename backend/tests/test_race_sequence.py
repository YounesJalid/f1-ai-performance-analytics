"""Lap-based routes must handle missing values (qualifying has no race position)."""

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.utils.frames import records_without_nan

DATASET = "2024_testgp_q"


def _qualifying_laps() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "driver_code": ["VER", "VER", "NOR", "NOR"],
            "lap_number": [1.0, 2.0, 1.0, 2.0],
            "position": [np.nan] * 4,  # FastF1 gives no position in qualifying
            "lap_time_seconds": [83.1, np.nan, 83.4, 82.9],
            "compound": ["SOFT", "SOFT", "SOFT", "SOFT"],
            "tyre_age": [1.0, 2.0, 1.0, 2.0],
            "PitInTime": [np.nan, "0 days 00:20:00", np.nan, np.nan],
            "PitOutTime": [np.nan] * 4,
            "sector1_seconds": [20.1, np.nan, 20.3, 20.0],
            "sector2_seconds": [35.0, np.nan, 35.1, 34.9],
            "sector3_seconds": [28.0, np.nan, 28.0, 28.0],
            "Stint": [1.0, 1.0, 1.0, 1.0],
        }
    )


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "processed_data_dir", str(tmp_path))
    (tmp_path / DATASET).mkdir()
    _qualifying_laps().to_csv(tmp_path / DATASET / "laps.csv", index=False)
    return TestClient(app)


@pytest.mark.parametrize("route", ["/race-sequence", "/race-trace", "/replay", "/pitstops", "/stints"])
def test_lap_routes_accept_missing_positions(client, route) -> None:
    response = client.get(f"{route}?dataset={DATASET}")
    assert response.status_code == 200, response.text


def test_race_sequence_returns_null_for_missing_values(client) -> None:
    rows = client.get(f"/race-sequence?dataset={DATASET}").json()["rows"]
    assert all(row["position"] is None for row in rows)
    ver_lap2 = next(r for r in rows if r["driver_code"] == "VER" and r["lap_number"] == 2)
    assert ver_lap2["lap_time_seconds"] is None
    assert ver_lap2["pit_in"] is True
    assert next(r for r in rows if r["driver_code"] == "NOR" and r["lap_number"] == 1)["pit_in"] is False


def test_records_without_nan_turns_nan_into_none() -> None:
    frame = pd.DataFrame({"a": [1.0, np.nan], "b": ["x", None]})
    assert records_without_nan(frame) == [{"a": 1.0, "b": "x"}, {"a": None, "b": None}]

"""Telemetry endpoint tests.

These tests build a tiny dataset in a temporary folder, so they do not depend
on locally collected FastF1 data and never call the network.
"""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.routes import telemetry as telemetry_routes

DATASET = "2024_testgp_r"
RAW_ONLY_DATASET = "2024_rawgp_r"


def _processed_frames(n: int = 20) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "t": [i * 250 for i in range(n)],
            "distance": [i * 15.0 for i in range(n)],
            "speed": [200 + i for i in range(n)],
            "throttle": [100] * n,
            "brake": [False] * n,
            "rpm": [10500] * n,
            "drs": [0] * n,
            "gear": [7] * n,
        }
    )


def _raw_fastf1_car_data(n: int = 40) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Date": pd.date_range("2024-05-26 13:00:00", periods=n, freq="250ms").astype(str),
            "RPM": [10500] * n,
            "Speed": [250 + (i % 10) for i in range(n)],
            "nGear": [7] * n,
            "Throttle": [100] * n,
            "Brake": [False] * n,
            "DRS": [0] * n,
            "Time": pd.to_timedelta(range(0, n * 250, 250), unit="ms").astype(str),
            "Distance": [i * 17.0 for i in range(n)],
        }
    )


@pytest.fixture
def client(tmp_path, monkeypatch):
    settings = get_settings()
    processed = tmp_path / "processed"
    raw = tmp_path / "raw"
    monkeypatch.setattr(settings, "processed_data_dir", str(processed))
    monkeypatch.setattr(settings, "raw_data_dir", str(raw))
    # Never reach the FastF1 servers during tests.
    monkeypatch.setattr(telemetry_routes, "_try_generate_from_fastf1", lambda *args, **kwargs: False)

    dataset_dir = processed / DATASET
    dataset_dir.mkdir(parents=True)
    for driver in ["HAM", "NOR", "VER"]:
        _processed_frames().to_csv(dataset_dir / f"telemetry_frames_{driver}.csv", index=False)

    raw_dir = raw / RAW_ONLY_DATASET
    raw_dir.mkdir(parents=True)
    _raw_fastf1_car_data().to_csv(raw_dir / "telemetry_PER.csv", index=False)

    return TestClient(app)


def test_existing_telemetry_response_remains_compatible(client) -> None:
    response = client.get(f"/telemetry?dataset={DATASET}&driver_code=VER&limit=5")

    assert response.status_code == 200
    data = response.json()
    assert data["telemetry_available"] is True
    assert data["frames"]
    assert data["summary"]["frame_count"] == 5


def test_missing_processed_telemetry_is_generated_from_raw_file(client, tmp_path) -> None:
    response = client.get(f"/telemetry?dataset={RAW_ONLY_DATASET}&driver_code=PER&limit=5")

    assert response.status_code == 200
    data = response.json()
    assert data["telemetry_available"] is True
    assert data["summary"]["frame_count"] == 5
    assert (tmp_path / "processed" / RAW_ONLY_DATASET / "telemetry_frames_PER.csv").exists()


def test_unavailable_telemetry_returns_clean_response(client) -> None:
    response = client.get("/telemetry?dataset=2099_missing_r&driver_code=PER&limit=5")

    assert response.status_code == 200
    data = response.json()
    assert data["telemetry_available"] is False
    assert data["frames"] == []
    assert "Telemetry is not available" in data["message"]


def test_available_telemetry_drivers_endpoint_lists_processed_drivers(client) -> None:
    response = client.get(f"/telemetry-drivers?dataset={DATASET}")

    assert response.status_code == 200
    data = response.json()
    assert data["dataset"] == DATASET
    assert {"HAM", "NOR", "VER"}.issubset(set(data["drivers"]))

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_missing_processed_telemetry_generates_from_fastf1_when_cached() -> None:
    response = client.get("/telemetry?dataset=2024_silverstone_r&driver_code=PER&limit=5")

    assert response.status_code == 200
    data = response.json()
    assert data["telemetry_available"] is True
    assert data["frames"]
    assert data["summary"]["frame_count"] == 5


def test_unavailable_telemetry_returns_clean_response() -> None:
    response = client.get("/telemetry?dataset=2099_missing_r&driver_code=PER&limit=5")

    assert response.status_code == 200
    data = response.json()
    assert data["telemetry_available"] is False
    assert data["frames"] == []
    assert "Telemetry is not available" in data["message"]


def test_available_telemetry_drivers_endpoint_lists_processed_drivers() -> None:
    response = client.get("/telemetry-drivers?dataset=2024_silverstone_r")

    assert response.status_code == 200
    data = response.json()
    assert data["dataset"] == "2024_silverstone_r"
    assert {"HAM", "NOR", "VER"}.issubset(set(data["drivers"]))


def test_existing_telemetry_response_remains_compatible() -> None:
    response = client.get("/telemetry?dataset=2024_monaco_r&driver_code=VER&limit=5")

    assert response.status_code == 200
    data = response.json()
    assert data["telemetry_available"] is True
    assert data["frames"]
    assert data["summary"]["frame_count"] == 5

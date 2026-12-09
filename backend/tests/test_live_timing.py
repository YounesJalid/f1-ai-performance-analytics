from datetime import datetime, timezone

from fastapi.testclient import TestClient

import app.routes.data as data_routes
from app.main import app
from app.services.live_timing import current_tyre_age, fetch_live_timing, summarize

SESSION = {"session_key": 9472, "session_name": "Race", "circuit_short_name": "Sakhir", "country_name": "Bahrain",
           "date_start": "2024-03-02T15:00:00+00:00"}
DATA = {
    "position": [
        {"driver_number": 1, "date": "2024-03-02T15:03:00+00:00", "position": 2},
        {"driver_number": 1, "date": "2024-03-02T15:40:00+00:00", "position": 1},
        {"driver_number": 11, "date": "2024-03-02T15:40:00+00:00", "position": 2},
    ],
    "intervals": [
        {"driver_number": 11, "date": "2024-03-02T15:39:00+00:00", "gap_to_leader": 9.1, "interval": 9.1},
        {"driver_number": 11, "date": "2024-03-02T15:41:00+00:00", "gap_to_leader": 10.4, "interval": 10.4},
    ],
    "stints": [  # returned out of order on purpose
        {"driver_number": 1, "stint_number": 2, "lap_start": 18, "lap_end": 37, "compound": "HARD", "tyre_age_at_start": 0},
        {"driver_number": 1, "stint_number": 1, "lap_start": 1, "lap_end": 17, "compound": "SOFT", "tyre_age_at_start": 3},
        {"driver_number": 11, "stint_number": 1, "lap_start": 1, "lap_end": 20, "compound": "MEDIUM", "tyre_age_at_start": 2},
    ],
    "pit": [{"driver_number": 1, "lap_number": 17}],
    "laps": [{"driver_number": 1, "lap_number": n} for n in range(1, 25)] + [{"driver_number": 11, "lap_number": n} for n in range(1, 25)],
}


def test_tyre_age_is_the_current_age_not_the_age_at_stint_start() -> None:
    stint = {"lap_start": 18, "tyre_age_at_start": 0}
    assert current_tyre_age(stint, current_lap=24) == 7  # laps 18..24 on these tyres
    assert current_tyre_age({"lap_start": 1, "tyre_age_at_start": 3}, current_lap=1) == 4  # used tyres
    assert current_tyre_age({"lap_start": 1, "lap_end": 5, "tyre_age_at_start": 0}, current_lap=None) == 5
    assert current_tyre_age({"lap_start": 1, "tyre_age_at_start": None}, current_lap=4) is None


def test_summarize_uses_latest_rows_per_driver() -> None:
    result = summarize(SESSION, DATA, now=datetime(2024, 3, 2, 15, 45, tzinfo=timezone.utc))
    assert result["live"] is True
    ver, per = result["drivers"]
    assert (ver["driver_number"], ver["position"], ver["compound"], ver["tyre_age"], ver["pit_stops"]) == (1, 1, "HARD", 7, 1)
    assert (per["position"], per["gap_to_leader"], per["compound"], per["tyre_age"]) == (2, 10.4, "MEDIUM", 26)
    assert summarize(SESSION, DATA, now=datetime(2024, 3, 3, tzinfo=timezone.utc))["live"] is False


class _Client:
    def __init__(self):
        self.calls = []

    def get(self, endpoint, **params):
        self.calls.append((endpoint, params))
        if endpoint == "sessions":
            return [
                {**SESSION, "session_key": 1, "date_start": "2023-03-05T15:00:00+00:00"},
                SESSION,
                {**SESSION, "session_key": 2, "date_start": "2099-03-01T15:00:00+00:00"},  # scheduled, no data yet
            ]
        return DATA[endpoint]


def test_fetch_picks_the_latest_race_session_that_has_started() -> None:
    client = _Client()
    result = fetch_live_timing(client)
    assert result["session"]["key"] == 9472
    assert {params.get("session_key") for endpoint, params in client.calls if endpoint != "sessions"} == {9472}


def test_route_returns_summary_and_reports_errors(monkeypatch) -> None:
    monkeypatch.setattr(data_routes, "_live_timing_client", lambda: _Client())
    body = TestClient(app).get("/live-timing").json()
    assert body["drivers"][0]["tyre_age"] == 7

    class _Broken:
        def get(self, endpoint, **params):
            raise RuntimeError("OpenF1 unreachable")

    monkeypatch.setattr(data_routes, "_live_timing_client", lambda: _Broken())
    body = TestClient(app).get("/live-timing").json()
    assert body == {"live": False, "session": None, "drivers": [], "error": "OpenF1 unreachable"}

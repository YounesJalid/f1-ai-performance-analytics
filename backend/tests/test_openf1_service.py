import pytest

from app.services.openf1_service import OpenF1Client, OpenF1Error


class _Response:
    def __init__(self, status_code: int, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else []

    def json(self):
        return self._payload


class _Session:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return self.responses.pop(0)


def _client(session, tmp_path=None, sleeps=None):
    return OpenF1Client(cache_dir=tmp_path, pause_seconds=0, session=session, sleep=(sleeps.append if sleeps is not None else lambda s: None))


def test_get_builds_url_and_drops_empty_params() -> None:
    session = _Session([_Response(200, [{"lap_number": 1}])])
    rows = _client(session).get("laps", session_key=9472, driver_number=None)
    assert rows == [{"lap_number": 1}]
    assert session.calls == [("https://api.openf1.org/v1/laps", {"session_key": 9472})]


def test_responses_are_cached_on_disk(tmp_path) -> None:
    session = _Session([_Response(200, [{"a": 1}])])
    client = _client(session, tmp_path)
    assert client.get("stints", session_key=1) == [{"a": 1}]
    assert client.get("stints", session_key=1) == [{"a": 1}]
    assert len(session.calls) == 1
    assert len(list(tmp_path.glob("stints_*.json"))) == 1


def test_rate_limit_is_retried_with_backoff() -> None:
    sleeps: list[float] = []
    session = _Session([_Response(429), _Response(503), _Response(200, [{"ok": True}])])
    assert _client(session, sleeps=sleeps).get("pit", session_key=1) == [{"ok": True}]
    assert sleeps == [1, 2]


def test_no_match_returns_empty_and_client_errors_raise() -> None:
    assert _client(_Session([_Response(404)])).get("pit", session_key=1) == []
    with pytest.raises(OpenF1Error):
        _client(_Session([_Response(422)])).get("pit", session_key=1)

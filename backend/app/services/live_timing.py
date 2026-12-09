"""Latest timing state per driver for the most recent OpenF1 race session."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.services.openf1_service import OpenF1Client

LIVE_WINDOW = timedelta(hours=2)
ENDPOINTS = ("position", "intervals", "stints", "pit", "laps")


def _latest_by_driver(rows: list[dict], key) -> dict[int, dict]:
    latest: dict[int, dict] = {}
    for row in rows:
        driver = row.get("driver_number")
        if driver is None or key(row) is None:
            continue
        if driver not in latest or key(row) > key(latest[driver]):
            latest[driver] = row
    return latest


def current_tyre_age(stint: dict, current_lap: int | None) -> int | None:
    """Laps on the current tyres, counting the lap in progress (FastF1 TyreLife convention).

    OpenF1 only gives ``tyre_age_at_start``: the age when the stint began.
    """
    age_at_start = stint.get("tyre_age_at_start")
    if age_at_start is None:
        return None
    lap = current_lap if current_lap is not None else stint.get("lap_end")
    if lap is None or stint.get("lap_start") is None or lap < stint["lap_start"]:
        return int(age_at_start)
    return int(age_at_start + lap - stint["lap_start"] + 1)


def summarize(session: dict, data: dict[str, list[dict]], now: datetime | None = None) -> dict:
    """Build the /live-timing response from raw OpenF1 rows of one session."""
    positions = _latest_by_driver(data.get("position", []), key=lambda r: r.get("date"))
    intervals = _latest_by_driver(data.get("intervals", []), key=lambda r: r.get("date"))
    stints = _latest_by_driver(data.get("stints", []), key=lambda r: r.get("stint_number"))
    laps = _latest_by_driver(data.get("laps", []), key=lambda r: r.get("lap_number"))
    pit_counts: dict[int, int] = {}
    for pit in data.get("pit", []):
        pit_counts[pit.get("driver_number")] = pit_counts.get(pit.get("driver_number"), 0) + 1

    drivers = []
    for number, position in sorted(positions.items(), key=lambda item: item[1].get("position") or 99):
        interval, stint = intervals.get(number, {}), stints.get(number)
        current_lap = laps.get(number, {}).get("lap_number")
        drivers.append({
            "driver_number": number,
            "position": position.get("position"),
            "gap_to_leader": interval.get("gap_to_leader"),
            "interval": interval.get("interval"),
            "compound": stint.get("compound") if stint else None,
            "tyre_age": current_tyre_age(stint, current_lap) if stint else None,
            "pit_stops": pit_counts.get(number, 0),
        })

    session_date = session.get("date_start") or ""
    try:
        started = datetime.fromisoformat(session_date.replace("Z", "+00:00"))
        is_live = timedelta(0) <= (now or datetime.now(timezone.utc)) - started < LIVE_WINDOW
    except ValueError:
        is_live = False
    return {
        "live": is_live,
        "session": {
            "name": session.get("session_name"),
            "circuit": session.get("circuit_short_name"),
            "country": session.get("country_name"),
            "date": session_date,
            "key": session.get("session_key"),
        },
        "drivers": drivers,
    }


def _started(session: dict, now: datetime) -> bool:
    try:
        return datetime.fromisoformat((session.get("date_start") or "").replace("Z", "+00:00")) <= now
    except ValueError:
        return False


def fetch_live_timing(client: OpenF1Client, now: datetime | None = None) -> dict:
    """Latest OpenF1 race session that has started (no cache: the data changes during a session).

    OpenF1 also lists scheduled future sessions, which have no timing data yet.
    """
    now = now or datetime.now(timezone.utc)
    sessions = [s for s in client.get("sessions", session_type="Race") if _started(s, now)]
    if not sessions:
        return {"live": False, "session": None, "drivers": []}
    session = max(sessions, key=lambda s: s.get("date_start") or "")
    data = {name: client.get(name, session_key=session["session_key"]) for name in ENDPOINTS}
    return summarize(session, data, now=now)

"""Convert OpenF1 race data into FastF1-style laps for ``build_pit_dataset``.

The pit model's features are computed by a single function from FastF1 lap
columns. Instead of re-implementing them for OpenF1, this module rebuilds
those columns from OpenF1 endpoints, so both sources go through the same
feature code. Known differences (documented in the parity report):

- ``Time`` is the lap end (``date_start + lap_duration``) measured from the
  session start; only differences between times are used by the features.
- ``LapTime`` is left empty on lap 1, as in FastF1 (standing start).
- Stints start on the out-lap, as in FastF1, even when OpenF1 starts them
  on the in-lap (seen in some sessions).
- ``FreshTyre`` is not published by OpenF1: approximated by
  ``tyre_age_at_start == 0``.
- ``TrackStatus`` is rebuilt from race control messages: "4" while a safety
  car is out (from SAFETY CAR DEPLOYED until the leader ends the lap flagged
  SAFETY CAR IN THIS LAP), "6" during a virtual safety car (from VIRTUAL
  SAFETY CAR DEPLOYED to VIRTUAL SAFETY CAR ENDING), "1" otherwise.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SC_CODE, VSC_CODE = "4", "6"


def _utc(values) -> pd.Series:
    return pd.to_datetime(pd.Series(values), utc=True, format="ISO8601", errors="coerce")


def _neutral_periods(race_control: pd.DataFrame, leader_lap_ends: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp, str]]:
    """(start, end, code) of safety car and virtual safety car periods."""
    if race_control.empty or "message" not in race_control:
        return []
    messages = race_control.assign(_date=_utc(race_control["date"]), _msg=race_control["message"].fillna("").str.upper())
    messages = messages.sort_values("_date")
    periods, sc_start, vsc_start = [], None, None
    for date, msg in zip(messages["_date"], messages["_msg"]):
        if "VIRTUAL SAFETY CAR DEPLOYED" in msg:
            vsc_start = date
        elif "VIRTUAL SAFETY CAR ENDING" in msg and vsc_start is not None:
            periods.append((vsc_start, date, VSC_CODE))
            vsc_start = None
        elif "SAFETY CAR DEPLOYED" in msg and sc_start is None:
            sc_start = date
        elif "SAFETY CAR IN THIS LAP" in msg and sc_start is not None:
            later = leader_lap_ends[leader_lap_ends > date]
            periods.append((sc_start, later.iloc[0] if len(later) else date, SC_CODE))
            sc_start = None
    return periods


def _normalized_stints(stints: pd.DataFrame, pit_keys: set, last_lap: int) -> list[dict]:
    """Stints with FastF1 boundaries: a new stint starts on the out-lap.

    OpenF1 usually starts a stint on the lap after the pit entry, but some
    sessions (e.g. 2024 Canada) start it on the in-lap itself. The in-lap is
    driven on the old tyres, so such a stint is moved one lap later and the
    previous stint extended to the in-lap. Open stints run to the last lap.
    """
    rows = sorted(stints.to_dict(orient="records"), key=lambda r: (r["driver_number"], r["stint_number"]))
    for i, stint in enumerate(rows):
        stint["lap_end"] = last_lap if pd.isna(stint.get("lap_end")) else stint["lap_end"]
        starts_on_in_lap = stint["stint_number"] > 1 and (stint["driver_number"], stint["lap_start"]) in pit_keys
        if starts_on_in_lap:
            stint["lap_start"] += 1
            previous = rows[i - 1] if i > 0 and rows[i - 1]["driver_number"] == stint["driver_number"] else None
            if previous is not None:
                previous["lap_end"] = max(previous["lap_end"], stint["lap_start"] - 1)
    return rows


def to_fastf1_laps(
    laps: pd.DataFrame,
    stints: pd.DataFrame,
    pits: pd.DataFrame,
    positions: pd.DataFrame,
    race_control: pd.DataFrame,
    drivers: pd.DataFrame,
    session_start: str,
) -> pd.DataFrame:
    """OpenF1 /laps, /stints, /pit, /position, /race_control, /drivers rows to FastF1 lap columns."""
    start = pd.Timestamp(session_start).tz_convert("UTC") if pd.Timestamp(session_start).tzinfo else pd.Timestamp(session_start, tz="UTC")
    codes = dict(zip(drivers["driver_number"], drivers["name_acronym"]))

    df = laps[["driver_number", "lap_number", "date_start", "lap_duration", "is_pit_out_lap"]].copy()
    df = df.sort_values(["driver_number", "lap_number"]).reset_index(drop=True)
    df["_start"] = _utc(df["date_start"])
    duration = pd.to_timedelta(pd.to_numeric(df["lap_duration"], errors="coerce"), unit="s")
    next_start = df.groupby("driver_number")["_start"].shift(-1)
    df["_end"] = (df["_start"] + duration).fillna(next_start)

    out = pd.DataFrame(
        {
            "Driver": df["driver_number"].map(codes),
            "LapNumber": df["lap_number"].astype(float),
            # FastF1 leaves LapTime empty on lap 1 (standing start); do the same.
            "LapTime": duration.where(df["lap_number"] > 1),
            "Time": df["_end"] - start,
        }
    )

    # Pit entries: OpenF1 /pit lap_number is the in-lap; pit exits are flagged on the out-lap.
    pit_keys = set(zip(pits.get("driver_number", []), pits.get("lap_number", [])))
    is_in = [(d, lap) in pit_keys for d, lap in zip(df["driver_number"], df["lap_number"])]
    out["PitInTime"] = out["Time"].where(is_in)
    out["PitOutTime"] = (df["_start"] - start).where(df["is_pit_out_lap"].fillna(False).astype(bool))

    # Tyres from the stint covering each lap.
    out["Compound"], out["TyreLife"], out["FreshTyre"], out["Stint"] = None, np.nan, None, np.nan
    for stint in _normalized_stints(stints, pit_keys, df["lap_number"].max()):
        mask = (df["driver_number"] == stint["driver_number"]) & df["lap_number"].between(stint["lap_start"], stint["lap_end"])
        age_at_start = None if pd.isna(stint.get("tyre_age_at_start")) else stint["tyre_age_at_start"]
        out.loc[mask, "Compound"] = str(stint.get("compound") or "UNKNOWN").upper()
        out.loc[mask, "Stint"] = float(stint["stint_number"])
        if age_at_start is not None:
            out.loc[mask, "TyreLife"] = age_at_start + df.loc[mask, "lap_number"] - stint["lap_start"] + 1
            out.loc[mask, "FreshTyre"] = age_at_start == 0

    # Position: last position event recorded before the end of the lap.
    out["Position"] = np.nan
    if not positions.empty:
        events = positions.assign(_date=_utc(positions["date"]))[["driver_number", "_date", "position"]].dropna()
        events = events.sort_values("_date")
        ends = df[["driver_number", "_end"]].reset_index().dropna(subset=["_end"]).sort_values("_end")
        merged = pd.merge_asof(ends, events, left_on="_end", right_on="_date", by="driver_number", direction="backward")
        out.loc[merged["index"], "Position"] = merged["position"].to_numpy(dtype=float)

    # Track status from safety car / VSC periods overlapping the lap.
    leader_lap_ends = df.groupby("lap_number")["_end"].min().sort_values()
    lap_start = df["_start"].fillna(df["_end"] - duration)
    status = pd.Series("1", index=df.index)
    for begin, end, code in _neutral_periods(race_control, leader_lap_ends):
        overlap = (lap_start < end) & (df["_end"] > begin)
        status[overlap] = status[overlap] + code
    out["TrackStatus"] = status
    return out


def to_fastf1_weather(weather: pd.DataFrame, session_start: str) -> pd.DataFrame:
    if weather.empty:
        return pd.DataFrame(columns=["Time", "TrackTemp", "Rainfall"])
    start = pd.Timestamp(session_start)
    start = start.tz_convert("UTC") if start.tzinfo else start.tz_localize("UTC")
    return pd.DataFrame(
        {
            "Time": _utc(weather["date"]) - start,
            "TrackTemp": pd.to_numeric(weather["track_temperature"], errors="coerce"),
            "Rainfall": pd.to_numeric(weather["rainfall"], errors="coerce").fillna(0) > 0,
        }
    )


OPENF1_ENDPOINTS = ("laps", "stints", "pit", "position", "race_control", "drivers", "weather")


def load_openf1_race(client, session_key: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """FastF1-style laps and weather for one OpenF1 race session."""
    session = client.get("sessions", session_key=session_key)[0]
    data = {name: client.frame(name, session_key=session_key) for name in OPENF1_ENDPOINTS}
    laps = to_fastf1_laps(
        data["laps"], data["stints"], data["pit"], data["position"], data["race_control"], data["drivers"], session["date_start"]
    )
    return laps, to_fastf1_weather(data["weather"], session["date_start"])

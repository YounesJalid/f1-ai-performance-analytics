"""Lap-level dataset for the "pit stop on the next lap" classifier.

One row = one driver at the end of lap n. The target is 1 when the driver
enters the pit lane at the end of lap n+1 (FastF1 ``PitInTime`` set on lap
n+1) and carries on racing afterwards.

Every feature only uses information available at the end of lap n, so the
model never sees the lap it is asked to predict. Columns starting with
``analysis_`` describe lap n+1 and are kept for error analysis only: they are
never used as model inputs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TARGET = "pit_next_lap"
GROUP = "race_id"

PIT_NEXT_LAP_FEATURES = [
    "tyre_age",
    "compound_soft",
    "compound_medium",
    "compound_hard",
    "compound_wet",
    "fresh_tyre",
    "stint",
    "used_two_dry_compounds",
    "lap_number",
    "laps_remaining",
    "race_progress",
    "position",
    "gap_ahead",
    "gap_behind",
    "lap_delta_stint_best",
    "lap_delta_prev3",
    "lap_delta_field",
    "neutralized",
    "track_temperature",
    "rainfall",
]

DRY_COMPOUNDS = {"SOFT", "MEDIUM", "HARD"}
WET_COMPOUNDS = {"INTERMEDIATE", "WET"}
# FastF1 TrackStatus codes: 4 = safety car, 6 = VSC deployed, 7 = VSC ending.
NEUTRALIZED_CODES = ("4", "6", "7")


def _seconds(series: pd.Series) -> pd.Series:
    if pd.api.types.is_timedelta64_dtype(series):
        return series.dt.total_seconds()
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float)
    return pd.to_timedelta(series, errors="coerce").dt.total_seconds()


def _is_neutralized(status: pd.Series) -> pd.Series:
    text = status.fillna("").astype(str)
    return text.apply(lambda value: any(code in value for code in NEUTRALIZED_CODES)).astype(int)


def _add_weather(df: pd.DataFrame, weather: pd.DataFrame | None) -> pd.DataFrame:
    if weather is None or weather.empty or "Time" not in weather.columns:
        df["track_temperature"] = np.nan
        df["rainfall"] = np.nan
        return df
    w = pd.DataFrame(
        {
            "_t": _seconds(weather["Time"]),
            "track_temperature": pd.to_numeric(weather.get("TrackTemp"), errors="coerce"),
            "rainfall": weather.get("Rainfall", pd.Series(False, index=weather.index)).astype(float),
        }
    ).dropna(subset=["_t"]).sort_values("_t")
    left = df.assign(_t=df["lap_end_s"]).reset_index()
    known = left.dropna(subset=["_t"]).sort_values("_t")
    # backward: last weather sample recorded before the end of lap n.
    merged = pd.merge_asof(known, w, on="_t", direction="backward")
    merged = merged.set_index("index")[["track_temperature", "rainfall"]]
    df = df.join(merged)
    return df


def build_pit_dataset(
    laps: pd.DataFrame,
    weather: pd.DataFrame | None = None,
    race_id: str = "race",
    total_laps: int | None = None,
) -> pd.DataFrame:
    """Build the next-lap pit dataset from raw FastF1 ``session.laps`` columns.

    Expected columns: Driver, LapNumber, LapTime, Time, PitInTime, PitOutTime,
    Compound, TyreLife, FreshTyre, Stint, Position, TrackStatus. The raw laps
    must not be outlier-filtered: in-laps and out-laps are needed for the target.
    """
    df = laps.copy()
    df = df.dropna(subset=["Driver", "LapNumber"])
    df["LapNumber"] = df["LapNumber"].astype(int)
    df = df.sort_values(["Driver", "LapNumber"]).reset_index(drop=True)
    total = int(total_laps or df["LapNumber"].max())

    df["lap_time_s"] = _seconds(df["LapTime"])
    df["lap_end_s"] = _seconds(df["Time"])
    df["is_pit_in"] = df["PitInTime"].notna().astype(int)
    df["is_pit_out"] = df["PitOutTime"].notna().astype(int)
    df["neutralized"] = _is_neutralized(df["TrackStatus"])

    by_driver = df.groupby("Driver", sort=False)

    # Target and lap n+1 information (target / analysis only).
    df["_next_lap"] = by_driver["LapNumber"].shift(-1)
    df["_next_pit_in"] = by_driver["is_pit_in"].shift(-1)
    df["_next_next_lap"] = by_driver["LapNumber"].shift(-2)
    df["analysis_next_lap_neutralized"] = by_driver["neutralized"].shift(-1)

    # Tyre and strategy state at the end of lap n.
    compound = df["Compound"].fillna("UNKNOWN").astype(str).str.upper()
    df["compound_soft"] = (compound == "SOFT").astype(int)
    df["compound_medium"] = (compound == "MEDIUM").astype(int)
    df["compound_hard"] = (compound == "HARD").astype(int)
    df["compound_wet"] = compound.isin(WET_COMPOUNDS).astype(int)
    df["tyre_age"] = pd.to_numeric(df["TyreLife"], errors="coerce")
    df["fresh_tyre"] = df["FreshTyre"].map({True: 1, False: 0, "True": 1, "False": 0})
    df["stint"] = pd.to_numeric(df["Stint"], errors="coerce")
    # Sporting rule: two different dry compounds must be used in a dry race.
    dry_seen = sum(
        df.groupby("Driver", sort=False)[name].cummax() for name in ("compound_soft", "compound_medium", "compound_hard")
    )
    df["used_two_dry_compounds"] = (dry_seen >= 2).astype(int)

    # Race context.
    df["lap_number"] = df["LapNumber"]
    df["laps_remaining"] = total - df["LapNumber"]
    df["race_progress"] = df["LapNumber"] / total
    df["position"] = pd.to_numeric(df["Position"], errors="coerce")

    # Gaps on the same lap count, ordered by the time each car finished lap n.
    ordered = df.sort_values(["LapNumber", "lap_end_s"])
    lap_groups = ordered.groupby("LapNumber", sort=False)["lap_end_s"]
    df["gap_ahead"] = (ordered["lap_end_s"] - lap_groups.shift(1)).reindex(df.index)
    df["gap_behind"] = (lap_groups.shift(-1) - ordered["lap_end_s"]).reindex(df.index)

    # Pace, computed on representative laps only (no in/out laps, no SC laps).
    clean = df["lap_time_s"].where((df["is_pit_in"] == 0) & (df["is_pit_out"] == 0) & (df["neutralized"] == 0))
    df["_clean_lap"] = clean
    stint_key = [df["Driver"], df["stint"]]
    stint_best = df.groupby(stint_key, sort=False)["_clean_lap"].cummin()
    df["lap_delta_stint_best"] = clean - stint_best
    prev3 = df.groupby("Driver", sort=False)["_clean_lap"].transform(lambda s: s.shift(1).rolling(3, min_periods=2).mean())
    df["lap_delta_prev3"] = clean - prev3
    field_median = df.groupby("LapNumber")["_clean_lap"].transform("median")
    df["lap_delta_field"] = clean - field_median

    df = _add_weather(df, weather)

    # Keep rows where lap n+1 exists and the driver is not already in the pits.
    valid = (df["_next_lap"] == df["LapNumber"] + 1) & (df["is_pit_in"] == 0)
    # A pit entry followed by no further lap is a retirement, not a pit stop.
    retirement = (df["_next_pit_in"] == 1) & df["_next_next_lap"].isna()
    df = df[valid & ~retirement].copy()
    df[TARGET] = df["_next_pit_in"].astype(int)
    df[GROUP] = race_id
    df["driver_code"] = df["Driver"]

    columns = [GROUP, "driver_code", *PIT_NEXT_LAP_FEATURES, "analysis_next_lap_neutralized", TARGET]
    return df[columns].reset_index(drop=True)


def features_from_payload(payload: dict) -> dict[str, float]:
    """Map an API request to the model features.

    Fields the request does not provide are left as NaN: the boosted model
    handles missing values natively, but predictions are less informed.
    """

    def num(key: str) -> float:
        value = payload.get(key)
        return float(value) if value is not None else np.nan

    compound = str(payload.get("tyre_compound") or payload.get("compound") or "UNKNOWN").upper()
    lap = num("current_lap")
    total = num("total_laps")
    return {
        "tyre_age": num("tyre_age"),
        "compound_soft": float(compound == "SOFT"),
        "compound_medium": float(compound == "MEDIUM"),
        "compound_hard": float(compound == "HARD"),
        "compound_wet": float(compound in WET_COMPOUNDS),
        "fresh_tyre": num("fresh_tyre"),
        "stint": num("stint"),
        "used_two_dry_compounds": num("used_two_dry_compounds"),
        "lap_number": lap,
        "laps_remaining": total - lap,
        "race_progress": lap / total if total and total > 0 else np.nan,
        "position": num("position"),
        "gap_ahead": num("gap_to_driver_ahead"),
        "gap_behind": num("gap_to_driver_behind"),
        "lap_delta_stint_best": num("lap_delta_stint_best"),
        "lap_delta_prev3": num("lap_time_delta"),
        "lap_delta_field": num("lap_delta_field"),
        "neutralized": float(bool(payload.get("safety_car", False))),
        "track_temperature": num("track_temperature"),
        "rainfall": float(bool(payload.get("rainfall", False))),
    }


def load_race_from_cache(year: int, round_number: int, cache_dir: str) -> tuple[pd.DataFrame, pd.DataFrame, int, str]:
    """Load raw race laps and weather from the local FastF1 cache (offline)."""
    import fastf1

    fastf1.Cache.enable_cache(cache_dir)
    fastf1.Cache.offline_mode(True)
    session = fastf1.get_session(year, round_number, "R")
    session.load(laps=True, telemetry=False, weather=True, messages=False)
    laps = pd.DataFrame(session.laps)
    total = int(laps["LapNumber"].max())
    return laps, session.weather_data, total, session.event["EventName"]

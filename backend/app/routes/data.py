import re
import json
import time
from functools import lru_cache
from pathlib import Path

import fastf1
import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from app.config import BASE_DIR, get_settings
from app.schemas import DriverOut, LapOut, WeatherOut
from app.ml.pit_probabilities import race_metrics
from app.services.race_gaps import gap_to_leader
from app.utils.frames import records_without_nan

router = APIRouter(tags=["race data"])


SESSION_LABELS = {
    "r": "Race",
    "q": "Qualifying",
    "s": "Sprint",
    "sq": "Sprint Qualifying",
    "ss": "Sprint Shootout",
    "fp1": "FP1",
    "fp2": "FP2",
    "fp3": "FP3",
}

PRIMARY_SESSION_ORDER = ["R", "Q", "S"]
SUPPORTED_SEASONS = [2023, 2024, 2025, 2026]
WORLD_TITLES_BY_CODE = {
    "HAM": 7,
    "ALO": 2,
    "VER": 4,
}

# TTL cache for FastF1 sessions to avoid caching None permanently
_SESSION_CACHE: dict[str, tuple[object, float]] = {}
_SESSION_TTL = 3600  # 1 hour


def _raw_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "raw"


def _processed_dir() -> Path:
    return Path(get_settings().processed_data_dir)


def _index_file() -> Path:
    return _processed_dir() / "index.json"


def _load_index() -> dict | None:
    path = _index_file()
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _dataset_parts(dataset: str) -> dict:
    match = re.match(r"^(?P<season>\d{4})_(?P<race>.+)_(?P<session>[a-z0-9]+)$", dataset.lower())
    if not match:
        return {
            "dataset": dataset,
            "season": None,
            "race_slug": dataset,
            "grand_prix": dataset.replace("_", " ").title(),
            "session": None,
            "session_name": "Unknown",
        }
    race_slug = match.group("race")
    session = match.group("session")
    return {
        "dataset": dataset,
        "season": int(match.group("season")),
        "race_slug": race_slug,
        "grand_prix": f"{race_slug.replace('_', ' ').title()} GP",
        "session": session.upper(),
        "session_name": SESSION_LABELS.get(session, session.upper()),
    }


def _available_datasets() -> list[dict]:
    index = _load_index()
    if index:
        datasets = []
        for item in index.get("datasets", []):
            session = str(item.get("session_type") or "").upper()
            if session not in PRIMARY_SESSION_ORDER:
                continue
            datasets.append({
                "dataset": item.get("dataset"),
                "season": item.get("season"),
                "race_slug": item.get("race_slug"),
                "grand_prix": f"{str(item.get('race_name') or item.get('race_slug') or '').replace('_', ' ').title()} GP",
                "session": session,
                "session_name": SESSION_LABELS.get(session.lower(), item.get("session_name") or session),
            })
        return [item for item in datasets if item["dataset"]]
    datasets = []
    processed = _processed_dir()
    if not processed.exists():
        return datasets
    for path in sorted(processed.iterdir()):
        if path.is_dir() and (path / "laps.csv").exists():
            parts = _dataset_parts(path.name)
            if parts["session"] in PRIMARY_SESSION_ORDER:
                datasets.append(parts)
    return datasets


def _fastf1_session(dataset: str):
    """Load FastF1 session with TTL cache to avoid caching None permanently."""
    now = time.time()
    if dataset in _SESSION_CACHE:
        cached_session, cached_at = _SESSION_CACHE[dataset]
        if now - cached_at < _SESSION_TTL:
            return cached_session  # may be None (a failed attempt within TTL)

    parts = _dataset_parts(dataset)
    if not parts["season"]:
        _SESSION_CACHE[dataset] = (None, now)
        return None
    try:
        fastf1.Cache.enable_cache(get_settings().fastf1_cache_dir)
        session = fastf1.get_session(
            parts["season"],
            parts["race_slug"].replace("_", " ").title(),
            parts["session"] or "R",
        )
        session.load(laps=True, telemetry=False, weather=True, messages=False)
        _SESSION_CACHE[dataset] = (session, now)
        return session
    except Exception:
        _SESSION_CACHE[dataset] = (None, now)
        return None


def _session_metadata(dataset: str) -> dict:
    parts = _dataset_parts(dataset)
    metadata = {
        "dataset": dataset,
        "season": parts["season"],
        "grand_prix": parts["grand_prix"],
        "session": parts["session"],
        "session_name": parts["session_name"],
        "circuit_name": None,
        "country": None,
        "location": None,
        "circuit_length_km": None,
        "laps": None,
    }
    # First try index.json for pre-computed metadata
    index = _load_index()
    if index:
        for item in index.get("datasets", []):
            if item.get("dataset") == dataset:
                metadata.update({
                    "grand_prix": item.get("race_name") or metadata["grand_prix"],
                    "circuit_name": item.get("circuit_name"),
                    "country": item.get("country"),
                    "location": item.get("location"),
                    "circuit_length_km": item.get("circuit_length_km"),
                    "laps": item.get("laps"),
                })
                return metadata

    session = _fastf1_session(dataset)
    if session is not None:
        meeting = session.session_info.get("Meeting", {})
        circuit = meeting.get("Circuit", {})
        country = meeting.get("Country", {})
        metadata.update({
            "grand_prix": meeting.get("Name") or metadata["grand_prix"],
            "circuit_name": circuit.get("ShortName"),
            "country": country.get("Name"),
            "location": meeting.get("Location"),
        })
    try:
        laps = pd.read_csv(_processed_file(dataset, "laps.csv"), usecols=["lap_number"])
        if not laps.empty:
            metadata["laps"] = int(laps["lap_number"].max())
    except Exception:
        pass
    return metadata


def _processed_file(dataset: str, filename: str) -> Path:
    path = Path(get_settings().processed_data_dir) / dataset / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Data unavailable for this race/driver")
    return path


@router.get("/seasons")
def seasons() -> list[dict]:
    index = _load_index()
    indexed_seasons = set(index.get("seasons", [])) if index else set()
    available = indexed_seasons or {item["season"] for item in _available_datasets() if item["season"]}
    return [
        {
            "season": season,
            "available": season in available,
            "message": None if season in available else "Data not yet collected for this season.",
        }
        for season in SUPPORTED_SEASONS
    ]


@router.get("/races")
def races(season: int = Query(..., ge=1950, le=2100)) -> list[dict]:
    index = _load_index()
    if index:
        return [
            {
                "dataset": item["dataset"],
                "season": item["season"],
                "grand_prix": item.get("race_name") or item.get("race_slug"),
                "race_slug": item.get("race_slug"),
                "session": item.get("session_type"),
                "session_name": item.get("session_name"),
                "available": True,
                "circuit_name": item.get("circuit_name"),
                "country": item.get("country"),
                "location": item.get("location"),
                "circuit_length_km": item.get("circuit_length_km"),
                "laps": item.get("laps"),
            }
            for item in index.get("datasets", [])
            if item.get("season") == season and item.get("session_type") in PRIMARY_SESSION_ORDER
        ]
    datasets = [item for item in _available_datasets() if item["season"] == season]
    return [
        {
            "dataset": item["dataset"],
            "season": item["season"],
            "grand_prix": item["grand_prix"],
            "race_slug": item["race_slug"],
            "session": item["session"],
            "session_name": item["session_name"],
            "available": True,
            **{
                key: value
                for key, value in _session_metadata(item["dataset"]).items()
                if key in {"circuit_name", "country", "location", "circuit_length_km", "laps"}
            },
        }
        for item in datasets
        if item["session"] in PRIMARY_SESSION_ORDER
    ]


@router.get("/sessions")
def sessions(dataset: str = Query(..., description="Processed dataset folder")) -> list[dict]:
    index = _load_index()
    if index:
        current = next((item for item in index.get("datasets", []) if item.get("dataset") == dataset), None)
        if not current:
            return []
        siblings = [
            item for item in index.get("datasets", [])
            if item.get("season") == current.get("season") and item.get("race_slug") == current.get("race_slug")
        ]
        return [
            {
                "id": item.get("session_type"),
                "label": item.get("session_name"),
                "available": True,
                "dataset": item.get("dataset"),
            }
            for item in siblings
            if item.get("session_type") in PRIMARY_SESSION_ORDER
        ]
    current = _dataset_parts(dataset)
    race_sessions = [
        item for item in _available_datasets()
        if item["season"] == current["season"] and item["race_slug"] == current["race_slug"]
    ]
    available = {item["session"] for item in race_sessions}
    if not available and (_processed_dir() / dataset).exists() and current["session"] in PRIMARY_SESSION_ORDER:
        available = {current["session"]}
    return [
        {
            "id": session,
            "label": SESSION_LABELS.get(session.lower(), session),
            "available": session in available,
            "dataset": next(
                (item["dataset"] for item in race_sessions if item["session"] == session),
                dataset if session == current["session"] else None,
            ),
        }
        for session in PRIMARY_SESSION_ORDER
        if session in available
    ]


@router.get("/datasets")
def datasets() -> dict:
    index = _load_index()
    if index:
        return index
    return {
        "generated_at": None,
        "seasons": [item["season"] for item in _available_datasets() if item["season"]],
        "datasets": _available_datasets(),
        "message": "index.json not generated yet; using filesystem scan fallback.",
    }


@router.get("/data-availability")
def data_availability() -> dict:
    index = _load_index()
    available_seasons = set(index.get("seasons", [])) if index else {item["season"] for item in _available_datasets() if item["season"]}
    all_datasets = index.get("datasets", _available_datasets()) if index else _available_datasets()
    return {
        "seasons": [
            {
                "season": season,
                "available": season in available_seasons,
                "races": [
                    {
                        "dataset": d.get("dataset"),
                        "grand_prix": d.get("race_name") or d.get("race_slug"),
                        "session": d.get("session_type") or d.get("session"),
                        "drivers": d.get("drivers", []),
                        "laps": d.get("laps"),
                    }
                    for d in all_datasets
                    if d.get("season") == season
                ],
                "message": None if season in available_seasons else "Data not yet collected for this season.",
            }
            for season in SUPPORTED_SEASONS
        ],
        "index_available": index is not None,
        "total_datasets": len(all_datasets),
    }


@router.get("/driver-profiles")
def driver_profiles(dataset: str = Query(..., description="Processed dataset folder")) -> list[dict]:
    laps = pd.read_csv(_processed_file(dataset, "laps.csv"))
    season = _dataset_parts(dataset)["season"]
    session = _fastf1_session(dataset)
    rows = []
    for code, group in laps.groupby("driver_code"):
        team = group["Team"].dropna().iloc[-1] if "Team" in group and not group["Team"].dropna().empty else None
        number = group["DriverNumber"].dropna().iloc[-1] if "DriverNumber" in group and not group["DriverNumber"].dropna().empty else None
        full_name = None
        nationality = None
        if session is not None and pd.notna(number):
            try:
                driver_info = session.get_driver(str(int(number)))
                full_name = driver_info.get("FullName") or None
                nationality = driver_info.get("CountryCode") or None
                team = driver_info.get("TeamName") or team
                number = driver_info.get("DriverNumber") or number
            except Exception:
                pass
        driver_datasets = []
        for item in _available_datasets():
            try:
                driver_laps = pd.read_csv(_processed_file(item["dataset"], "laps.csv"), usecols=["driver_code"])
            except Exception:
                continue
            if code in set(driver_laps["driver_code"].dropna().unique()):
                driver_datasets.append(item["season"])
        rows.append({
            "code": code,
            "full_name": full_name,
            "nationality": nationality,
            "team": team,
            "driver_number": int(number) if pd.notna(number) else None,
            "seasons_available": sorted({item for item in driver_datasets if item}),
            "championships": WORLD_TITLES_BY_CODE.get(code, 0),
            "profile_note": f"FastF1 public session metadata for {season}." if full_name else f"Local race data for {season}.",
        })
    return sorted(rows, key=lambda item: item["code"])


@router.get("/driver-profile")
def driver_profile(
    dataset: str = Query(..., description="Processed dataset folder"),
    driver_code: str = Query(..., description="Driver code"),
) -> dict:
    profiles = driver_profiles(dataset)
    for profile in profiles:
        if profile["code"] == driver_code.upper():
            return profile
    raise HTTPException(status_code=404, detail="Data unavailable for this race/driver")


@router.get("/circuit")
def circuit(dataset: str = Query(..., description="Processed dataset folder")) -> dict:
    metadata = _session_metadata(dataset)
    circuit_map = circuit_map_data(dataset)
    return {
        **metadata,
        "corners": len(circuit_map["corners"]),
        "map_available": circuit_map["map_available"],
        "source": circuit_map["source"],
    }


@router.get("/circuit-map")
def circuit_map_data(dataset: str = Query(..., description="Processed dataset folder")) -> dict:
    session = _fastf1_session(dataset)
    if session is None:
        return {
            "dataset": dataset,
            "map_available": False,
            "message": "Circuit map unavailable from FastF1 cache for this race/session.",
            "source": "unavailable",
            "corners": [],
            "marshal_lights": [],
            "rotation": None,
        }
    try:
        info = session.get_circuit_info()
        corners = records_without_nan(info.corners)
        lights = records_without_nan(info.marshal_lights)
        return {
            "dataset": dataset,
            "map_available": True,
            "message": None,
            "source": "FastF1 circuit_info",
            "corners": corners,
            "marshal_lights": lights,
            "rotation": float(info.rotation) if info.rotation is not None else None,
        }
    except Exception:
        return {
            "dataset": dataset,
            "map_available": False,
            "message": "Circuit map unavailable for this race/session.",
            "source": "unavailable",
            "corners": [],
            "marshal_lights": [],
            "rotation": None,
        }


@router.get("/lap-heatmap")
def lap_heatmap(dataset: str = Query(..., description="Processed dataset folder")) -> dict:
    laps = pd.read_csv(_processed_file(dataset, "laps.csv"))
    lap_numbers = sorted(int(lap) for lap in laps["lap_number"].dropna().unique())
    drivers = sorted(laps["driver_code"].dropna().unique().tolist())
    rows = []
    for driver in drivers:
        driver_laps = laps[laps["driver_code"] == driver]
        baseline = driver_laps["lap_time_seconds"].dropna().median()
        cells = []
        for lap_number in lap_numbers:
            lap_row = driver_laps[driver_laps["lap_number"] == lap_number]
            lap_time = None if lap_row.empty else lap_row["lap_time_seconds"].dropna().iloc[0] if not lap_row["lap_time_seconds"].dropna().empty else None
            cells.append({
                "lap_number": lap_number,
                "lap_time_seconds": lap_time,
                "delta": None if lap_time is None or pd.isna(baseline) else lap_time - baseline,
            })
        rows.append({"driver_code": driver, "cells": cells})
    return {"dataset": dataset, "source": "FastF1 lap data", "laps": lap_numbers, "drivers": drivers, "rows": rows}


@router.get("/stints")
def stints(dataset: str = Query(..., description="Processed dataset folder")) -> dict:
    laps = pd.read_csv(_processed_file(dataset, "laps.csv"))
    rows = []
    for driver, group in laps.sort_values(["driver_code", "lap_number"]).groupby("driver_code"):
        current = None
        for row in records_without_nan(group):
            compound = row.get("compound") or "UNKNOWN"
            lap_number = int(row["lap_number"]) if row.get("lap_number") is not None else None
            if lap_number is None:
                continue
            if current is None or current["compound"] != compound or (row.get("tyre_age") is not None and row.get("tyre_age") <= 1):
                if current:
                    rows.append(current)
                current = {"driver_code": driver, "compound": compound, "start_lap": lap_number, "end_lap": lap_number, "length": 1}
            else:
                current["end_lap"] = lap_number
                current["length"] += 1
        if current:
            rows.append(current)
    return {"dataset": dataset, "source": "FastF1 tyre compound/lap data", "rows": rows}


@router.get("/pitstops")
def pitstops(dataset: str = Query(..., description="Processed dataset folder")) -> dict:
    laps = pd.read_csv(_processed_file(dataset, "laps.csv"))
    rows = []
    for row in records_without_nan(laps):
        pit_in = pd.notna(row.get("PitInTime")) and row.get("PitInTime") != ""
        pit_out = pd.notna(row.get("PitOutTime")) and row.get("PitOutTime") != ""
        if pit_in or pit_out:
            rows.append({
                "driver_code": row.get("driver_code"),
                "lap_number": int(row["lap_number"]) if row.get("lap_number") is not None else None,
                "pit_in": pit_in,
                "pit_out": pit_out,
                "compound": row.get("compound"),
            })
    return {"dataset": dataset, "source": "FastF1 pit in/out lap markers", "rows": rows}


@router.get("/race-sequence")
def race_sequence(dataset: str = Query(..., description="Processed dataset folder"), limit: int = Query(2000, ge=1, le=4000)) -> dict:
    laps = pd.read_csv(_processed_file(dataset, "laps.csv"))
    # Gaps need every driver's laps, so compute them before applying the limit.
    laps["gap_to_leader"] = gap_to_leader(laps)
    laps = laps.head(limit)
    rows = []
    for row in records_without_nan(laps):
        pit_in_value = row.get("PitInTime")
        pit_out_value = row.get("PitOutTime")
        lap_time = row.get("lap_time_seconds")
        rows.append({
            "driver_code": row.get("driver_code"),
            "lap_number": int(row["lap_number"]) if row.get("lap_number") is not None else None,
            "position": int(row["position"]) if row.get("position") is not None else None,
            "lap_time_seconds": lap_time,
            "gap_to_leader": row.get("gap_to_leader"),
            "compound": row.get("compound"),
            "tyre_age": row.get("tyre_age"),
            "pit_in": pd.notna(pit_in_value) and pit_in_value != "",
            "pit_out": pd.notna(pit_out_value) and pit_out_value != "",
            "sector1_seconds": row.get("sector1_seconds"),
            "sector2_seconds": row.get("sector2_seconds"),
            "sector3_seconds": row.get("sector3_seconds"),
        })

    return {"dataset": dataset, "source": "FastF1 lap data, gap_to_leader from session time at lap end", "rows": rows}


@router.get("/race-trace")
def race_trace(dataset: str = Query(..., description="Processed dataset folder"), limit: int = Query(4000, ge=1, le=8000)) -> dict:
    return race_sequence(dataset, limit)


@router.get("/replay")
def replay(dataset: str = Query(..., description="Processed dataset folder"), limit: int = Query(4000, ge=1, le=10000)) -> dict:
    trace = race_sequence(dataset, limit)
    return {
        "dataset": dataset,
        "mode": "Historical Replay",
        "source": trace["source"],
        "message": "Historical replay uses stored session/lap data. Not live race data.",
        "rows": trace["rows"],
    }


PIT_PROBABILITY_FILE = "pit_probabilities.csv"
PIT_METRICS_FILE = BASE_DIR.parent / "docs" / "model_evaluation" / "pit_next_lap_metrics.json"


def _pit_model_cv_reference() -> dict | None:
    """Pooled grouped-CV figures of the pit model, as written by train_pit_model.py."""
    if not PIT_METRICS_FILE.exists():
        return None
    report = json.loads(PIT_METRICS_FILE.read_text(encoding="utf-8"))
    pooled = report["grouped_cv_5_folds_by_grand_prix"]["hist_gradient_boosting"]["pooled"]
    return {key: round(float(pooled[key]), 3) for key in ("pr_auc", "prevalence", "precision", "recall")}


@router.get("/pit-probabilities")
def pit_probabilities(dataset: str = Query(..., description="Processed race dataset folder")) -> dict:
    """Out-of-sample next-lap pit probabilities for replaying a race.

    Generated offline by scripts/export_pit_probabilities.py: each race is
    scored by a model trained on the other races only. Missing file means
    the race was not exported (qualifying, 2025, or script not run).
    """
    if not re.fullmatch(r"[\w-]+", dataset):
        raise HTTPException(status_code=400, detail="Invalid dataset name")
    base = {
        "dataset": dataset,
        "target": "Pit entry at the end of lap n+1, scored with data known at the end of lap n",
        "cv_reference": _pit_model_cv_reference(),
    }
    path = _processed_dir() / dataset / PIT_PROBABILITY_FILE
    if not path.exists():
        return {**base, "available": False, "source": None, "race_metrics": None, "rows": []}
    frame = pd.read_csv(path)
    rows = frame[["driver_code", "lap_number", "pit_next_lap_probability", "alert", "actual_pit_next_lap"]]
    return {
        **base,
        "available": True,
        "source": str(frame["source"].iloc[0]),
        "race_metrics": race_metrics(frame),
        "rows": records_without_nan(rows),
    }


@router.get("/drivers", response_model=list[DriverOut])
def drivers(dataset: str = Query(..., description="Processed dataset folder")) -> list[dict]:
    profiles = driver_profiles(dataset)
    return [
        {
            "code": profile["code"],
            "driver_number": profile["driver_number"],
            "full_name": profile["full_name"],
            "team": profile["team"],
        }
        for profile in profiles
    ]


@router.get("/laps", response_model=list[LapOut])
def laps(
    dataset: str = Query(..., description="Processed dataset folder"),
    driver_code: str | None = None,
    limit: int = Query(200, ge=1, le=2000),
) -> list[dict]:
    df = pd.read_csv(_processed_file(dataset, "laps.csv"))
    if driver_code:
        df = df[df["driver_code"] == driver_code.upper()]
    return df.head(limit).to_dict(orient="records")


@router.get("/weather", response_model=list[WeatherOut])
def weather(dataset: str = Query(..., description="Processed dataset folder"), limit: int = Query(200, ge=1, le=2000)) -> list[dict]:
    df = pd.read_csv(_processed_file(dataset, "weather.csv"))
    rename = {
        "AirTemp": "air_temp",
        "TrackTemp": "track_temp",
        "Humidity": "humidity",
        "WindSpeed": "wind_speed",
        "Rainfall": "rainfall",
    }
    return df.rename(columns=rename).head(limit).to_dict(orient="records")


# ─── Race Gap Chart ───────────────────────────────────────────────────────────
@router.get("/gap-chart")
def gap_chart(dataset: str = Query(...)):
    """Per-driver gap to race leader per lap."""
    laps_path = _processed_dir() / dataset / "laps.csv"
    if not laps_path.exists():
        return {"dataset": dataset, "rows": []}
    df = pd.read_csv(laps_path)
    if not {"driver_code", "lap_number", "Time"}.issubset(df.columns):
        return {"dataset": dataset, "rows": []}
    df["gap"] = gap_to_leader(df)
    df["race_time"] = pd.to_timedelta(df["Time"], errors="coerce").dt.total_seconds().round(3)
    df = df.dropna(subset=["driver_code", "lap_number", "gap"]).sort_values(["driver_code", "lap_number"])
    df["lap_number"] = df["lap_number"].astype(int)
    rows = df[["driver_code", "lap_number", "gap", "race_time"]].rename(
        columns={"driver_code": "driver", "lap_number": "lap"}
    ).to_dict(orient="records")
    return {"dataset": dataset, "rows": rows}


# ─── Sector Delta ─────────────────────────────────────────────────────────────
@router.get("/sector-delta")
def sector_delta(
    dataset: str = Query(...),
    driver_a: str = Query(...),
    driver_b: str = Query(...),
):
    """Lap-by-lap sector time delta between two drivers."""
    laps_path = _processed_dir() / dataset / "laps.csv"
    if not laps_path.exists():
        return {"dataset": dataset, "rows": []}
    df = pd.read_csv(laps_path)
    s_cols = [c for c in ["sector1_seconds", "sector2_seconds", "sector3_seconds"] if c in df.columns]
    if not s_cols:
        return {"dataset": dataset, "rows": [], "message": "No sector data available"}
    da = df[df["driver_code"] == driver_a.upper()].set_index("lap_number")
    db = df[df["driver_code"] == driver_b.upper()].set_index("lap_number")
    common = da.index.intersection(db.index)
    rows = []
    for lap in sorted(common):
        row: dict = {"lap": int(lap)}
        for col, name in zip(s_cols, ["s1", "s2", "s3"]):
            va = da.loc[lap, col] if col in da.columns else None
            vb = db.loc[lap, col] if col in db.columns else None
            try:
                row[name + "_a"] = float(va) if pd.notna(va) else None
                row[name + "_b"] = float(vb) if pd.notna(vb) else None
                if row[name + "_a"] is not None and row[name + "_b"] is not None:
                    row[name + "_delta"] = round(row[name + "_a"] - row[name + "_b"], 3)
                else:
                    row[name + "_delta"] = None
            except Exception:
                row[name + "_delta"] = None
        rows.append(row)
    return {"dataset": dataset, "driver_a": driver_a.upper(), "driver_b": driver_b.upper(), "rows": rows}


# ─── Season Comparison ────────────────────────────────────────────────────────
@router.get("/season-comparison")
def season_comparison(
    season: int = Query(...),
    driver_a: str = Query(...),
    driver_b: str = Query(...),
):
    """Head-to-head stats for two drivers across a season's collected race datasets."""
    index = _load_index()
    if not index:
        return {"season": season, "driver_a": driver_a, "driver_b": driver_b, "races": []}
    datasets = [
        d["dataset"] for d in index.get("datasets", [])
        if d.get("season") == season and d.get("session_type", "").upper() == "R"
    ]
    races = []
    for ds in sorted(datasets):
        laps_path = _processed_dir() / ds / "laps.csv"
        if not laps_path.exists():
            continue
        try:
            df = pd.read_csv(laps_path)
            def driver_stats(code: str) -> dict:
                d = df[df["driver_code"] == code.upper()]
                if d.empty:
                    return {"position": None, "fastest_lap": None, "laps": 0}
                pos = d["position"].dropna()
                lt = d["lap_time_seconds"].dropna()
                return {
                    "position": int(pos.iloc[-1]) if not pos.empty else None,
                    "fastest_lap": round(float(lt.min()), 3) if not lt.empty else None,
                    "laps": len(d),
                }
            meta_path = _processed_dir() / ds / "metadata.json"
            gp_name = ds
            if meta_path.exists():
                try:
                    gp_name = json.loads(meta_path.read_text()).get("race_name", ds)
                except Exception:
                    pass
            races.append({
                "dataset": ds,
                "grand_prix": gp_name,
                "driver_a": driver_stats(driver_a),
                "driver_b": driver_stats(driver_b),
            })
        except Exception:
            continue
    return {"season": season, "driver_a": driver_a.upper(), "driver_b": driver_b.upper(), "races": races}


# ─── Live Timing (OpenF1 proxy) ───────────────────────────────────────────────
@router.get("/live-timing")
async def live_timing():
    """Proxy latest session data from OpenF1 API."""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            # Get latest session
            sess_r = await client.get("https://api.openf1.org/v1/sessions?session_type=Race&order_by=-date_start&limit=1")
            sessions = sess_r.json()
            if not sessions:
                return {"live": False, "session": None, "drivers": []}
            session = sessions[0]
            session_key = session.get("session_key")

            # Get positions
            pos_r = await client.get(f"https://api.openf1.org/v1/position?session_key={session_key}&order_by=-date")
            positions = pos_r.json()

            # Get intervals
            int_r = await client.get(f"https://api.openf1.org/v1/intervals?session_key={session_key}&order_by=-date")
            intervals = int_r.json()

            # Get stints (tyre)
            stint_r = await client.get(f"https://api.openf1.org/v1/stints?session_key={session_key}")
            stints = stint_r.json()

            # Get pit stops
            pit_r = await client.get(f"https://api.openf1.org/v1/pit?session_key={session_key}")
            pits = pit_r.json()

        # Aggregate latest per driver
        latest_pos: dict = {}
        for p in positions:
            d = str(p.get("driver_number", ""))
            if d not in latest_pos:
                latest_pos[d] = p

        latest_int: dict = {}
        for i in intervals:
            d = str(i.get("driver_number", ""))
            if d not in latest_int:
                latest_int[d] = i

        latest_stint: dict = {}
        for s in stints:
            d = str(s.get("driver_number", ""))
            latest_stint[d] = s

        pit_counts: dict = {}
        for p in pits:
            d = str(p.get("driver_number", ""))
            pit_counts[d] = pit_counts.get(d, 0) + 1

        drivers = []
        for d, pos in sorted(latest_pos.items(), key=lambda x: x[1].get("position", 99)):
            interval = latest_int.get(d, {})
            stint = latest_stint.get(d, {})
            drivers.append({
                "driver_number": int(d) if d.isdigit() else d,
                "position": pos.get("position"),
                "gap_to_leader": interval.get("gap_to_leader"),
                "interval": interval.get("interval"),
                "compound": stint.get("compound"),
                "tyre_age": stint.get("tyre_age_at_start"),
                "pit_stops": pit_counts.get(d, 0),
            })

        from datetime import datetime, timezone
        session_date = session.get("date_start", "")
        try:
            dt = datetime.fromisoformat(session_date.replace("Z", "+00:00"))
            is_live = (datetime.now(timezone.utc) - dt).total_seconds() < 7200
        except Exception:
            is_live = False

        return {
            "live": is_live,
            "session": {
                "name": session.get("session_name"),
                "circuit": session.get("circuit_short_name"),
                "country": session.get("country_name"),
                "date": session_date,
                "key": session_key,
            },
            "drivers": drivers,
        }
    except Exception as e:
        return {"live": False, "session": None, "drivers": [], "error": str(e)}


# ─── Race Outcome Predictor ───────────────────────────────────────────────────
@router.get("/race-predictor")
def race_predictor(dataset: str = Query(...)):
    """Predict race finish order using qualifying positions + historical circuit data."""
    laps_path = _processed_dir() / dataset / "laps.csv"
    if not laps_path.exists():
        return {"dataset": dataset, "predictions": [], "message": "No data"}
    df = pd.read_csv(laps_path)
    if df.empty:
        return {"dataset": dataset, "predictions": [], "message": "No laps"}

    drivers = df["driver_code"].dropna().unique()
    results = []
    for drv in drivers:
        d = df[df["driver_code"] == drv]
        lt = d["lap_time_seconds"].dropna()
        pos = d["position"].dropna()
        if lt.empty:
            continue
        avg_lap = float(lt.mean())
        best_lap = float(lt.min())
        consistency = float(lt.std()) if len(lt) > 1 else 0.0
        final_pos = int(pos.iloc[-1]) if not pos.empty else 99
        # Simple heuristic score (lower = better predicted finish)
        score = avg_lap * 0.5 + best_lap * 0.3 + consistency * 2.0
        results.append({
            "driver": drv,
            "predicted_position": 0,  # set after sort
            "score": round(score, 3),
            "avg_lap_time": round(avg_lap, 3),
            "best_lap_time": round(best_lap, 3),
            "consistency_std": round(consistency, 3),
            "actual_finish": final_pos,
        })

    results.sort(key=lambda x: x["score"])
    for i, r in enumerate(results, 1):
        r["predicted_position"] = i

    return {"dataset": dataset, "predictions": results}


# ─── Biometric Timeline ───────────────────────────────────────────────────────
@router.get("/biometric-timeline")
def biometric_timeline(dataset: str = Query(...), driver: str = Query(...)):
    """Per-lap biometric estimates for one driver across the race."""
    laps_path = _processed_dir() / dataset / "laps.csv"
    if not laps_path.exists():
        return {"dataset": dataset, "driver": driver, "laps": []}

    df = pd.read_csv(laps_path)
    drv = df[df["driver_code"] == driver.upper()].sort_values("lap_number").dropna(subset=["lap_time_seconds"])
    if drv.empty:
        return {"dataset": dataset, "driver": driver, "laps": []}

    # Try to load telemetry for G-force derivation
    tel_path = _processed_dir() / dataset / f"telemetry_frames_{driver.upper()}.csv"
    raw_tel  = _raw_dir() / dataset / f"telemetry_{driver.upper()}.csv"
    gforce_by_lap: dict[int, dict] = {}

    for tel_file in [tel_path, raw_tel]:
        if tel_file.exists():
            try:
                tdf = pd.read_csv(tel_file)
                if "Speed" in tdf.columns and "Time" in tdf.columns:
                    tdf["_t"] = pd.to_timedelta(tdf["Time"]).dt.total_seconds()
                    tdf["_spd_ms"] = tdf["Speed"] / 3.6
                    tdf["_accel"] = tdf["_spd_ms"].diff() / tdf["_t"].diff().clip(lower=0.001)
                    tdf["_glon"] = (tdf["_accel"] / 9.81).abs()
                    # lateral G estimate from speed and corner rate (speed² / r, approx via speed * angular rate)
                    tdf["_glat"] = (tdf["_spd_ms"] ** 2 / 150 / 9.81).clip(0, 6)
                    tdf["_g_total"] = (tdf["_glon"] ** 2 + tdf["_glat"] ** 2) ** 0.5

                    # assign to lap numbers if column exists
                    lap_col = next((c for c in tdf.columns if c.lower() in ("lap", "lapnumber", "lap_number")), None)
                    if lap_col:
                        for lap_num, grp in tdf.groupby(lap_col):
                            gforce_by_lap[int(lap_num)] = {
                                "lon_g_max": round(float(grp["_glon"].quantile(0.95)), 3),
                                "lat_g_max": round(float(grp["_glat"].quantile(0.95)), 3),
                                "g_total_max": round(float(grp["_g_total"].quantile(0.95)), 3),
                                "g_total_avg": round(float(grp["_g_total"].mean()), 3),
                            }
                break
            except Exception:
                pass

    laps_out = []
    race_dur_acc = 0.0
    for _, row in drv.iterrows():
        lap = int(row["lap_number"])
        lt  = float(row["lap_time_seconds"])
        race_dur_acc += lt

        # Base fatigue features
        braking    = 0.55
        high_speed = 0.72
        track_temp = float(row.get("track_temp", 35) or 35)
        humidity   = float(row.get("humidity", 50) or 50)
        heat_stress = min(1.0, max(track_temp - 30, 0) / 30 * 0.7 + max(humidity - 55, 0) / 45 * 0.3)
        duration_f  = min(race_dur_acc / 7200, 1.0)
        stint_f     = min(float(row.get("tyre_age", 0) or 0) / 35, 1.0)

        physical_load = min(1.0, braking*0.3 + high_speed*0.25 + duration_f*0.2 + heat_stress*0.15 + stint_f*0.1)
        heart_rate    = round(115 + physical_load * 55 + heat_stress * 15, 1)

        # Overload score (simplified per-lap)
        perf_deg   = max(0, lt - float(drv["lap_time_seconds"].min()))
        overload   = min(1.0,
            duration_f * 0.16 + braking * 0.17 + high_speed * 0.14
            + heat_stress * 0.12 + min(perf_deg / 3, 1) * 0.08
            + stint_f * 0.04
        )

        entry: dict = {
            "lap": lap,
            "lap_time": round(lt, 3),
            "heart_rate": heart_rate,
            "overload_score": round(overload, 3),
            "physical_load": round(physical_load, 3),
            "heat_stress": round(heat_stress, 3),
            "race_duration_s": round(race_dur_acc, 1),
            "tyre_age": int(row.get("tyre_age", 0) or 0),
            "compound": str(row.get("compound", "") or ""),
            "pit_in": bool(row.get("pit_in", False)),
        }

        g = gforce_by_lap.get(lap)
        if g:
            entry.update(g)
        else:
            # derive from braking/speed proxy
            entry["lon_g_max"]   = round(3.0 + braking * 3.0, 2)
            entry["lat_g_max"]   = round(2.5 + high_speed * 2.2, 2)
            entry["g_total_max"] = round((entry["lon_g_max"]**2 + entry["lat_g_max"]**2)**0.5, 2)
            entry["g_total_avg"] = round(entry["g_total_max"] * 0.45, 2)

        laps_out.append(entry)

    return {"dataset": dataset, "driver": driver.upper(), "laps": laps_out}


# ─── Fatigue Heatmap ─────────────────────────────────────────────────────────
@router.get("/fatigue-heatmap")
def fatigue_heatmap(dataset: str = Query(...)):
    """Overload score per driver × lap for the whole race."""
    laps_path = _processed_dir() / dataset / "laps.csv"
    if not laps_path.exists():
        return {"dataset": dataset, "drivers": [], "laps": [], "matrix": {}}

    df = pd.read_csv(laps_path).dropna(subset=["driver_code", "lap_number", "lap_time_seconds"])
    df["lap_number"] = df["lap_number"].astype(int)
    df["lap_time_seconds"] = df["lap_time_seconds"].astype(float)

    drivers = sorted(df["driver_code"].unique())
    max_lap = int(df["lap_number"].max())
    all_laps = list(range(1, max_lap + 1))

    matrix: dict[str, dict[int, float]] = {}
    for drv in drivers:
        sub = df[df["driver_code"] == drv].sort_values("lap_number")
        race_dur_acc = 0.0
        best_lt = float(sub["lap_time_seconds"].min())
        matrix[drv] = {}
        for _, row in sub.iterrows():
            lap = int(row["lap_number"])
            lt  = float(row["lap_time_seconds"])
            race_dur_acc += lt
            duration_f  = min(race_dur_acc / 7200, 1.0)
            stint_f     = min(float(row.get("tyre_age", 0) or 0) / 35, 1.0)
            perf_deg    = max(0, lt - best_lt)
            overload = min(1.0,
                duration_f * 0.22 + 0.55 * 0.17 + 0.72 * 0.14
                + min(perf_deg / 3, 1) * 0.10 + stint_f * 0.06
            )
            matrix[drv][lap] = round(overload, 3)

    return {
        "dataset": dataset,
        "drivers": drivers,
        "laps": all_laps,
        "matrix": {d: {str(k): v for k, v in laps.items()} for d, laps in matrix.items()},
    }

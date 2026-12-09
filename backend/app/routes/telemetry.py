from pathlib import Path

import fastf1
import pandas as pd
from fastapi import APIRouter, Query

from app.config import get_settings
from app.schemas import TelemetryFrame
from app.telemetry.playback import summarize_telemetry, telemetry_frames
from app.utils.frames import records_without_nan

router = APIRouter(tags=["telemetry"])


def _dataset_parts(dataset: str) -> tuple[int | None, str | None, str]:
    parts = dataset.lower().split("_")
    if len(parts) < 3 or not parts[0].isdigit():
        return None, None, "R"
    return int(parts[0]), " ".join(parts[1:-1]).title(), parts[-1].upper()


def _available_telemetry_drivers(dataset: str) -> list[str]:
    processed_dir = Path(get_settings().processed_data_dir) / dataset
    if not processed_dir.exists():
        return []
    return sorted(path.stem.replace("telemetry_frames_", "") for path in processed_dir.glob("telemetry_frames_*.csv"))


def _telemetry_unavailable(dataset: str, driver_code: str, reason: str) -> dict:
    return {
        "telemetry_available": False,
        "dataset": dataset,
        "driver_code": driver_code.upper(),
        "message": "Telemetry is not available for this driver in this race. Please choose another driver.",
        "reason": reason,
        "available_drivers": _available_telemetry_drivers(dataset),
        "summary": summarize_telemetry([]),
        "frames": [],
    }


def _try_generate_from_raw(dataset: str, driver_code: str, output_path: Path) -> bool:
    raw_path = Path(get_settings().raw_data_dir) / dataset / f"telemetry_{driver_code.upper()}.csv"
    if not raw_path.exists():
        return False
    raw_df = pd.read_csv(raw_path)
    frames = telemetry_frames(raw_df)
    if not frames:
        return False
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(frames).to_csv(output_path, index=False)
    return True


def _try_generate_from_fastf1(dataset: str, driver_code: str, output_path: Path) -> bool:
    year, grand_prix, session_type = _dataset_parts(dataset)
    if not year or not grand_prix:
        return False
    try:
        fastf1.Cache.enable_cache(get_settings().fastf1_cache_dir)
        session = fastf1.get_session(year, grand_prix, session_type)
        session.load(laps=True, telemetry=True, weather=False, messages=False)
        driver_laps = session.laps.pick_drivers(driver_code.upper())
        fastest = driver_laps.pick_fastest()
        if fastest is None:
            return False
        car_data = fastest.get_car_data().add_distance()
        frames = telemetry_frames(car_data)
        if not frames:
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(frames).to_csv(output_path, index=False)
        raw_path = Path(get_settings().raw_data_dir) / dataset / f"telemetry_{driver_code.upper()}.csv"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        car_data.to_csv(raw_path, index=False)
        return True
    except Exception:
        return False


@router.get("/telemetry-drivers")
def telemetry_drivers(dataset: str = Query(..., description="Processed dataset folder")) -> dict:
    return {"dataset": dataset, "drivers": _available_telemetry_drivers(dataset)}


@router.get("/telemetry")
def telemetry(
    dataset: str = Query(..., description="Processed dataset folder"),
    driver_code: str = Query(..., description="Driver code, e.g. VER"),
    limit: int = Query(2000, ge=1, le=10000),
) -> dict:
    driver_code = driver_code.upper()
    path = Path(get_settings().processed_data_dir) / dataset / f"telemetry_frames_{driver_code}.csv"
    if not path.exists():
        generated = _try_generate_from_raw(dataset, driver_code, path) or _try_generate_from_fastf1(dataset, driver_code, path)
        if not generated:
            return _telemetry_unavailable(
                dataset,
                driver_code,
                "No processed telemetry file, raw telemetry source, or cached FastF1 telemetry exists for this driver/dataset.",
            )
    df = pd.read_csv(path)
    if "gear" not in df.columns:
        regenerated = _try_generate_from_raw(dataset, driver_code, path) or _try_generate_from_fastf1(dataset, driver_code, path)
        if regenerated:
            df = pd.read_csv(path)
    df = df.head(limit)
    frames = records_without_nan(df)
    parsed_frames = [TelemetryFrame(**frame).model_dump() for frame in frames]

    # Enrich response with lap metadata from laps.csv
    lap_number = None
    lap_time_seconds = None
    try:
        laps_path = Path(get_settings().processed_data_dir) / dataset / "laps.csv"
        if laps_path.exists():
            laps_df = pd.read_csv(laps_path)
            drv_laps = laps_df[laps_df["driver_code"] == driver_code]
            if not drv_laps.empty:
                fastest_row = drv_laps.loc[drv_laps["lap_time_seconds"].idxmin()]
                lap_number = int(fastest_row["lap_number"]) if pd.notna(fastest_row.get("lap_number")) else None
                lap_time_seconds = float(fastest_row["lap_time_seconds"]) if pd.notna(fastest_row.get("lap_time_seconds")) else None
    except Exception:
        pass

    return {
        "telemetry_available": True,
        "dataset": dataset,
        "driver_code": driver_code,
        "lap_number": lap_number,
        "lap_time_seconds": lap_time_seconds,
        "message": None,
        "available_drivers": _available_telemetry_drivers(dataset),
        "summary": summarize_telemetry(parsed_frames),
        "frames": parsed_frames,
    }


@router.get("/telemetry-comparison")
def telemetry_comparison(
    dataset: str = Query(..., description="Processed dataset folder"),
    driver_a: str = Query(..., description="Primary driver code"),
    driver_b: str = Query(..., description="Comparison driver code"),
    limit: int = Query(2000, ge=1, le=10000),
) -> dict:
    primary = telemetry(dataset, driver_a, limit)
    comparison = telemetry(dataset, driver_b, limit)
    deltas = []
    for left, right in zip(primary.get("frames", []), comparison.get("frames", []), strict=False):
        speed_delta = None
        if left.get("speed") is not None and right.get("speed") is not None:
            speed_delta = left["speed"] - right["speed"]
        deltas.append({
            "t": left.get("t"),
            "distance": left.get("distance"),
            "speed_delta": speed_delta,
            "time_delta": None,
        })
    return {
        "dataset": dataset,
        "driver_a": driver_a.upper(),
        "driver_b": driver_b.upper(),
        "telemetry_available": bool(primary.get("telemetry_available")) and bool(comparison.get("telemetry_available")),
        "primary": primary,
        "comparison": comparison,
        "deltas": deltas,
    }

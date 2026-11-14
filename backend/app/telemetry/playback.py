import pandas as pd

from app.services.preprocessing import clean_telemetry


def telemetry_frames(df: pd.DataFrame, sample_rate: int = 5) -> list[dict]:
    cleaned = clean_telemetry(df)
    if cleaned.empty:
        return []

    step = max(1, sample_rate)

    # ── time column ──
    if "Time" in cleaned.columns:
        cleaned["t"] = pd.to_timedelta(cleaned["Time"]).dt.total_seconds().mul(1000).astype(int)
    elif "Date" in cleaned.columns:
        cleaned["t"] = pd.to_datetime(cleaned["Date"]).astype("int64") // 1_000_000
        cleaned["t"] = cleaned["t"] - cleaned["t"].min()
    else:
        cleaned["t"] = range(0, len(cleaned) * 100, 100)

    # ── normalise gear: FastF1 uses nGear ──
    if "nGear" in cleaned.columns and "gear" not in cleaned.columns:
        cleaned["gear"] = cleaned["nGear"]
    if "gear" in cleaned.columns:
        cleaned["n_gear"] = cleaned["gear"]

    # ── brake as percentage ──
    if "Brake" in cleaned.columns and "brake_pct" not in cleaned.columns:
        cleaned["brake_pct"] = cleaned["Brake"].astype(float) * 100
    elif "brake" in cleaned.columns and "brake_pct" not in cleaned.columns:
        cleaned["brake_pct"] = cleaned["brake"].astype(float) * 100

    # ── distance fraction (0..1 around lap) ──
    dist_col = next((c for c in ["Distance", "distance"] if c in cleaned.columns), None)
    if dist_col:
        cleaned["distance"] = cleaned[dist_col]
        max_dist = cleaned["distance"].dropna().max()
        if max_dist and max_dist > 0:
            cleaned["distance_fraction"] = (cleaned["distance"] / max_dist).clip(0, 1)
            cleaned["distance_total"] = float(max_dist)
        else:
            cleaned["distance_fraction"] = None
            cleaned["distance_total"] = None

    columns = [
        "t", "distance", "distance_fraction", "distance_total",
        "speed", "throttle", "brake", "brake_pct",
        "rpm", "drs", "gear", "n_gear",
    ]
    available = [c for c in columns if c in cleaned.columns]
    sampled = cleaned.iloc[::step][available]
    return sampled.where(pd.notna(sampled), None).to_dict(orient="records")


def summarize_telemetry(frames: list[dict]) -> dict:
    if not frames:
        return {"frame_count": 0, "duration_ms": 0, "max_speed": None}
    return {
        "frame_count": len(frames),
        "duration_ms": int(frames[-1].get("t", 0)),
        "max_speed": max((f.get("speed") or 0) for f in frames),
    }

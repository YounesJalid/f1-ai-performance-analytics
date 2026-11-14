import json
from datetime import datetime, timezone

UTC = timezone.utc
from pathlib import Path

import fastf1
import pandas as pd

from app.config import get_settings
from app.services.feature_engineering import build_training_frame
from app.services.preprocessing import clean_laps
from app.telemetry.playback import telemetry_frames
from app.utils.files import ensure_dir


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _slugify(value: str) -> str:
    return (
        value.lower()
        .replace("grand prix", "")
        .replace("&", "and")
        .replace("-", " ")
        .strip()
        .replace(" ", "_")
    )


def _dataset_name(year: int, grand_prix: str, session_type: str) -> str:
    return f"{year}_{_slugify(grand_prix)}_{session_type.lower()}"


def _update_index(settings, dataset_entry: dict) -> None:
    """Add/update a dataset entry in the shared index.json."""
    processed_dir = Path(settings.processed_data_dir)
    index_path = processed_dir / "index.json"
    if index_path.exists():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
        except Exception:
            index = {"generated_at": _utc_now(), "seasons": [], "datasets": []}
    else:
        index = {"generated_at": _utc_now(), "seasons": [], "datasets": []}

    # Remove old entry for same dataset
    index["datasets"] = [d for d in index.get("datasets", []) if d.get("dataset") != dataset_entry["dataset"]]
    index["datasets"].append(dataset_entry)

    # Update seasons list
    all_seasons = sorted({d.get("season") for d in index["datasets"] if d.get("season")})
    index["seasons"] = all_seasons
    index["generated_at"] = _utc_now()

    # Sort datasets by season then race
    index["datasets"].sort(key=lambda d: (d.get("season", 0), d.get("race_slug", "")))
    index_path.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")


class FastF1IngestionService:
    def __init__(self) -> None:
        self.settings = get_settings()
        ensure_dir(self.settings.fastf1_cache_dir)
        fastf1.Cache.enable_cache(self.settings.fastf1_cache_dir)

    def load_session(self, year: int, grand_prix: str, session_type: str = "R"):
        session = fastf1.get_session(year, grand_prix, session_type)
        session.load(laps=True, telemetry=True, weather=True, messages=False)
        return session

    def collect_session(self, year: int, grand_prix: str, session_type: str = "R") -> dict:
        session = self.load_session(year, grand_prix, session_type)

        slug = _slugify(grand_prix)
        dataset = _dataset_name(year, grand_prix, session_type)
        raw_dir = ensure_dir(Path(self.settings.raw_data_dir) / dataset)
        processed_dir = ensure_dir(Path(self.settings.processed_data_dir) / dataset)

        # --- Raw + cleaned laps ---
        laps = session.laps.copy()
        weather = session.weather_data.copy()
        laps.to_csv(raw_dir / "laps.csv", index=False)
        weather.to_csv(raw_dir / "weather.csv", index=False)

        cleaned_laps = clean_laps(laps)
        cleaned_laps.to_csv(processed_dir / "laps.csv", index=False)
        weather.to_csv(processed_dir / "weather.csv", index=False)
        build_training_frame(cleaned_laps, weather).to_csv(processed_dir / "training_frame.csv", index=False)

        # --- Telemetry per driver (fastest lap) ---
        drivers = cleaned_laps["driver_code"].dropna().unique().tolist()
        for driver in drivers:
            try:
                fastest = session.laps.pick_drivers(driver).pick_fastest()
                if fastest is None:
                    continue
                car_data = fastest.get_car_data().add_distance()
                car_data.to_csv(raw_dir / f"telemetry_{driver}.csv", index=False)
                pd.DataFrame(telemetry_frames(car_data)).to_csv(
                    processed_dir / f"telemetry_frames_{driver}.csv", index=False
                )
            except Exception:
                pass

        # --- Extract circuit metadata ---
        circuit_name = None
        country = None
        location = None
        try:
            meeting = session.session_info.get("Meeting", {})
            circuit_info = meeting.get("Circuit", {})
            circuit_name = circuit_info.get("ShortName")
            country = meeting.get("Country", {}).get("Name")
            location = meeting.get("Location")
        except Exception:
            pass

        max_laps = int(cleaned_laps["lap_number"].max()) if not cleaned_laps.empty else None

        # --- Write metadata.json for this dataset ---
        metadata = {
            "dataset": dataset,
            "season": year,
            "race_name": grand_prix,
            "race_slug": slug,
            "session_type": session_type.upper(),
            "session_name": {"R": "Race", "Q": "Qualifying", "S": "Sprint"}.get(session_type.upper(), session_type.upper()),
            "circuit_name": circuit_name,
            "country": country,
            "location": location,
            "circuit_length_km": None,
            "laps": max_laps,
            "drivers": sorted(drivers),
            "real_data": True,
            "collected_at": _utc_now(),
        }
        (processed_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        # --- Update shared index.json ---
        _update_index(self.settings, metadata)

        return {
            "dataset": dataset,
            "raw_dir": str(raw_dir),
            "processed_dir": str(processed_dir),
            "drivers": sorted(drivers),
            "laps": max_laps,
        }

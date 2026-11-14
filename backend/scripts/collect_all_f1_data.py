import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import fastf1
import pandas as pd
import requests

try:
    import _path  # noqa: F401
except ModuleNotFoundError:
    import scripts._path  # noqa: F401

from app.config import get_settings
from app.services.fastf1_ingestion import FastF1IngestionService


SESSION_LABELS = {"R": "Race", "Q": "Qualifying", "S": "Sprint"}
SUPPORTED_SEASONS = {2024, 2025, 2026}
JOLPICA_BASE_URL = "https://api.jolpi.ca/ergast/f1"


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def slugify(value: str) -> str:
    return (
        value.lower()
        .replace("grand prix", "")
        .replace("&", "and")
        .replace("-", " ")
        .strip()
        .replace(" ", "_")
    )


def dataset_name(season: int, race: str, session: str) -> str:
    return f"{season}_{slugify(race)}_{session.lower()}"


def processed_dir() -> Path:
    return Path(get_settings().processed_data_dir)


def raw_dir() -> Path:
    return Path(get_settings().raw_data_dir)


def fetch_json(url: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    try:
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception:
        return None


def fetch_jolpica_bundle(season: int) -> dict[str, Any]:
    return {
        "calendar": fetch_json(f"{JOLPICA_BASE_URL}/{season}.json"),
        "drivers": fetch_json(f"{JOLPICA_BASE_URL}/{season}/drivers.json", {"limit": 100}),
        "driver_standings": fetch_json(f"{JOLPICA_BASE_URL}/{season}/driverstandings.json", {"limit": 100}),
        "constructor_standings": fetch_json(f"{JOLPICA_BASE_URL}/{season}/constructorstandings.json", {"limit": 100}),
    }


def jolpica_race_payload(season: int, round_number: int) -> dict[str, Any]:
    base = f"{JOLPICA_BASE_URL}/{season}/{round_number}"
    return {
        "race_results": fetch_json(f"{base}/results.json", {"limit": 100}),
        "qualifying_results": fetch_json(f"{base}/qualifying.json", {"limit": 100}),
        "sprint_results": fetch_json(f"{base}/sprint.json", {"limit": 100}),
    }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def available_files(path: Path) -> list[str]:
    if not path.exists():
        return []
    return sorted(item.name for item in path.iterdir() if item.is_file())


def read_laps(path: Path) -> pd.DataFrame:
    laps_path = path / "laps.csv"
    if not laps_path.exists():
        return pd.DataFrame()
    return pd.read_csv(laps_path)


def metadata_for_dataset(
    season: int,
    race_name: str,
    session_type: str,
    dataset: str,
    jolpica: dict[str, Any] | None = None,
) -> dict[str, Any]:
    path = processed_dir() / dataset
    laps = read_laps(path)
    drivers = sorted(laps["driver_code"].dropna().unique().tolist()) if "driver_code" in laps else []
    teams = sorted(laps["Team"].dropna().unique().tolist()) if "Team" in laps else []
    lap_count = int(laps["lap_number"].max()) if "lap_number" in laps and not laps["lap_number"].dropna().empty else None
    circuit_name = None
    country = None
    location = None

    try:
      fastf1.Cache.enable_cache(get_settings().fastf1_cache_dir)
      session = fastf1.get_session(season, race_name, session_type)
      session.load(laps=False, telemetry=False, weather=False, messages=False)
      meeting = session.session_info.get("Meeting", {})
      circuit = meeting.get("Circuit", {})
      country_data = meeting.get("Country", {})
      circuit_name = circuit.get("ShortName")
      country = country_data.get("Name")
      location = meeting.get("Location")
    except Exception:
      pass

    return {
        "dataset": dataset,
        "season": season,
        "race_name": race_name,
        "race_slug": slugify(race_name),
        "session_type": session_type,
        "session_name": SESSION_LABELS.get(session_type, session_type),
        "circuit_name": circuit_name,
        "country": country,
        "location": location,
        "available_drivers": drivers,
        "teams": teams,
        "laps": lap_count,
        "available_files": available_files(path),
        "data_source": {
            "fastf1": True,
            "jolpica": bool(jolpica),
        },
        "collected_at": utc_now(),
        "real_data": bool((path / "laps.csv").exists()),
        "historical_replay_simulated_from_real_data": True,
    }


def write_replay_file(dataset: str) -> None:
    path = processed_dir() / dataset
    laps = read_laps(path)
    if laps.empty:
        return
    rows = []
    for row in laps.where(pd.notna(laps), None).to_dict(orient="records"):
        rows.append({
            "driver_code": row.get("driver_code"),
            "lap_number": row.get("lap_number"),
            "position": row.get("position"),
            "lap_time_seconds": row.get("lap_time_seconds"),
            "compound": row.get("compound"),
            "tyre_age": row.get("tyre_age"),
            "speed": row.get("SpeedST") or row.get("SpeedFL") or row.get("SpeedI2") or row.get("SpeedI1"),
            "gap": None,
            "historical_replay_simulated_from_real_data": True,
        })
    pd.DataFrame(rows).to_csv(path / "historical_replay.csv", index=False)


def build_index() -> dict[str, Any]:
    root = processed_dir()
    datasets = []
    seasons: set[int] = set()
    races_by_season: dict[str, list[dict[str, Any]]] = {}
    sessions_by_dataset: dict[str, list[dict[str, Any]]] = {}
    drivers_by_dataset: dict[str, list[str]] = {}
    circuits: dict[str, dict[str, Any]] = {}

    if not root.exists():
        root.mkdir(parents=True, exist_ok=True)

    for folder in sorted(path for path in root.iterdir() if path.is_dir()):
        metadata_path = folder / "metadata.json"
        if metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if "laps" not in metadata:
                refreshed = metadata_for_dataset(
                    int(metadata["season"]),
                    metadata.get("race_name") or metadata.get("race_slug") or folder.name,
                    metadata.get("session_type") or "R",
                    folder.name,
                )
                metadata = {**metadata, **refreshed}
                write_json(metadata_path, metadata)
        else:
            parts = folder.name.split("_")
            if len(parts) < 3 or not parts[0].isdigit():
                continue
            season = int(parts[0])
            session = parts[-1].upper()
            race = " ".join(parts[1:-1]).title()
            metadata = metadata_for_dataset(season, race, session, folder.name)
            write_json(metadata_path, metadata)

        if not metadata.get("real_data"):
            continue
        dataset = metadata["dataset"]
        season = int(metadata["season"])
        session_type = metadata.get("session_type")
        if season not in SUPPORTED_SEASONS or session_type not in SESSION_LABELS:
            continue
        seasons.add(season)
        datasets.append({
            "dataset": dataset,
            "path": str(folder),
            "season": season,
            "race_name": metadata.get("race_name"),
            "race_slug": metadata.get("race_slug"),
            "session_type": session_type,
            "session_name": SESSION_LABELS.get(session_type, metadata.get("session_name")),
            "circuit_name": metadata.get("circuit_name"),
            "country": metadata.get("country"),
            "location": metadata.get("location"),
            "drivers": metadata.get("available_drivers", []),
            "laps": metadata.get("laps"),
            "real_data": True,
        })
        races_by_season.setdefault(str(season), []).append({
            "dataset": dataset,
            "race_name": metadata.get("race_name"),
            "race_slug": metadata.get("race_slug"),
            "session_type": session_type,
            "session_name": SESSION_LABELS.get(session_type, metadata.get("session_name")),
            "circuit_name": metadata.get("circuit_name"),
            "country": metadata.get("country"),
            "location": metadata.get("location"),
        })
        sessions_by_dataset.setdefault(dataset, []).append({
            "id": session_type,
            "label": SESSION_LABELS.get(session_type, metadata.get("session_name")),
            "available": True,
            "dataset": dataset,
        })
        drivers_by_dataset[dataset] = metadata.get("available_drivers", [])
        circuit_key = metadata.get("circuit_name") or metadata.get("race_slug") or dataset
        circuits[circuit_key] = {
            "circuit_name": metadata.get("circuit_name"),
            "country": metadata.get("country"),
            "location": metadata.get("location"),
            "datasets": sorted({*circuits.get(circuit_key, {}).get("datasets", []), dataset}),
        }

    index = {
        "generated_at": utc_now(),
        "seasons": sorted(seasons),
        "datasets": datasets,
        "races": races_by_season,
        "sessions": sessions_by_dataset,
        "drivers": drivers_by_dataset,
        "circuits": list(circuits.values()),
    }
    write_json(root / "index.json", index)
    return index


def season_schedule(season: int) -> pd.DataFrame:
    fastf1.Cache.enable_cache(get_settings().fastf1_cache_dir)
    schedule = fastf1.get_event_schedule(season, include_testing=False)
    if "RoundNumber" in schedule.columns:
        schedule = schedule[schedule["RoundNumber"].fillna(0).astype(int) > 0]
    return schedule


def collect_dataset(
    service: FastF1IngestionService,
    season: int,
    race_name: str,
    round_number: int | None,
    session_type: str,
    skip_existing: bool,
    retries: int,
) -> tuple[bool, str | None]:
    dataset = dataset_name(season, race_name, session_type)
    path = processed_dir() / dataset
    if skip_existing and (path / "laps.csv").exists() and (path / "metadata.json").exists():
        return True, "skipped existing"

    error = None
    for attempt in range(retries + 1):
        try:
            print(f"[collect] {season} {race_name} {session_type} attempt {attempt + 1}")
            service.collect_session(season, race_name, session_type)
            jolpica = jolpica_race_payload(season, round_number) if round_number else {}
            write_replay_file(dataset)
            write_json(path / "metadata.json", metadata_for_dataset(season, race_name, session_type, dataset, jolpica))
            if jolpica:
                write_json(raw_dir() / dataset / "jolpica_results.json", jolpica)
            return True, None
        except Exception as exc:
            error = str(exc)
            print(f"[warn] failed {season} {race_name} {session_type}: {error}")
            time.sleep(min(10, 2 + attempt))
    return False, error


def collect(args: argparse.Namespace) -> dict[str, Any]:
    service = FastF1IngestionService()
    summary: dict[str, Any] = {
        "seasons_collected": set(),
        "races_collected": set(),
        "sessions_collected": [],
        "drivers_collected": set(),
        "missing_sessions": [],
        "errors": [],
    }

    for season in args.seasons:
        print(f"[season] {season}")
        jolpica_bundle = fetch_jolpica_bundle(season)
        write_json(raw_dir() / str(season) / "jolpica_season.json", jolpica_bundle)
        try:
            schedule = season_schedule(season)
        except Exception as exc:
            summary["errors"].append({"season": season, "error": str(exc)})
            continue

        if args.race:
            schedule = schedule[schedule["EventName"].astype(str).str.contains(args.race, case=False, regex=False)]
            if schedule.empty:
                schedule = pd.DataFrame([{"EventName": args.race, "RoundNumber": None}])

        for _, event in schedule.iterrows():
            event_name = str(event.get("EventName") or event.get("EventFormat") or args.race)
            race_name = event_name.replace(" Grand Prix", "")
            round_number = int(event["RoundNumber"]) if pd.notna(event.get("RoundNumber")) else None
            for session_type in args.sessions:
                ok, error = collect_dataset(service, season, race_name, round_number, session_type, args.skip_existing, args.retries)
                dataset = dataset_name(season, race_name, session_type)
                if ok:
                    summary["seasons_collected"].add(season)
                    summary["races_collected"].add(race_name)
                    summary["sessions_collected"].append(dataset)
                    metadata_path = processed_dir() / dataset / "metadata.json"
                    if metadata_path.exists():
                        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                        summary["drivers_collected"].update(metadata.get("available_drivers", []))
                else:
                    summary["missing_sessions"].append({"season": season, "race": race_name, "session": session_type})
                    summary["errors"].append({"season": season, "race": race_name, "session": session_type, "error": error})

    index = build_index()
    printable = {
        "seasons_collected": sorted(summary["seasons_collected"]),
        "races_collected": sorted(summary["races_collected"]),
        "sessions_collected": summary["sessions_collected"],
        "drivers_collected": sorted(summary["drivers_collected"]),
        "missing_sessions": summary["missing_sessions"],
        "errors": summary["errors"],
        "index_datasets": len(index["datasets"]),
    }
    print(json.dumps(printable, indent=2, default=str))
    return printable


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Collect all available real F1 data with FastF1 and Jolpica.")
    parser.add_argument("--seasons", nargs="+", type=int, default=[2024, 2025, 2026])
    parser.add_argument("--season", type=int, help="Collect one season. Overrides --seasons when provided.")
    parser.add_argument("--race", help="Collect one race, e.g. Monaco")
    parser.add_argument("--sessions", nargs="+", default=["R", "Q", "S"], choices=["R", "Q", "S"])
    parser.add_argument("--skip-existing", action="store_true", default=True)
    parser.add_argument("--no-skip-existing", action="store_false", dest="skip_existing")
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--rebuild-index-only", action="store_true")
    args = parser.parse_args()
    if args.season:
        args.seasons = [args.season]
    return args


def main() -> None:
    args = parse_args()
    if args.rebuild_index_only:
        index = build_index()
        print(json.dumps({"index_datasets": len(index["datasets"]), "seasons": index["seasons"]}, indent=2))
        return
    collect(args)


if __name__ == "__main__":
    main()

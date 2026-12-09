"""Export out-of-sample pit probabilities next to each processed race dataset.

Reads the next-lap pit dataset built by build_pit_dataset.py (raw FastF1 laps,
not outlier-filtered), scores every race with a model that never saw it, and
writes ``<processed>/<dataset>/pit_probabilities.csv`` for each matching race
folder. A race folder is matched to its round through metadata.json (season
and location), and only if its drivers match the scored race.
"""

import argparse
import json
import logging
from pathlib import Path

try:
    import _path  # noqa: F401
except ModuleNotFoundError:
    import scripts._path  # noqa: F401
import pandas as pd

from app.config import get_settings
from app.ml.pit_probabilities import out_of_fold_probabilities, race_metrics

OUTPUT_FILE = "pit_probabilities.csv"
MIN_DRIVER_OVERLAP = 0.8


def race_datasets(processed_dir: Path, year: int, round_by_location: dict[str, int]) -> dict[str, int]:
    """Race folders of ``year`` (session R) mapped to their round number."""
    found = {}
    for metadata_path in sorted(processed_dir.glob(f"{year}_*/metadata.json")):
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("session_type") != "R" or metadata.get("season") != year:
            continue
        round_number = round_by_location.get(str(metadata.get("location")))
        if round_number is not None:
            found[metadata_path.parent.name] = round_number
    return found


def _driver_overlap(scored: pd.DataFrame, laps_path: Path) -> float:
    if not laps_path.exists():
        return 0.0
    laps_drivers = set(pd.read_csv(laps_path, usecols=["driver_code"])["driver_code"].dropna())
    scored_drivers = set(scored["driver_code"])
    return len(laps_drivers & scored_drivers) / max(len(laps_drivers | scored_drivers), 1)


def write_race_files(probabilities: pd.DataFrame, rounds: pd.Series, datasets: dict[str, int], processed_dir: Path) -> list[dict]:
    """Write one CSV per race folder; ``rounds`` gives the round of each probability row."""
    written = []
    for dataset, round_number in sorted(datasets.items()):
        scored = probabilities[rounds.to_numpy() == round_number]
        folder = processed_dir / dataset
        if scored.empty:
            print(f"{dataset}: skipped (round {round_number} not in the pit dataset)")
            continue
        overlap = _driver_overlap(scored, folder / "laps.csv")
        if overlap < MIN_DRIVER_OVERLAP:
            print(f"{dataset}: skipped (driver overlap {overlap:.2f} with round {round_number})")
            continue
        scored.sort_values(["lap_number", "driver_code"]).to_csv(folder / OUTPUT_FILE, index=False)
        written.append({"dataset": dataset, "round": round_number, **race_metrics(scored)})
    return written


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument("--dataset", default=None, help="Default: <processed>/pit_next_lap_<year>.csv")
    parser.add_argument("--processed-dir", default=settings.processed_data_dir)
    args = parser.parse_args()

    processed_dir = Path(args.processed_dir)
    df = pd.read_csv(args.dataset or processed_dir / f"pit_next_lap_{args.year}.csv")
    probabilities = out_of_fold_probabilities(df)

    logging.getLogger("fastf1").setLevel(logging.ERROR)
    import fastf1

    fastf1.Cache.enable_cache(settings.fastf1_cache_dir)
    fastf1.Cache.offline_mode(True)
    schedule = fastf1.get_event_schedule(args.year, include_testing=False)
    round_by_location = {str(loc): int(rnd) for loc, rnd in zip(schedule["Location"], schedule["RoundNumber"]) if int(rnd) > 0}

    written = write_race_files(probabilities, df["round"], race_datasets(processed_dir, args.year, round_by_location), processed_dir)
    for row in written:
        print(f"{row['dataset']}: {row['rows']} rows, {row['pit_stops']} pit stops, "
              f"precision {row['precision']:.3f}, recall {row['recall']:.3f}")
    print({"races_scored": int(df["race_id"].nunique()), "files_written": len(written)})


if __name__ == "__main__":
    main()

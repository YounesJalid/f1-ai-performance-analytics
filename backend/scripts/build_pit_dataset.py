import argparse
import logging
import re
import unicodedata
from pathlib import Path

try:
    import _path  # noqa: F401
except ModuleNotFoundError:
    import scripts._path  # noqa: F401
import pandas as pd

from app.config import get_settings
from app.ml.pit_dataset import build_pit_dataset, load_race_from_cache


def _slug(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", ascii_name.lower()).strip("_")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the next-lap pit stop dataset from raw FastF1 race laps (local cache, offline).")
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument("--rounds", type=int, nargs="*", help="Round numbers to include (default: every race in the season schedule)")
    parser.add_argument("--output", default=None, help="Default: data/processed/pit_next_lap_<year>.csv")
    args = parser.parse_args()

    logging.getLogger("fastf1").setLevel(logging.ERROR)
    import fastf1

    settings = get_settings()
    fastf1.Cache.enable_cache(settings.fastf1_cache_dir)
    fastf1.Cache.offline_mode(True)
    schedule = fastf1.get_event_schedule(args.year, include_testing=False)
    rounds = args.rounds or [int(r) for r in schedule["RoundNumber"] if int(r) > 0]

    frames = []
    for round_number in rounds:
        try:
            laps, weather, total, name = load_race_from_cache(args.year, round_number, settings.fastf1_cache_dir)
        except Exception as exc:  # missing or incomplete cache entry
            print(f"round {round_number}: skipped ({type(exc).__name__})")
            continue
        race_id = f"{args.year}_{round_number:02d}_{_slug(name)}"
        frame = build_pit_dataset(laps, weather, race_id=race_id, total_laps=total)
        frame.insert(1, "round", round_number)
        frames.append(frame)
        print(f"{race_id}: {len(frame)} rows, {int(frame['pit_next_lap'].sum())} pit stops")

    if not frames:
        raise SystemExit("No race could be loaded from the FastF1 cache.")
    dataset = pd.concat(frames, ignore_index=True)
    output = Path(args.output or Path(settings.processed_data_dir) / f"pit_next_lap_{args.year}.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(output, index=False)
    print({"output": str(output), "races": dataset["race_id"].nunique(), "rows": len(dataset), "positives": int(dataset["pit_next_lap"].sum())})


if __name__ == "__main__":
    main()

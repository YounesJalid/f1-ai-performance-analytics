import argparse
import math
from pathlib import Path

try:
    import _path  # noqa: F401
except ModuleNotFoundError:
    import scripts._path  # noqa: F401
import pandas as pd
from sqlalchemy.orm import Session

from app.database.models import Driver, Lap, PitStop, Race, Telemetry, Weather
from app.database.session import Base, SessionLocal, engine


def _clean(value):
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _race_parts(dataset: str) -> tuple[int, str, str]:
    parts = dataset.split("_")
    year = int(parts[0])
    session = parts[-1].upper()
    grand_prix = " ".join(parts[1:-1]).title()
    return year, grand_prix, session


def _get_or_create_race(db: Session, dataset: str) -> Race:
    year, grand_prix, session = _race_parts(dataset)
    race = db.query(Race).filter_by(year=year, grand_prix=grand_prix, session_type=session).first()
    if race:
        return race
    race = Race(year=year, grand_prix=grand_prix, session_type=session)
    db.add(race)
    db.flush()
    return race


def import_dataset(dataset_dir: Path) -> dict[str, int]:
    Base.metadata.create_all(bind=engine)
    dataset = dataset_dir.name
    laps_path = dataset_dir / "laps.csv"
    weather_path = dataset_dir / "weather.csv"
    if not laps_path.exists():
        raise FileNotFoundError(f"Missing {laps_path}")

    counts = {"drivers": 0, "laps": 0, "weather": 0, "telemetry": 0, "pitstops": 0}
    with SessionLocal() as db:
        race = _get_or_create_race(db, dataset)

        laps = pd.read_csv(laps_path)
        for code in sorted(laps["driver_code"].dropna().unique()):
            if not db.query(Driver).filter_by(code=code).first():
                db.add(Driver(code=code))
                counts["drivers"] += 1

        for row in laps.to_dict(orient="records"):
            pit_in_value = row.get("PitInTime") or row.get("pit_in")
            pit_out_value = row.get("PitOutTime") or row.get("pit_out")
            lap = Lap(
                race_id=race.id,
                driver_code=str(row["driver_code"]),
                lap_number=int(row["lap_number"]),
                lap_time_seconds=_clean(row.get("lap_time_seconds")),
                sector1_seconds=_clean(row.get("sector1_seconds")),
                sector2_seconds=_clean(row.get("sector2_seconds")),
                sector3_seconds=_clean(row.get("sector3_seconds")),
                compound=_clean(row.get("compound")),
                tyre_age=_clean(row.get("tyre_age")),
                position=int(row["position"]) if _clean(row.get("position")) is not None else None,
                pit_in=bool(pit_in_value) and str(pit_in_value) not in {"0", "False", "nan"},
                pit_out=bool(pit_out_value) and str(pit_out_value) not in {"0", "False", "nan"},
            )
            db.add(lap)
            counts["laps"] += 1
            if lap.pit_in:
                db.add(PitStop(race_id=race.id, driver_code=lap.driver_code, lap_number=lap.lap_number))
                counts["pitstops"] += 1

        if weather_path.exists():
            weather = pd.read_csv(weather_path)
            for row in weather.to_dict(orient="records"):
                db.add(
                    Weather(
                        race_id=race.id,
                        air_temp=_clean(row.get("AirTemp", row.get("air_temp"))),
                        track_temp=_clean(row.get("TrackTemp", row.get("track_temp"))),
                        humidity=_clean(row.get("Humidity", row.get("humidity"))),
                        pressure=_clean(row.get("Pressure", row.get("pressure"))),
                        wind_speed=_clean(row.get("WindSpeed", row.get("wind_speed"))),
                        rainfall=bool(row.get("Rainfall", row.get("rainfall", False))),
                    )
                )
                counts["weather"] += 1

        for telemetry_path in sorted(dataset_dir.glob("telemetry_frames_*.csv")):
            driver = telemetry_path.stem.replace("telemetry_frames_", "")
            telemetry = pd.read_csv(telemetry_path)
            for row in telemetry.head(5000).to_dict(orient="records"):
                db.add(
                    Telemetry(
                        race_id=race.id,
                        driver_code=driver,
                        lap_number=0,
                        timestamp_ms=int(row.get("t", 0)),
                        distance=_clean(row.get("distance")),
                        speed=_clean(row.get("speed")),
                        throttle=_clean(row.get("throttle")),
                        brake=bool(row.get("brake", False)),
                        rpm=_clean(row.get("rpm")),
                        drs=int(row["drs"]) if _clean(row.get("drs")) is not None else None,
                    )
                )
                counts["telemetry"] += 1

        db.commit()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Import processed CSV datasets into the configured SQL database.")
    parser.add_argument("--dataset", help="Dataset folder name, e.g. 2024_monaco_r. Imports all if omitted.")
    parser.add_argument("--processed-dir", default="data/processed")
    args = parser.parse_args()

    processed_dir = Path(args.processed_dir)
    dataset_dirs = [processed_dir / args.dataset] if args.dataset else [p for p in processed_dir.iterdir() if p.is_dir()]
    summary = {path.name: import_dataset(path) for path in dataset_dirs}
    print(summary)


if __name__ == "__main__":
    main()

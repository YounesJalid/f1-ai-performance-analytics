from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import scripts.import_processed_to_db as importer
from app.database.models import Lap, Race
from app.database.session import Base


def test_import_processed_dataset_to_temp_database(tmp_path, monkeypatch) -> None:
    dataset_dir = tmp_path / "2024_test_r"
    dataset_dir.mkdir()
    pd.DataFrame(
        [
            {
                "driver_code": "VER",
                "lap_number": 1,
                "lap_time_seconds": 90.1,
                "sector1_seconds": 30.0,
                "sector2_seconds": 30.0,
                "sector3_seconds": 30.1,
                "compound": "MEDIUM",
                "tyre_age": 1,
                "position": 1,
            }
        ]
    ).to_csv(dataset_dir / "laps.csv", index=False)
    pd.DataFrame([{"AirTemp": 22, "TrackTemp": 35, "Humidity": 60, "WindSpeed": 2, "Rainfall": False}]).to_csv(
        dataset_dir / "weather.csv", index=False
    )

    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(bind=engine)
    monkeypatch.setattr(importer, "engine", engine)
    monkeypatch.setattr(importer, "SessionLocal", session_local)
    Base.metadata.create_all(bind=engine)

    counts = importer.import_dataset(Path(dataset_dir))
    with session_local() as db:
        assert counts["laps"] == 1
        assert db.query(Race).count() == 1
        assert db.query(Lap).count() == 1


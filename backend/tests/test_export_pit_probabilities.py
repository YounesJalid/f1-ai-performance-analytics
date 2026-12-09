import json

import pandas as pd

import scripts.export_pit_probabilities as export


def _race_folder(root, name: str, location: str, drivers: list[str], season: int = 2024, session: str = "R") -> None:
    folder = root / name
    folder.mkdir()
    (folder / "metadata.json").write_text(
        json.dumps({"season": season, "session_type": session, "location": location}), encoding="utf-8"
    )
    pd.DataFrame({"driver_code": drivers, "lap_number": range(1, len(drivers) + 1)}).to_csv(folder / "laps.csv", index=False)


def _probabilities() -> tuple[pd.DataFrame, pd.Series]:
    rows = []
    for round_number, drivers in ((1, ["VER", "NOR"]), (2, ["LEC", "SAI"])):
        for lap in (1, 2):
            for driver in drivers:
                rows.append({"race_id": f"2024_{round_number:02d}", "driver_code": driver, "lap_number": lap,
                             "pit_next_lap_probability": 0.2, "threshold": 0.1, "alert": 1,
                             "actual_pit_next_lap": int(lap == 2), "fold": 0, "source": "out_of_fold_cv_2024",
                             "round": round_number})
    frame = pd.DataFrame(rows)
    return frame.drop(columns="round"), frame["round"]


def test_race_datasets_uses_metadata_not_folder_name(tmp_path) -> None:
    _race_folder(tmp_path, "2024_great_britain_r", "Spielberg", ["VER"])  # mislabeled folder
    _race_folder(tmp_path, "2024_bahrain_q", "Sakhir", ["VER"], session="Q")
    _race_folder(tmp_path, "2024_unknown_r", "Nowhere", ["VER"])
    found = export.race_datasets(tmp_path, 2024, {"Spielberg": 11, "Sakhir": 1})
    assert found == {"2024_great_britain_r": 11}


def test_write_race_files_skips_mismatched_drivers(tmp_path) -> None:
    _race_folder(tmp_path, "2024_bahrain_r", "Sakhir", ["VER", "NOR"])
    _race_folder(tmp_path, "2024_saudi_r", "Jeddah", ["HAM", "RUS"])  # data of another race
    probabilities, rounds = _probabilities()
    written = export.write_race_files(probabilities, rounds, {"2024_bahrain_r": 1, "2024_saudi_r": 2}, tmp_path)

    assert [row["dataset"] for row in written] == ["2024_bahrain_r"]
    assert written[0]["pit_stops"] == 2 and written[0]["alerts"] == 4
    saved = pd.read_csv(tmp_path / "2024_bahrain_r" / export.OUTPUT_FILE)
    assert set(saved["driver_code"]) == {"VER", "NOR"}
    assert not (tmp_path / "2024_saudi_r" / export.OUTPUT_FILE).exists()

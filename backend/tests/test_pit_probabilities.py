"""Replay probabilities must come from models that never saw the replayed race."""

import numpy as np
import pandas as pd
import pytest

from app.ml.pit_dataset import GROUP, PIT_NEXT_LAP_FEATURES, TARGET
from app.ml.pit_probabilities import OUTPUT_COLUMNS, SOURCE_OOF, out_of_fold_probabilities, race_metrics


def _dataset(n_races: int = 10, rows_per_race: int = 120, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    frames = []
    for race in range(n_races):
        frame = pd.DataFrame(rng.normal(size=(rows_per_race, len(PIT_NEXT_LAP_FEATURES))), columns=PIT_NEXT_LAP_FEATURES)
        frame["tyre_age"] = rng.integers(1, 40, rows_per_race)
        frame["lap_number"] = np.arange(rows_per_race) % 60 + 1
        frame[TARGET] = (frame["tyre_age"] + rng.normal(0, 4, rows_per_race) > 33).astype(int)
        frame[GROUP] = f"2024_{race:02d}_race"
        frame["driver_code"] = [f"D{i % 20:02d}" for i in range(rows_per_race)]
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


@pytest.fixture(scope="module")
def dataset() -> pd.DataFrame:
    return _dataset()


@pytest.fixture(scope="module")
def probabilities(dataset) -> pd.DataFrame:
    return out_of_fold_probabilities(dataset)


def test_every_row_is_scored_with_bounded_probability(dataset, probabilities) -> None:
    assert list(probabilities.columns) == OUTPUT_COLUMNS
    assert len(probabilities) == len(dataset)
    assert probabilities["pit_next_lap_probability"].between(0, 1).all()
    assert (probabilities["source"] == SOURCE_OOF).all()
    assert (probabilities["actual_pit_next_lap"].to_numpy() == dataset[TARGET].to_numpy()).all()


def test_each_race_belongs_to_a_single_fold(probabilities) -> None:
    assert (probabilities.groupby("race_id")["fold"].nunique() == 1).all()
    assert probabilities["fold"].nunique() == 5


def test_race_scores_do_not_depend_on_its_own_labels(dataset, probabilities) -> None:
    # If a race were in its own training set, changing its labels and features
    # would change its scores. Only other races' scores may move.
    race = "2024_03_race"
    altered = dataset.copy()
    mask = altered[GROUP] == race
    altered.loc[mask, TARGET] = 1 - altered.loc[mask, TARGET]
    altered.loc[mask, "tyre_age"] = 39
    rescored = out_of_fold_probabilities(altered)
    other_inputs_same = probabilities.loc[mask, "threshold"].to_numpy()
    assert np.allclose(rescored.loc[mask, "threshold"], other_inputs_same)
    original = out_of_fold_probabilities(dataset.assign(tyre_age=np.where(mask, 39, dataset["tyre_age"])))
    assert np.allclose(rescored.loc[mask, "pit_next_lap_probability"], original.loc[mask, "pit_next_lap_probability"])
    assert not np.allclose(rescored.loc[~mask, "pit_next_lap_probability"], probabilities.loc[~mask, "pit_next_lap_probability"])


def test_race_metrics_counts_alerts_and_stops(probabilities) -> None:
    race = probabilities[probabilities["race_id"] == "2024_00_race"]
    metrics = race_metrics(race)
    assert metrics["pit_stops"] == int(race["actual_pit_next_lap"].sum())
    assert metrics["alerts"] == int(race["alert"].sum())
    assert 0 <= metrics["true_alerts"] <= min(metrics["alerts"], metrics["pit_stops"])
    if metrics["alerts"]:
        assert metrics["precision"] == pytest.approx(metrics["true_alerts"] / metrics["alerts"], abs=1e-3)

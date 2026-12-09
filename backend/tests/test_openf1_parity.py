"""End to end on a recorded OpenF1 extract: OpenF1 -> FastF1-style laps -> pit features.

The fixture holds real OpenF1 responses for the 2024 Saudi Arabian GP (laps 1-12,
VER, LEC, HAM, NOR; safety car on laps 7-9, VER and LEC pit under it). The
expected values are the rows of the FastF1-built pit dataset for the same
drivers and laps. Gap and field-pace features depend on the whole field, so
they are only checked for presence here; the parity report compares them on
full races.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.ml.openf1_adapter import load_openf1_race
from app.ml.pit_dataset import PIT_NEXT_LAP_FEATURES, TARGET, build_pit_dataset

FIXTURE = Path(__file__).parent / "fixtures" / "openf1" / "saudi_arabia_2024"


class _RecordedClient:
    def get(self, endpoint, **params):
        return json.loads((FIXTURE / f"{endpoint}.json").read_text(encoding="utf-8"))

    def frame(self, endpoint, **params):
        return pd.DataFrame(self.get(endpoint, **params))


@pytest.fixture(scope="module")
def matched() -> pd.DataFrame:
    laps, weather = load_openf1_race(_RecordedClient(), session_key=9480)
    features = build_pit_dataset(laps, weather, race_id="2024_02_saudi_arabian_grand_prix", total_laps=50)
    expected = pd.read_csv(FIXTURE / "expected_fastf1_features.csv")
    merged = expected.merge(features, on=["driver_code", "lap_number"], suffixes=("_fastf1", "_openf1"), how="left", indicator=True)
    assert (merged["_merge"] == "both").all(), "every FastF1 row must have an OpenF1 row"
    merged.attrs["features"] = features
    return merged


def test_feature_table_has_the_model_columns(matched) -> None:
    features = matched.attrs["features"]
    assert [c for c in features.columns if c in PIT_NEXT_LAP_FEATURES] == PIT_NEXT_LAP_FEATURES
    assert features["gap_ahead"].dropna().ge(0).all() and features["gap_behind"].dropna().ge(0).all()


@pytest.mark.parametrize(
    "column",
    ["tyre_age", "compound_soft", "compound_medium", "compound_hard", "fresh_tyre", "stint",
     "used_two_dry_compounds", "position", "neutralized", "rainfall", TARGET],
)
def test_driver_level_features_match_fastf1(matched, column) -> None:
    np.testing.assert_array_equal(matched[f"{column}_openf1"].to_numpy(float), matched[f"{column}_fastf1"].to_numpy(float))


@pytest.mark.parametrize("column", ["lap_delta_stint_best", "track_temperature"])
def test_continuous_features_are_close(matched, column) -> None:
    a, b = matched[f"{column}_fastf1"], matched[f"{column}_openf1"]
    assert (a.isna() == b.isna()).mean() >= 0.9
    both = a.notna() & b.notna()
    assert np.abs(a[both] - b[both]).max() < 0.5


def test_safety_car_and_pit_stops_are_seen(matched) -> None:
    neutralized_laps = sorted(matched.loc[matched["neutralized_openf1"] == 1, "lap_number"].unique())
    assert neutralized_laps == [7, 8, 9]
    stops = matched.loc[matched[f"{TARGET}_openf1"] == 1, ["driver_code", "lap_number"]].values.tolist()
    assert sorted(stops) == [["LEC", 6], ["VER", 6]]

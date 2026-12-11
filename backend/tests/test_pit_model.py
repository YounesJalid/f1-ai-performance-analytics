import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import HistGradientBoostingClassifier

import app.ml.predictors as predictors
from app.ml.pit_dataset import PIT_NEXT_LAP_FEATURES, TARGET, build_pit_dataset
from app.ml.pit_model import TyreAgeRule, best_f1_threshold, grouped_cross_validation


def _laps(pit_laps: dict[str, int], retire: dict[str, int] | None = None, n_laps: int = 8) -> pd.DataFrame:
    """Raw FastF1-like laps. ``pit_laps[d] = k`` means driver d enters the pits at the end of lap k."""
    retire = retire or {}
    rows = []
    for offset, driver in enumerate(["AAA", "BBB", "CCC"]):
        stint, age, compound = 1, 0, "MEDIUM"
        last = retire.get(driver, n_laps)
        for lap in range(1, last + 1):
            age += 1
            pit_in = lap == pit_laps.get(driver) or lap == retire.get(driver)
            pit_out = pit_laps.get(driver) is not None and lap == pit_laps[driver] + 1
            if pit_out:
                stint, age, compound = 2, 1, "HARD"
            lap_time = 90 + 0.1 * age + offset * 0.3 + (20 if pit_in or pit_out else 0)
            rows.append(
                {
                    "Driver": driver,
                    "LapNumber": float(lap),
                    "LapTime": pd.Timedelta(seconds=lap_time),
                    "Time": pd.Timedelta(seconds=lap * 92 + offset),
                    "PitInTime": pd.Timedelta(seconds=lap * 92) if pit_in else pd.NaT,
                    "PitOutTime": pd.Timedelta(seconds=lap * 92 - 70) if pit_out else pd.NaT,
                    "Compound": compound,
                    "TyreLife": float(age),
                    "FreshTyre": True,
                    "Stint": float(stint),
                    "Position": float(offset + 1),
                    "TrackStatus": "1",
                }
            )
    return pd.DataFrame(rows)


def test_target_is_pit_entry_on_next_lap() -> None:
    data = build_pit_dataset(_laps({"AAA": 3}), race_id="r1")
    aaa = data[data["driver_code"] == "AAA"].set_index("lap_number")
    assert aaa.loc[2, TARGET] == 1
    assert aaa[TARGET].sum() == 1
    # The in-lap itself and the last lap (no lap n+1) are not rows.
    assert 3 not in aaa.index
    assert 8 not in aaa.index
    assert data[data["driver_code"] != "AAA"][TARGET].sum() == 0


def test_pit_entry_before_retirement_is_not_a_positive() -> None:
    data = build_pit_dataset(_laps({}, retire={"BBB": 5}), race_id="r1")
    bbb = data[data["driver_code"] == "BBB"]
    assert bbb[TARGET].sum() == 0
    assert 4 not in bbb["lap_number"].tolist()


def test_features_do_not_use_future_laps() -> None:
    laps = _laps({"AAA": 5, "BBB": 6})
    full = build_pit_dataset(laps, race_id="r1", total_laps=8)
    for k in range(1, 7):
        # Rewrite everything that happens after lap k. Which laps exist is kept,
        # because the label (pit entry on k+1, not followed by a retirement)
        # depends on it; the features of laps <= k must not change.
        future = laps["LapNumber"] > k
        altered = laps.copy()
        altered.loc[future, "LapTime"] += pd.Timedelta(seconds=15)
        altered.loc[future, "Time"] += pd.Timedelta(seconds=40) * (altered.loc[future, "Position"] - 2)
        altered.loc[future, "TrackStatus"] = "4"
        altered.loc[future, "Compound"] = "SOFT"
        altered.loc[future, "TyreLife"] += 10
        altered.loc[future, "Position"] = 4 - altered.loc[future, "Position"]
        changed = build_pit_dataset(altered, race_id="r1", total_laps=8)
        left = full[full["lap_number"] <= k].set_index(["driver_code", "lap_number"], drop=False)[PIT_NEXT_LAP_FEATURES]
        right = changed[changed["lap_number"] <= k].set_index(["driver_code", "lap_number"], drop=False)[PIT_NEXT_LAP_FEATURES]
        pd.testing.assert_frame_equal(left.sort_index(), right.sort_index())


def test_stint_and_compound_features() -> None:
    data = build_pit_dataset(_laps({"AAA": 3}), race_id="r1").set_index(["driver_code", "lap_number"])
    assert data.loc[("AAA", 2), "used_two_dry_compounds"] == 0
    assert data.loc[("AAA", 5), "used_two_dry_compounds"] == 1
    assert data.loc[("AAA", 5), "compound_hard"] == 1
    assert data.loc[("AAA", 5), "stint"] == 2
    assert data.loc[("BBB", 2), "gap_ahead"] == pytest.approx(1.0)


def _synthetic_dataset(n_races: int = 6, rows_per_race: int = 300, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    frames = []
    for race in range(n_races):
        df = pd.DataFrame(0.0, index=range(rows_per_race), columns=PIT_NEXT_LAP_FEATURES)
        df["tyre_age"] = rng.integers(1, 40, rows_per_race)
        df["compound_medium"] = 1.0
        df["lap_number"] = rng.integers(1, 60, rows_per_race)
        probability = 1 / (1 + np.exp(-(df["tyre_age"] - 30) / 2))
        df[TARGET] = (rng.random(rows_per_race) < probability).astype(int)
        df["race_id"] = f"race_{race}"
        df["round"] = race + 1
        df["analysis_next_lap_neutralized"] = 0
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def test_grouped_cv_never_tests_on_training_races() -> None:
    results = grouped_cross_validation(_synthetic_dataset(), n_splits=3)
    folds = results["hist_gradient_boosting"]["folds"]
    tested = [race for fold in folds for race in fold["test_races"]]
    assert len(tested) == len(set(tested)) == 6
    for name in ("tyre_age_rule", "logistic_regression", "hist_gradient_boosting"):
        pooled = results[name]["pooled"]
        assert 0 <= pooled["pr_auc"] <= 1
        assert pooled["rows"] == 6 * 300


def test_tyre_age_rule_learns_threshold() -> None:
    df = _synthetic_dataset()
    rule = TyreAgeRule().fit(df[PIT_NEXT_LAP_FEATURES], df[TARGET])
    assert 25 <= rule.thresholds_["MEDIUM"] <= 35
    assert set(np.unique(rule.predict(df[PIT_NEXT_LAP_FEATURES]))) <= {0, 1}


def test_best_f1_threshold_separates_perfect_scores() -> None:
    threshold = best_f1_threshold([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9])
    assert 0.2 < threshold <= 0.8


PAYLOAD = {"current_lap": 30, "total_laps": 57, "tyre_age": 28, "tyre_compound": "MEDIUM", "position": 5}


def test_predict_pitstop_rule_fallback(monkeypatch) -> None:
    monkeypatch.setattr(predictors, "load_model", lambda name: None)
    result = predictors.predict_pitstop(PAYLOAD)
    assert result["model_source"] == "tyre_age_rule_fallback"
    assert result["action"] == "PIT_NOW"  # 28 laps >= MEDIUM fallback threshold
    assert result["pit_next_lap_probability"] is None


def test_predict_pitstop_uses_trained_bundle(monkeypatch) -> None:
    df = _synthetic_dataset()
    model = HistGradientBoostingClassifier(max_iter=30, random_state=0).fit(df[PIT_NEXT_LAP_FEATURES], df[TARGET])
    bundle = {"model": model, "features": PIT_NEXT_LAP_FEATURES, "threshold": 0.3}
    monkeypatch.setattr(predictors, "load_model", lambda name: bundle if name == "pit_next_lap_classifier" else None)
    result = predictors.predict_pitstop(PAYLOAD)
    assert result["model_source"] == "pit_next_lap_classifier"
    assert 0 <= result["pit_next_lap_probability"] <= 1
    assert result["action"] == ("PIT_NOW" if result["pit_next_lap_probability"] >= 0.3 else "STAY_OUT")
    assert result["best_pit_stop_lap"] >= PAYLOAD["current_lap"]


@pytest.mark.parametrize(
    ("current_lap", "tyre_age", "compound", "action", "best_lap"),
    [
        (55, 2, "SOFT", "STAY_OUT", 57),  # the stay-out window (lap 60) is capped at the race length
        (56, 28, "MEDIUM", "PIT_NOW", 57),  # pitting at the end of the penultimate lap is still possible
        (57, 28, "MEDIUM", "STAY_OUT", 57),  # final lap: no lap left to pit on
        (60, 28, "MEDIUM", "STAY_OUT", 57),  # inconsistent input: still bounded by the race length
    ],
)
def test_predict_pitstop_never_suggests_a_lap_after_the_finish(
    monkeypatch, current_lap, tyre_age, compound, action, best_lap
) -> None:
    monkeypatch.setattr(predictors, "load_model", lambda name: None)
    payload = {**PAYLOAD, "current_lap": current_lap, "tyre_age": tyre_age, "tyre_compound": compound}
    result = predictors.predict_pitstop(payload)
    assert result["action"] == action
    assert result["best_pit_stop_lap"] == best_lap


def test_predict_pitstop_model_cannot_pit_on_the_final_lap(monkeypatch) -> None:
    df = _synthetic_dataset()
    model = HistGradientBoostingClassifier(max_iter=30, random_state=0).fit(df[PIT_NEXT_LAP_FEATURES], df[TARGET])
    bundle = {"model": model, "features": PIT_NEXT_LAP_FEATURES, "threshold": 0.0}  # every probability says pit
    monkeypatch.setattr(predictors, "load_model", lambda name: bundle)
    result = predictors.predict_pitstop({**PAYLOAD, "current_lap": 57})
    assert result["action"] == "STAY_OUT"
    assert result["best_pit_stop_lap"] == 57


def test_predict_pitstop_without_total_laps_is_unchanged(monkeypatch) -> None:
    monkeypatch.setattr(predictors, "load_model", lambda name: None)
    payload = {key: value for key, value in PAYLOAD.items() if key != "total_laps"}
    result = predictors.predict_pitstop({**payload, "current_lap": 57})
    assert result["action"] == "PIT_NOW"
    assert result["best_pit_stop_lap"] == 58

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from app.ml.openf1_parity import THRESHOLDS, compare_features, compare_probabilities, match_rows, race_passes
from app.ml.pit_dataset import PIT_NEXT_LAP_FEATURES, TARGET


def _rows(n: int = 60, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame(rng.normal(size=(n, len(PIT_NEXT_LAP_FEATURES))), columns=PIT_NEXT_LAP_FEATURES)
    for column in ("compound_soft", "compound_medium", "compound_hard", "compound_wet", "fresh_tyre",
                   "used_two_dry_compounds", "neutralized", "rainfall"):
        frame[column] = rng.integers(0, 2, n)
    frame["stint"] = rng.integers(1, 4, n)
    frame["driver_code"] = [f"D{i % 6}" for i in range(n)]
    frame["lap_number"] = np.arange(n) // 6 + 1
    frame[TARGET] = (frame["tyre_age"] > 1).astype(int)
    return frame


def test_identical_sources_pass_everything() -> None:
    rows = _rows()
    matched, counts = match_rows(rows, rows.copy())
    assert counts["matched_rows"] == 60 and counts["matched_share_of_fastf1"] == 1.0
    features = compare_features(matched)
    assert features["stint"]["agreement"] == 1.0 and features["gap_ahead"]["pearson"] == 1.0
    model = LogisticRegression().fit(rows[PIT_NEXT_LAP_FEATURES], rows[TARGET])
    probabilities = compare_probabilities(matched, model, threshold=0.5)
    assert probabilities["spearman"] == 1.0 and probabilities["alert_agreement"] == 1.0
    assert race_passes(features, probabilities)


def test_disagreement_below_threshold_fails() -> None:
    rows = _rows()
    other = rows.copy()
    other.loc[:9, "neutralized"] = 1 - other.loc[:9, "neutralized"]  # 10/60 rows differ
    other["gap_ahead"] = np.random.default_rng(1).normal(size=len(other))  # unrelated gaps
    other = other.drop(index=[0, 1])  # rows missing on the OpenF1 side
    matched, counts = match_rows(rows, other)
    assert counts["only_fastf1"] == 2
    features = compare_features(matched)
    assert features["neutralized"]["agreement"] < THRESHOLDS["categorical_agreement"]
    assert not features["neutralized"]["passes"] and not features["gap_ahead"]["passes"]
    assert features["position"].get("passes") is None  # reported, not gated
    assert not race_passes(features, None)

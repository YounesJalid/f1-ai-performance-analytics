"""Compare pit features built from OpenF1 with the ones built from FastF1.

Acceptance thresholds are fixed here, before any race is compared, and
apply to every race (not only to the pooled result):

- categorical features and the target: exact agreement >= 0.95;
- tyre age, gaps and pace deltas: Pearson correlation >= 0.95;
- model probabilities on the same rows: Spearman correlation >= 0.90.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from app.ml.pit_dataset import PIT_NEXT_LAP_FEATURES, TARGET

KEYS = ["driver_code", "lap_number"]
CATEGORICAL = [
    "compound_soft", "compound_medium", "compound_hard", "compound_wet", "fresh_tyre", "stint",
    "used_two_dry_compounds", "neutralized", "rainfall", TARGET,
]
CONTINUOUS = [
    "tyre_age", "position", "gap_ahead", "gap_behind", "lap_delta_stint_best", "lap_delta_prev3",
    "lap_delta_field", "track_temperature", "laps_remaining", "race_progress",
]
THRESHOLDS = {
    "categorical_agreement": 0.95,
    "continuous_correlation": 0.95,
    "probability_spearman": 0.90,
}
CORRELATION_CHECKED = ["tyre_age", "gap_ahead", "gap_behind", "lap_delta_stint_best", "lap_delta_prev3", "lap_delta_field"]


def match_rows(fastf1: pd.DataFrame, openf1: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    merged = fastf1.merge(openf1, on=KEYS, how="outer", suffixes=("_fastf1", "_openf1"), indicator=True)
    counts = {
        "fastf1_rows": int(len(fastf1)),
        "openf1_rows": int(len(openf1)),
        "matched_rows": int((merged["_merge"] == "both").sum()),
        "only_fastf1": int((merged["_merge"] == "left_only").sum()),
        "only_openf1": int((merged["_merge"] == "right_only").sum()),
    }
    counts["matched_share_of_fastf1"] = round(counts["matched_rows"] / max(counts["fastf1_rows"], 1), 4)
    return merged[merged["_merge"] == "both"].drop(columns="_merge"), counts


def _none(value) -> float | None:
    return None if value is None or not np.isfinite(value) else round(float(value), 4)


def compare_features(matched: pd.DataFrame) -> dict:
    """Per-feature agreement on matched rows."""
    result = {}
    for column in [*CATEGORICAL, *CONTINUOUS]:
        a, b = matched[f"{column}_fastf1"].astype(float), matched[f"{column}_openf1"].astype(float)
        both = a.notna() & b.notna()
        entry = {
            "nan_fastf1": _none(a.isna().mean()),
            "nan_openf1": _none(b.isna().mean()),
            "nan_agreement": _none((a.isna() == b.isna()).mean()),
            "compared_rows": int(both.sum()),
        }
        if column in CATEGORICAL:
            entry["agreement"] = _none((a[both] == b[both]).mean()) if both.any() else None
            entry["passes"] = entry["agreement"] is not None and entry["agreement"] >= THRESHOLDS["categorical_agreement"]
        else:
            diff = (a[both] - b[both]).abs()
            varies = both.sum() > 2 and a[both].std() > 0 and b[both].std() > 0
            entry["mae"] = _none(diff.mean()) if both.any() else None
            entry["max_abs_diff"] = _none(diff.max()) if both.any() else None
            entry["pearson"] = _none(a[both].corr(b[both])) if varies else None
            if column in CORRELATION_CHECKED:
                entry["passes"] = entry["pearson"] is not None and entry["pearson"] >= THRESHOLDS["continuous_correlation"]
        result[column] = entry
    return result


def compare_probabilities(matched: pd.DataFrame, model, threshold: float) -> dict:
    """Score the same rows from both sources with one model that never saw the race."""
    p_fastf1 = model.predict_proba(_features(matched, "fastf1"))[:, 1]
    p_openf1 = model.predict_proba(_features(matched, "openf1"))[:, 1]
    y = matched[f"{TARGET}_fastf1"].to_numpy(int)
    alerts_fastf1, alerts_openf1 = p_fastf1 >= threshold, p_openf1 >= threshold
    rho = pd.Series(p_fastf1).corr(pd.Series(p_openf1), method="spearman") if len(y) > 2 else np.nan
    return {
        "rows": int(len(y)),
        "pit_stops": int(y.sum()),
        "base_rate": _none(y.mean()),
        "threshold": _none(threshold),
        "spearman": _none(rho),
        "mean_abs_diff": _none(np.abs(p_fastf1 - p_openf1).mean()),
        "alert_agreement": _none((alerts_fastf1 == alerts_openf1).mean()),
        "alerts_fastf1": int(alerts_fastf1.sum()),
        "alerts_openf1": int(alerts_openf1.sum()),
        "pr_auc_fastf1": _none(average_precision_score(y, p_fastf1)) if y.any() else None,
        "pr_auc_openf1": _none(average_precision_score(y, p_openf1)) if y.any() else None,
        "passes": bool(np.isfinite(rho) and rho >= THRESHOLDS["probability_spearman"]),
    }


def _features(matched: pd.DataFrame, source: str) -> pd.DataFrame:
    columns = {f"{c}_{source}": c for c in PIT_NEXT_LAP_FEATURES if c not in KEYS}
    frame = matched[list(columns)].rename(columns=columns)
    frame["lap_number"] = matched["lap_number"]
    return frame[PIT_NEXT_LAP_FEATURES]


def race_passes(features: dict, probabilities: dict | None) -> bool:
    checked = [entry["passes"] for entry in features.values() if "passes" in entry]
    return all(checked) and (probabilities is None or probabilities["passes"])

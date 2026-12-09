"""Out-of-sample pit probabilities for replaying a race.

The deployed model was trained on every 2024 race, so its probabilities on
those races are in-sample and look better than the model really is. For the
replay, each race is scored by a model that never saw it: the same 5-fold
GroupKFold by Grand Prix as the documented evaluation, with the decision
threshold chosen on the training races of each fold only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from app.ml.pit_dataset import GROUP, PIT_NEXT_LAP_FEATURES, TARGET
from app.ml.pit_model import _scores, classification_metrics, fit_with_threshold

SOURCE_OOF = "out_of_fold_cv_2024"
OUTPUT_COLUMNS = [
    "race_id", "driver_code", "lap_number", "pit_next_lap_probability", "threshold",
    "alert", "actual_pit_next_lap", "fold", "source",
]


def out_of_fold_probabilities(
    df: pd.DataFrame, n_splits: int = 5, model_name: str = "hist_gradient_boosting"
) -> pd.DataFrame:
    """Score every row with a model trained on the other folds' races only.

    Row n is the end of lap n; the probability is for a pit entry at the end
    of lap n+1. ``actual_pit_next_lap`` is the real label, kept for display
    and per-race metrics, never as an input.
    """
    x, y, groups = df[PIT_NEXT_LAP_FEATURES], df[TARGET], df[GROUP]
    probability = np.full(len(df), np.nan)
    threshold = np.full(len(df), np.nan)
    fold_id = np.full(len(df), -1)
    for fold, (train_idx, test_idx) in enumerate(GroupKFold(n_splits=n_splits).split(x, y, groups)):
        model, fold_threshold = fit_with_threshold(model_name, x.iloc[train_idx], y.iloc[train_idx], groups.iloc[train_idx])
        probability[test_idx] = _scores(model, x.iloc[test_idx])
        threshold[test_idx] = fold_threshold
        fold_id[test_idx] = fold

    out = pd.DataFrame(
        {
            "race_id": df[GROUP].to_numpy(),
            "driver_code": df["driver_code"].to_numpy(),
            "lap_number": df["lap_number"].astype(int).to_numpy(),
            "pit_next_lap_probability": probability.round(4),
            "threshold": threshold.round(4),
            "alert": (probability >= threshold).astype(int),
            "actual_pit_next_lap": y.astype(int).to_numpy(),
            "fold": fold_id,
            "source": SOURCE_OOF,
        },
        index=df.index,
    )
    return out[OUTPUT_COLUMNS]


def race_metrics(frame: pd.DataFrame) -> dict:
    """Precision, recall and PR-AUC of the alerts on one replayed race."""
    y = frame["actual_pit_next_lap"].to_numpy()
    scores = frame["pit_next_lap_probability"].to_numpy()
    threshold = float(frame["threshold"].iloc[0])
    metrics = classification_metrics(y, scores, threshold, probabilistic=True)
    return {
        "rows": metrics["rows"],
        "pit_stops": metrics["positives"],
        "alerts": int(frame["alert"].sum()),
        "true_alerts": int(metrics["confusion_matrix"][1][1]),
        "precision": round(metrics["precision"], 3),
        "recall": round(metrics["recall"], 3),
        "pr_auc": None if metrics["pr_auc"] is None else round(metrics["pr_auc"], 3),
        "prevalence": round(metrics["prevalence"], 4),
        "threshold": round(threshold, 4),
    }

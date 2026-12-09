"""Training and race-grouped evaluation of the next-lap pit stop classifier.

Evaluation rules:
- splits are made by Grand Prix (no race appears in both train and test);
- decision thresholds are chosen on the training races only (inner
  grouped cross-validation), never on the test races;
- class imbalance is reported with PR-AUC, precision, recall and F1.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.ml.pit_dataset import GROUP, PIT_NEXT_LAP_FEATURES, TARGET

MODEL_NAME = "pit_next_lap_classifier"
COMPOUND_COLUMNS = {"SOFT": "compound_soft", "MEDIUM": "compound_medium", "HARD": "compound_hard", "WET": "compound_wet"}


class TyreAgeRule(BaseEstimator, ClassifierMixin):
    """Baseline: pit when tyre age reaches a per-compound threshold.

    Thresholds are fitted on the training data (best F1 per compound). The
    score used for PR-AUC is ``tyre_age - threshold``.
    """

    def __init__(self, candidates: tuple[int, ...] = tuple(range(5, 46))):
        self.candidates = candidates

    def _compound(self, x: pd.DataFrame) -> pd.Series:
        compound = pd.Series("OTHER", index=x.index)
        for name, column in COMPOUND_COLUMNS.items():
            compound[x[column] == 1] = name
        return compound

    def fit(self, x: pd.DataFrame, y) -> "TyreAgeRule":
        y = np.asarray(y)
        compound = self._compound(x)
        age = x["tyre_age"].to_numpy()
        self.thresholds_: dict[str, int] = {}
        global_best = max(self.candidates, key=lambda t: f1_score(y, age >= t, zero_division=0))
        for name in [*COMPOUND_COLUMNS, "OTHER"]:
            mask = (compound == name).to_numpy()
            if y[mask].sum() < 5:
                self.thresholds_[name] = int(global_best)
                continue
            self.thresholds_[name] = int(max(self.candidates, key=lambda t: f1_score(y[mask], age[mask] >= t, zero_division=0)))
        self.classes_ = np.array([0, 1])
        return self

    def decision_function(self, x: pd.DataFrame) -> np.ndarray:
        threshold = self._compound(x).map(self.thresholds_).to_numpy(dtype=float)
        return x["tyre_age"].to_numpy(dtype=float) - threshold

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        return (self.decision_function(x) >= 0).astype(int)


def make_models() -> dict[str, BaseEstimator]:
    """Candidate models with fixed hyperparameters (no tuning on test races)."""
    return {
        "logistic_regression": make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            LogisticRegression(class_weight="balanced", max_iter=2000),
        ),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            learning_rate=0.05,
            max_iter=300,
            max_leaf_nodes=15,
            min_samples_leaf=40,
            l2_regularization=1.0,
            early_stopping=False,
            random_state=42,
        ),
    }


def best_f1_threshold(y_true, scores) -> float:
    precision, recall, thresholds = precision_recall_curve(y_true, scores)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    # precision_recall_curve returns one more precision/recall value than thresholds.
    return float(thresholds[int(np.argmax(f1[:-1]))])


def _scores(model, x: pd.DataFrame) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        return model.predict_proba(x)[:, 1]
    return model.decision_function(x)


def oof_scores(model_factory, x: pd.DataFrame, y: pd.Series, groups: pd.Series, n_splits: int = 3) -> np.ndarray:
    """Out-of-fold scores on training races, used to choose the threshold."""
    scores = np.zeros(len(x))
    for train_idx, valid_idx in GroupKFold(n_splits=n_splits).split(x, y, groups):
        model = model_factory().fit(x.iloc[train_idx], y.iloc[train_idx])
        scores[valid_idx] = _scores(model, x.iloc[valid_idx])
    return scores


def fit_with_threshold(name: str, x: pd.DataFrame, y: pd.Series, groups: pd.Series) -> tuple[BaseEstimator, float]:
    """Fit a model on training races and choose its threshold there."""
    if name == "tyre_age_rule":
        return TyreAgeRule().fit(x, y), 0.0
    factory = lambda: make_models()[name]  # noqa: E731
    threshold = best_f1_threshold(y, oof_scores(factory, x, y, groups, n_splits=min(3, groups.nunique())))
    return factory().fit(x, y), threshold


def classification_metrics(y_true, scores, threshold: float, probabilistic: bool) -> dict:
    y_true = np.asarray(y_true)
    pred = (np.asarray(scores) >= threshold).astype(int)
    metrics = {
        "rows": int(len(y_true)),
        "positives": int(y_true.sum()),
        "prevalence": float(y_true.mean()) if len(y_true) else 0.0,
        "pr_auc": float(average_precision_score(y_true, scores)) if y_true.sum() else None,
        "roc_auc": float(roc_auc_score(y_true, scores)) if 0 < y_true.sum() < len(y_true) else None,
        "precision": float(precision_score(y_true, pred, zero_division=0)),
        "recall": float(recall_score(y_true, pred, zero_division=0)),
        "f1": float(f1_score(y_true, pred, zero_division=0)),
        "confusion_matrix": confusion_matrix(y_true, pred, labels=[0, 1]).tolist(),
    }
    if probabilistic:
        metrics["brier"] = float(brier_score_loss(y_true, scores))
    return metrics


MODEL_NAMES = ("tyre_age_rule", "logistic_regression", "hist_gradient_boosting")
# Balanced class weights distort probabilities, so Brier is only reported for HGB.
PROBABILISTIC = {"tyre_age_rule": False, "logistic_regression": False, "hist_gradient_boosting": True}


@dataclass
class _Pooled:
    y: list = field(default_factory=list)
    scores: list = field(default_factory=list)
    pred: list = field(default_factory=list)
    neutralized: list = field(default_factory=list)
    folds: list = field(default_factory=list)


def _evaluate_split(df: pd.DataFrame, train_idx, test_idx, pooled: dict[str, _Pooled]) -> None:
    x, y, groups = df[PIT_NEXT_LAP_FEATURES], df[TARGET], df[GROUP]
    for name in MODEL_NAMES:
        model, threshold = fit_with_threshold(name, x.iloc[train_idx], y.iloc[train_idx], groups.iloc[train_idx])
        scores = _scores(model, x.iloc[test_idx])
        fold = classification_metrics(y.iloc[test_idx], scores, threshold, PROBABILISTIC[name])
        fold["threshold"] = threshold
        fold["test_races"] = sorted(groups.iloc[test_idx].unique().tolist())
        p = pooled[name]
        p.y.extend(y.iloc[test_idx].tolist())
        p.scores.extend(scores.tolist())
        p.pred.extend((scores >= threshold).astype(int).tolist())
        p.neutralized.extend(df["analysis_next_lap_neutralized"].iloc[test_idx].tolist())
        p.folds.append(fold)


def _summarize(p: _Pooled, probabilistic: bool) -> dict:
    y = np.asarray(p.y)
    pred = np.asarray(p.pred)
    scores = np.asarray(p.scores)
    neutralized = np.asarray(p.neutralized) == 1
    pr_aucs = [f["pr_auc"] for f in p.folds if f["pr_auc"] is not None]
    summary = {
        "pooled": {
            "rows": int(len(y)),
            "positives": int(y.sum()),
            "prevalence": float(y.mean()),
            "pr_auc": float(average_precision_score(y, scores)),
            "roc_auc": float(roc_auc_score(y, scores)),
            "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred, zero_division=0)),
            "f1": float(f1_score(y, pred, zero_division=0)),
            "confusion_matrix": confusion_matrix(y, pred, labels=[0, 1]).tolist(),
        },
        "pr_auc_mean_over_folds": float(np.mean(pr_aucs)),
        "pr_auc_std_over_folds": float(np.std(pr_aucs)),
        "folds": p.folds,
    }
    if probabilistic:
        summary["pooled"]["brier"] = float(brier_score_loss(y, scores))
    # Recall split by what happened on lap n+1 (analysis only, not a feature).
    for label, mask in (("green_next_lap", ~neutralized), ("neutralized_next_lap", neutralized)):
        positives = mask & (y == 1)
        summary[f"recall_{label}"] = {
            "positives": int(positives.sum()),
            "recall": float(pred[positives].mean()) if positives.any() else None,
        }
    return summary


def grouped_cross_validation(df: pd.DataFrame, n_splits: int = 5) -> dict:
    pooled = {name: _Pooled() for name in MODEL_NAMES}
    for train_idx, test_idx in GroupKFold(n_splits=n_splits).split(df, df[TARGET], df[GROUP]):
        _evaluate_split(df, train_idx, test_idx, pooled)
    return {name: _summarize(pooled[name], PROBABILISTIC[name]) for name in MODEL_NAMES}


def temporal_holdout(df: pd.DataFrame, n_test_races: int = 6) -> dict:
    order = df.groupby(GROUP)["round"].first().sort_values()
    test_races = set(order.index[-n_test_races:])
    test_mask = df[GROUP].isin(test_races).to_numpy()
    pooled = {name: _Pooled() for name in MODEL_NAMES}
    _evaluate_split(df, np.where(~test_mask)[0], np.where(test_mask)[0], pooled)
    result = {name: _summarize(pooled[name], PROBABILISTIC[name]) for name in MODEL_NAMES}
    result["train_races"] = sorted(set(order.index) - test_races)
    result["test_races"] = sorted(test_races)
    return result


def train_final_model(df: pd.DataFrame, model_name: str = "hist_gradient_boosting") -> dict:
    """Fit the deployed model on every race; threshold from grouped OOF scores."""
    x, y, groups = df[PIT_NEXT_LAP_FEATURES], df[TARGET], df[GROUP]
    factory = lambda: make_models()[model_name]  # noqa: E731
    threshold = best_f1_threshold(y, oof_scores(factory, x, y, groups, n_splits=5))
    model = factory().fit(x, y)
    rule = TyreAgeRule().fit(x, y)
    return {
        "model": model,
        "model_name": model_name,
        "features": list(PIT_NEXT_LAP_FEATURES),
        "threshold": threshold,
        "rule_thresholds": rule.thresholds_,
        "trained_on_races": sorted(groups.unique().tolist()),
        "rows": int(len(df)),
        "positives": int(y.sum()),
    }

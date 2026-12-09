import argparse
import json
from pathlib import Path

try:
    import _path  # noqa: F401
except ModuleNotFoundError:
    import scripts._path  # noqa: F401
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix

from app.ml.model_registry import load_model
from app.ml.predictors import FATIGUE_FEATURES


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy().fillna(0)
    data["performance_degradation"] = np.maximum(data.get("performance_degradation", data["lap_time_delta"]), 0)
    data["tyre_degradation"] = data.get("tyre_degradation", data["tyre_age"] * 0.08 + data["speed_loss"] * 0.2 + data["lap_inconsistency"])
    data["stint_length"] = data.get("stint_length", data["tyre_age"])
    return data


def _tyre_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    x = pd.DataFrame(
        {
            "degradation_rate": np.maximum(df["lap_time_delta"], 0) / np.maximum(df["tyre_age"], 1),
            "speed_loss": df["speed_loss"],
            "lap_consistency": np.maximum(0, 1 - df["lap_inconsistency"]),
            "tyre_wear_index": df["tyre_age"] * 0.08 + df["speed_loss"] * 0.2 + df["lap_inconsistency"],
            "compound_performance_decay": df["tyre_compound_encoded"] * 0.15 + df["tyre_age"] * 0.04,
        }
    )
    y = pd.cut(x["tyre_wear_index"], bins=[-1, 1.6, 3.0, 100], labels=["LOW", "MEDIUM", "HIGH"]).astype(str)
    return x, y


def _fatigue_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    x = pd.DataFrame(
        {
            "race_duration": df["lap_number"] * 90,
            "braking_intensity": 0.25 + df["lap_inconsistency"].clip(0, 1) * 0.2,
            "lap_inconsistency": df["lap_inconsistency"],
            "high_speed_exposure": 0.55,
            "temperature_stress": np.maximum(df["track_temperature"] - 35, 0) / 25,
            "humidity_stress": np.maximum(df["humidity"] - 60, 0) / 40,
            "performance_degradation": df["performance_degradation"],
            "tyre_degradation": df["tyre_degradation"],
            "stint_length": df["stint_length"],
            "overload_score": 0.0,
        }
    )
    x["overload_score"] = (
        np.minimum(x["race_duration"] / 7200, 1) * 0.16
        + x["braking_intensity"].clip(0, 1) * 0.17
        + x["lap_inconsistency"].clip(0, 1) * 0.14
        + x["high_speed_exposure"].clip(0, 1) * 0.14
        + x["temperature_stress"].clip(0, 1) * 0.12
        + x["humidity_stress"].clip(0, 1) * 0.08
        + (x["performance_degradation"] / 3).clip(0, 1) * 0.08
        + (x["tyre_degradation"] / 4).clip(0, 1) * 0.07
        + (x["stint_length"] / 35).clip(0, 1) * 0.04
    )
    y = pd.cut(x["overload_score"].clip(0, 1), bins=[-1, 0.4, 0.7, 1.01], labels=["LOW", "MEDIUM", "HIGH"]).astype(str)
    return x[FATIGUE_FEATURES], y


def _feature_importance(model, features: list[str]) -> list[dict]:
    values = getattr(model, "feature_importances_", None)
    if values is None:
        return []
    return [{"feature": feature, "importance": float(value)} for feature, value in sorted(zip(features, values), key=lambda item: item[1], reverse=True)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate trained F1 MVP models and write presentation-ready reports.")
    parser.add_argument("--training-frame", default="data/processed/combined_training_frame.csv")
    parser.add_argument("--output-dir", default="../docs/model_evaluation")
    args = parser.parse_args()

    df = _prepare(pd.read_csv(args.training_frame))
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    tyre_model = load_model("tyre_degradation_classifier")
    fatigue_model = load_model("fatigue_classifier")

    reports: dict[str, object] = {
        "dataset_rows": int(len(df)),
        "note": (
            "Apparent validation on heuristic labels computed from the model inputs: these scores only show that the "
            "trees reproduce the labelling rules, not predictive performance. The pit stop model is evaluated "
            "separately on real pit entries (pit_next_lap_report.md)."
        ),
    }

    x_tyre, y_tyre = _tyre_frame(df)
    tyre_pred = tyre_model.predict(x_tyre)
    reports["tyre_degradation"] = {
        "classification_report": classification_report(y_tyre, tyre_pred, output_dict=True),
        "confusion_matrix": confusion_matrix(y_tyre, tyre_pred, labels=["LOW", "MEDIUM", "HIGH"]).tolist(),
        "feature_importance": _feature_importance(tyre_model, list(x_tyre.columns)),
    }

    x_fatigue, y_fatigue = _fatigue_frame(df)
    fatigue_pred = fatigue_model.predict(x_fatigue)
    reports["driver_fatigue_overload"] = {
        "classification_report": classification_report(y_fatigue, fatigue_pred, output_dict=True),
        "confusion_matrix": confusion_matrix(y_fatigue, fatigue_pred, labels=["LOW", "MEDIUM", "HIGH"]).tolist(),
        "feature_importance": _feature_importance(fatigue_model, FATIGUE_FEATURES),
    }

    (output_dir / "metrics.json").write_text(json.dumps(reports, indent=2), encoding="utf-8")
    rows = []
    for model_name in ("tyre_degradation", "driver_fatigue_overload"):
        for item in reports[model_name]["feature_importance"]:
            rows.append({"model": model_name, **item})
    pd.DataFrame(rows).to_csv(output_dir / "feature_importance.csv", index=False)

    md = [
        "# Model Evaluation Report",
        "",
        "Tyre degradation and driver fatigue models, evaluated on heuristic labels computed from their own inputs.",
        "The scores below are therefore expected to be near 100 % and do NOT measure predictive performance.",
        "It is not medical validation. The pit stop model is evaluated on real pit entries in `pit_next_lap_report.md`.",
        "",
        f"- Rows evaluated: {len(df)}",
        "- Validation type: apparent validation (same data, heuristic labels)",
        "",
    ]
    for model_name in ("tyre_degradation", "driver_fatigue_overload"):
        md.append(f"## {model_name.replace('_', ' ').title()}")
        md.append("")
        md.append(f"Confusion matrix: `{reports[model_name]['confusion_matrix']}`")
        md.append("")
        md.append("Top feature importances:")
        for item in reports[model_name]["feature_importance"][:8]:
            md.append(f"- {item['feature']}: {item['importance']:.4f}")
        md.append("")
    (output_dir / "evaluation_report.md").write_text("\n".join(md), encoding="utf-8")
    print({"output_dir": str(output_dir), "rows": int(len(df))})


if __name__ == "__main__":
    main()

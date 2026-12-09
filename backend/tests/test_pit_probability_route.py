import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import app.routes.data as data_routes
from app.config import get_settings
from app.main import app

DATASET = "2024_testgp_r"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "processed_data_dir", str(tmp_path))
    metrics = tmp_path / "metrics.json"
    pooled = {"pr_auc": 0.1303, "prevalence": 0.0296, "precision": 0.1277, "recall": 0.3364}
    metrics.write_text(json.dumps({"grouped_cv_5_folds_by_grand_prix": {"hist_gradient_boosting": {"pooled": pooled}}}))
    monkeypatch.setattr(data_routes, "PIT_METRICS_FILE", metrics)
    (tmp_path / DATASET).mkdir()
    pd.DataFrame(
        {
            "race_id": "2024_01_test", "driver_code": ["VER", "NOR", "VER", "NOR"], "lap_number": [1, 1, 2, 2],
            "pit_next_lap_probability": [0.05, 0.30, 0.20, 0.01], "threshold": 0.12,
            "alert": [0, 1, 1, 0], "actual_pit_next_lap": [0, 1, 0, 0], "fold": 2, "source": "out_of_fold_cv_2024",
        }
    ).to_csv(tmp_path / DATASET / data_routes.PIT_PROBABILITY_FILE, index=False)
    return TestClient(app)


def test_returns_rows_race_metrics_and_cv_reference(client) -> None:
    body = client.get(f"/pit-probabilities?dataset={DATASET}").json()
    assert body["available"] is True
    assert body["source"] == "out_of_fold_cv_2024"
    assert len(body["rows"]) == 4
    assert body["rows"][1] == {"driver_code": "NOR", "lap_number": 1, "pit_next_lap_probability": 0.3, "alert": 1, "actual_pit_next_lap": 1}
    metrics = body["race_metrics"]
    assert (metrics["pit_stops"], metrics["alerts"], metrics["true_alerts"]) == (1, 2, 1)
    assert metrics["precision"] == 0.5 and metrics["recall"] == 1.0 and metrics["threshold"] == 0.12
    assert body["cv_reference"] == {"pr_auc": 0.13, "prevalence": 0.03, "precision": 0.128, "recall": 0.336}


def test_missing_file_is_reported_not_an_error(client) -> None:
    response = client.get("/pit-probabilities?dataset=2024_testgp_q")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False and body["rows"] == [] and body["race_metrics"] is None


def test_rejects_path_like_dataset(client) -> None:
    assert client.get("/pit-probabilities?dataset=../secrets").status_code == 400

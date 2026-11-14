import logging
from typing import Any

from sqlalchemy.orm import Session

from app.database.models import Prediction


logger = logging.getLogger(__name__)


def _score_from_result(result: dict[str, Any]) -> float | None:
    for key in ("confidence", "score", "weather_strategy_risk_score", "estimated_performance_gain"):
        value = result.get(key)
        if isinstance(value, int | float):
            return float(value)
    return None


def save_prediction_history(
    db: Session,
    prediction_type: str,
    payload: dict[str, Any],
    result: dict[str, Any],
) -> None:
    """Persist prediction calls when a database is available.

    The API remains usable if persistence fails, which keeps the MVP practical
    for local demos and SQLite/PostgreSQL configuration differences.
    """

    try:
        db.add(
            Prediction(
                dataset=payload.get("dataset"),
                driver_code=payload.get("driver_code"),
                prediction_type=prediction_type,
                input_features=payload,
                result=result,
                score=_score_from_result(result),
            )
        )
        db.commit()
    except Exception as exc:  # pragma: no cover - best-effort persistence path
        db.rollback()
        logger.warning("Prediction history was not saved: %s", exc)


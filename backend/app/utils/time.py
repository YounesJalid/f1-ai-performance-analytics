import pandas as pd


def to_seconds(value: object) -> float | None:
    if value is None or pd.isna(value):
        return None
    if hasattr(value, "total_seconds"):
        return float(value.total_seconds())
    try:
        return float(pd.to_timedelta(value).total_seconds())
    except (TypeError, ValueError):
        return None


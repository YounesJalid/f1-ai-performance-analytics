import pandas as pd


def records_without_nan(frame: pd.DataFrame) -> list[dict]:
    """DataFrame rows as dicts, with every missing value (NaN, NaT, None) as None.

    ``frame.where(pd.notna(frame), None)`` is not enough: on float columns pandas
    turns the None back into NaN, which then breaks int() casts and JSON output.
    Casting to object first keeps the None.
    """
    return frame.astype(object).where(pd.notna(frame), None).to_dict(orient="records")

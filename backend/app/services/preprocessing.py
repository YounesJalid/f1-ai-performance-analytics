import numpy as np
import pandas as pd

from app.utils.time import to_seconds


STANDARD_COLUMNS = {
    "Driver": "driver_code",
    "LapNumber": "lap_number",
    "LapTime": "lap_time_seconds",
    "Sector1Time": "sector1_seconds",
    "Sector2Time": "sector2_seconds",
    "Sector3Time": "sector3_seconds",
    "Compound": "compound",
    "TyreLife": "tyre_age",
    "Position": "position",
    "Speed": "speed",
    "Throttle": "throttle",
    "Brake": "brake",
    "RPM": "rpm",
    "DRS": "drs",
    "Distance": "distance",
    "nGear": "gear",
}


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns={k: v for k, v in STANDARD_COLUMNS.items() if k in df.columns})


def normalize_lap_times(df: pd.DataFrame) -> pd.DataFrame:
    output = df.copy()
    for column in ["lap_time_seconds", "sector1_seconds", "sector2_seconds", "sector3_seconds"]:
        if column in output.columns:
            output[column] = output[column].map(to_seconds)
    return output


def remove_outliers_iqr(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    output = df.copy()
    for column in columns:
        if column not in output.columns:
            continue
        q1 = output[column].quantile(0.25)
        q3 = output[column].quantile(0.75)
        iqr = q3 - q1
        if np.isnan(iqr) or iqr == 0:
            continue
        output = output[(output[column] >= q1 - 1.5 * iqr) & (output[column] <= q3 + 1.5 * iqr)]
    return output


def clean_laps(df: pd.DataFrame) -> pd.DataFrame:
    output = standardize_columns(df)
    output = normalize_lap_times(output)
    keep = [column for column in ["driver_code", "lap_number", "lap_time_seconds"] if column in output.columns]
    output = output.dropna(subset=keep)
    output = remove_outliers_iqr(output, ["lap_time_seconds"])
    if "compound" in output.columns:
        output["compound"] = output["compound"].fillna("UNKNOWN").astype(str).str.upper()
    return output.reset_index(drop=True)


def clean_telemetry(df: pd.DataFrame) -> pd.DataFrame:
    output = standardize_columns(df)
    numeric_columns = ["speed", "throttle", "rpm", "drs", "distance", "gear"]
    for column in numeric_columns:
        if column in output.columns:
            output[column] = pd.to_numeric(output[column], errors="coerce").interpolate().ffill().bfill()
    if "brake" in output.columns:
        output["brake"] = output["brake"].fillna(False).astype(bool)
    return output.dropna(how="all").reset_index(drop=True)

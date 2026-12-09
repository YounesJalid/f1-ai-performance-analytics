"""Gap to the race leader, from the session time at which each lap ends.

The processed laps.csv does not contain every lap: outlier filtering removes
slow laps (pit in/out laps, first lap, safety car laps). Summing the remaining
lap times therefore under-counts the race time of any driver with a missing
lap, and made that driver look up to a full lap ahead of the field.

FastF1's ``Time`` column is the session time at the end of the lap, so it does
not depend on the other laps being present. For each lap number, the leader
reference is the earliest end time among all drivers. When a driver's lap is
missing, their end time for that lap is interpolated from their neighbouring
laps, so a missing leader lap does not shift everyone else's gap.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _to_seconds(values: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(values):
        return values.astype(float)
    return pd.to_timedelta(values, errors="coerce").dt.total_seconds()


def gap_to_leader(laps: pd.DataFrame) -> pd.Series:
    """Gap to the leader in seconds for each row of ``laps`` (NaN if unknown).

    Expects columns driver_code, lap_number and Time (session time at lap end).
    The gap is measured at the same lap count, so a lapped driver's gap includes
    the laps they are down.
    """
    result = pd.Series(np.nan, index=laps.index, dtype=float)
    if not {"driver_code", "lap_number", "Time"}.issubset(laps.columns):
        return result

    frame = pd.DataFrame(
        {
            "driver": laps["driver_code"],
            "lap": pd.to_numeric(laps["lap_number"], errors="coerce"),
            "end": _to_seconds(laps["Time"]),
        }
    ).dropna()
    if frame.empty:
        return result
    frame["lap"] = frame["lap"].astype(int)

    # One column per driver, one row per lap; fill interior gaps by interpolation.
    wide = frame.drop_duplicates(["driver", "lap"]).pivot(index="lap", columns="driver", values="end")
    wide = wide.reindex(range(int(wide.index.min()), int(wide.index.max()) + 1))
    filled = wide.interpolate(method="index", limit_area="inside")
    reference = filled.min(axis=1)

    leader_end = frame["lap"].map(reference)
    result.loc[frame.index] = (frame["end"] - leader_end).round(3)
    return result

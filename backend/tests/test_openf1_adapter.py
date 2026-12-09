import pandas as pd

from app.ml.openf1_adapter import to_fastf1_laps, to_fastf1_weather

START = "2024-03-09T17:00:00+00:00"


def _t(seconds: float) -> str:
    return (pd.Timestamp(START) + pd.Timedelta(seconds=seconds)).isoformat()


def _inputs(race_control=None):
    laps = pd.DataFrame(
        [
            {"driver_number": d, "lap_number": lap, "date_start": _t(100 * (lap - 1) + offset),
             "lap_duration": 100.0, "is_pit_out_lap": d == 1 and lap == 3}
            for d, offset in ((1, 0), (4, 2)) for lap in (1, 2, 3)
        ]
    )
    stints = pd.DataFrame(
        [
            {"driver_number": 1, "stint_number": 1, "lap_start": 1, "lap_end": 2, "compound": "SOFT", "tyre_age_at_start": 3},
            {"driver_number": 1, "stint_number": 2, "lap_start": 3, "lap_end": 3, "compound": "hard", "tyre_age_at_start": 0},
            {"driver_number": 4, "stint_number": 1, "lap_start": 1, "lap_end": None, "compound": "MEDIUM", "tyre_age_at_start": 0},
        ]
    )
    pits = pd.DataFrame([{"driver_number": 1, "lap_number": 2}])
    positions = pd.DataFrame(
        [
            {"driver_number": 1, "date": _t(-60), "position": 1},
            {"driver_number": 4, "date": _t(-60), "position": 2},
            {"driver_number": 1, "date": _t(195), "position": 2},  # loses the lead in the pits
            {"driver_number": 4, "date": _t(195), "position": 1},
        ]
    )
    drivers = pd.DataFrame([{"driver_number": 1, "name_acronym": "VER"}, {"driver_number": 4, "name_acronym": "NOR"}])
    rc = race_control if race_control is not None else pd.DataFrame(columns=["date", "message"])
    return laps, stints, pits, positions, rc, drivers


def _lap(out: pd.DataFrame, driver: str, lap: int) -> pd.Series:
    return out[(out["Driver"] == driver) & (out["LapNumber"] == lap)].iloc[0]


def test_times_tyres_and_pits_follow_fastf1_conventions() -> None:
    out = to_fastf1_laps(*_inputs(), session_start=START)
    ver2 = _lap(out, "VER", 2)
    assert ver2["Time"] == pd.Timedelta(seconds=200)  # lap end from session start
    assert ver2["LapTime"] == pd.Timedelta(seconds=100)
    assert pd.isna(_lap(out, "VER", 1)["LapTime"])  # standing start, as in FastF1
    assert pd.notna(ver2["PitInTime"]) and pd.isna(ver2["PitOutTime"])
    ver3 = _lap(out, "VER", 3)
    assert pd.notna(ver3["PitOutTime"]) and pd.isna(ver3["PitInTime"])
    # TyreLife counts the current lap: used softs (3 laps old) are 4 laps old on lap 1.
    assert _lap(out, "VER", 1)["TyreLife"] == 4 and _lap(out, "VER", 1)["FreshTyre"] == False  # noqa: E712
    assert (ver3["Compound"], ver3["TyreLife"], ver3["Stint"], ver3["FreshTyre"]) == ("HARD", 1, 2, True)
    assert _lap(out, "NOR", 3)["TyreLife"] == 3  # open-ended stint (lap_end missing)


def test_position_is_last_event_before_lap_end() -> None:
    out = to_fastf1_laps(*_inputs(), session_start=START)
    assert _lap(out, "VER", 1)["Position"] == 1
    assert _lap(out, "VER", 2)["Position"] == 2 and _lap(out, "NOR", 2)["Position"] == 1


def test_track_status_from_safety_car_messages() -> None:
    rc = pd.DataFrame(
        [
            {"date": _t(150), "message": "SAFETY CAR DEPLOYED"},
            {"date": _t(205), "message": "SAFETY CAR IN THIS LAP"},  # ends when the leader ends lap 3
        ]
    )
    out = to_fastf1_laps(*_inputs(rc), session_start=START)
    assert _lap(out, "VER", 1)["TrackStatus"] == "1"
    assert _lap(out, "VER", 2)["TrackStatus"] == "14"
    assert _lap(out, "NOR", 3)["TrackStatus"] == "14"

    vsc = pd.DataFrame(
        [{"date": _t(110), "message": "VIRTUAL SAFETY CAR DEPLOYED"}, {"date": _t(130), "message": "VIRTUAL SAFETY CAR ENDING"}]
    )
    out = to_fastf1_laps(*_inputs(vsc), session_start=START)
    assert _lap(out, "VER", 2)["TrackStatus"] == "16"
    assert _lap(out, "VER", 3)["TrackStatus"] == "1"


def test_weather_time_and_rainfall() -> None:
    weather = pd.DataFrame([{"date": _t(60), "track_temperature": 31.5, "rainfall": 0}, {"date": _t(120), "track_temperature": 30.0, "rainfall": 1}])
    out = to_fastf1_weather(weather, START)
    assert out["Time"].tolist() == [pd.Timedelta(seconds=60), pd.Timedelta(seconds=120)]
    assert out["Rainfall"].tolist() == [False, True]
    assert out["TrackTemp"].tolist() == [31.5, 30.0]


def test_stint_starting_on_the_in_lap_is_moved_to_the_out_lap() -> None:
    laps, stints, pits, positions, rc, drivers = _inputs()
    stints.loc[1, "lap_start"] = 2  # OpenF1 sometimes starts the new stint on the in-lap
    stints.loc[0, "lap_end"] = 1
    out = to_fastf1_laps(laps, stints, pits, positions, rc, drivers, session_start=START)
    assert (_lap(out, "VER", 2)["Compound"], _lap(out, "VER", 2)["Stint"], _lap(out, "VER", 2)["TyreLife"]) == ("SOFT", 1, 5)
    assert (_lap(out, "VER", 3)["Compound"], _lap(out, "VER", 3)["TyreLife"]) == ("HARD", 1)

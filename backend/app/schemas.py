from typing import Any, Literal

from pydantic import BaseModel, Field


class DriverOut(BaseModel):
    code: str
    driver_number: int | None = None
    full_name: str | None = None
    team: str | None = None


class LapOut(BaseModel):
    driver_code: str
    lap_number: int
    lap_time_seconds: float | None = None
    compound: str | None = None
    tyre_age: float | None = None
    position: int | None = None


class WeatherOut(BaseModel):
    air_temp: float | None = None
    track_temp: float | None = None
    humidity: float | None = None
    wind_speed: float | None = None
    rainfall: bool | None = None


class TelemetryFrame(BaseModel):
    model_config = {"extra": "ignore"}

    t: int
    distance: float | None = None
    distance_fraction: float | None = None  # 0..1 position along lap
    distance_total: float | None = None     # total lap distance in metres
    speed: float | None = None
    throttle: float | None = None
    brake: bool | None = None
    brake_pct: float | None = None          # brake as 0..100 percentage
    rpm: float | None = None
    drs: int | None = None
    gear: float | None = None
    n_gear: float | None = None             # alias for gear (FastF1 column name)


class PredictionRequest(BaseModel):
    dataset: str | None = None
    driver_code: str = "VER"
    current_lap: int = Field(ge=1)
    tyre_age: float = Field(ge=0)
    lap_time_delta: float = 0.0
    average_sector_time: float = 30.0
    tyre_compound: str = "MEDIUM"
    track_temperature: float = 35.0
    air_temperature: float = 25.0
    humidity: float = 50.0
    wind_speed: float = 3.0
    rainfall: bool = False
    gap_to_driver_ahead: float = 3.0
    gap_to_driver_behind: float = 3.0
    speed_loss: float = 0.0
    braking_intensity: float = 0.3
    high_speed_exposure: float = 0.5
    race_duration: float = 3600.0
    lap_inconsistency: float = 0.3
    stint_length: float | None = None
    # Optional race context used by the next-lap pit stop classifier.
    total_laps: int | None = Field(default=None, ge=1)
    position: int | None = Field(default=None, ge=1)
    stint: int | None = Field(default=None, ge=1)
    fresh_tyre: bool | None = None
    used_two_dry_compounds: bool | None = None
    safety_car: bool = False


class PitStopPrediction(BaseModel):
    action: Literal["PIT_NOW", "STAY_OUT"]
    best_pit_stop_lap: int
    estimated_performance_gain: float
    confidence: float
    pit_next_lap_probability: float | None = None
    decision_threshold: float | None = None
    model_source: str | None = None
    # best_pit_stop_lap and estimated_performance_gain are rule-based estimates.
    estimate_method: str | None = None


class CategoryPrediction(BaseModel):
    category: Literal["LOW", "MEDIUM", "HIGH"]
    score: float
    factors: dict[str, float | str | bool]
    method: str | None = None


class WeatherPrediction(BaseModel):
    weather_strategy_risk_score: float
    recommended_tyre_strategy: str
    factors: dict[str, float | str | bool]
    method: str | None = None


class RecommendationOut(BaseModel):
    message: str
    priority: Literal["LOW", "MEDIUM", "HIGH"]
    type: str
    timing_urgency: Literal["NOW", "SOON", "MONITOR"]
    details: dict[str, Any] = {}

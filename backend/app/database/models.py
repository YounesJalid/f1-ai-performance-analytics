from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

UTC = timezone.utc


def utc_now() -> datetime:
    return datetime.now(UTC)


class Race(Base):
    __tablename__ = "races"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    year: Mapped[int] = mapped_column(Integer, index=True)
    grand_prix: Mapped[str] = mapped_column(String(120), index=True)
    session_type: Mapped[str] = mapped_column(String(30), default="R")
    country: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    laps: Mapped[list["Lap"]] = relationship(back_populates="race")


class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    driver_number: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    code: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    full_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    team: Mapped[str | None] = mapped_column(String(120), nullable=True)


class Lap(Base):
    __tablename__ = "laps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id"), index=True)
    driver_code: Mapped[str] = mapped_column(String(10), index=True)
    lap_number: Mapped[int] = mapped_column(Integer, index=True)
    lap_time_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    sector1_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    sector2_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    sector3_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    compound: Mapped[str | None] = mapped_column(String(30), nullable=True)
    tyre_age: Mapped[float | None] = mapped_column(Float, nullable=True)
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pit_in: Mapped[bool] = mapped_column(Boolean, default=False)
    pit_out: Mapped[bool] = mapped_column(Boolean, default=False)

    race: Mapped[Race] = relationship(back_populates="laps")


class Telemetry(Base):
    __tablename__ = "telemetry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id"), index=True)
    driver_code: Mapped[str] = mapped_column(String(10), index=True)
    lap_number: Mapped[int] = mapped_column(Integer, index=True)
    timestamp_ms: Mapped[int] = mapped_column(Integer)
    distance: Mapped[float | None] = mapped_column(Float, nullable=True)
    speed: Mapped[float | None] = mapped_column(Float, nullable=True)
    throttle: Mapped[float | None] = mapped_column(Float, nullable=True)
    brake: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    rpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    drs: Mapped[int | None] = mapped_column(Integer, nullable=True)


class PitStop(Base):
    __tablename__ = "pitstops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id"), index=True)
    driver_code: Mapped[str] = mapped_column(String(10), index=True)
    lap_number: Mapped[int] = mapped_column(Integer)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)


class Weather(Base):
    __tablename__ = "weather"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int] = mapped_column(ForeignKey("races.id"), index=True)
    timestamp: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    air_temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    track_temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity: Mapped[float | None] = mapped_column(Float, nullable=True)
    pressure: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_speed: Mapped[float | None] = mapped_column(Float, nullable=True)
    rainfall: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int | None] = mapped_column(ForeignKey("races.id"), nullable=True, index=True)
    dataset: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    driver_code: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    prediction_type: Mapped[str] = mapped_column(String(50), index=True)
    input_features: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result: Mapped[dict] = mapped_column(JSON)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    race_id: Mapped[int | None] = mapped_column(ForeignKey("races.id"), nullable=True, index=True)
    driver_code: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    message: Mapped[str] = mapped_column(String(255))
    priority: Mapped[str] = mapped_column(String(20))
    type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.ml.predictors import predict_fatigue, predict_pitstop, predict_tyre_degradation, predict_weather
from app.schemas import CategoryPrediction, PitStopPrediction, PredictionRequest, WeatherPrediction
from app.services.prediction_history import save_prediction_history

router = APIRouter(tags=["predictions"])


@router.post("/pitstop-prediction", response_model=PitStopPrediction)
def pitstop_prediction(payload: PredictionRequest, db: Session = Depends(get_db)) -> dict:
    data = payload.model_dump()
    result = predict_pitstop(data)
    save_prediction_history(db, "pitstop", data, result)
    return result


@router.post("/tyre-degradation", response_model=CategoryPrediction)
def tyre_degradation(payload: PredictionRequest, db: Session = Depends(get_db)) -> dict:
    data = payload.model_dump()
    result = predict_tyre_degradation(data)
    save_prediction_history(db, "tyre_degradation", data, result)
    return result


@router.post("/fatigue-risk", response_model=CategoryPrediction)
def fatigue_risk(payload: PredictionRequest, db: Session = Depends(get_db)) -> dict:
    data = payload.model_dump()
    result = predict_fatigue(data)
    save_prediction_history(db, "driver_fatigue_overload", data, result)
    return result


@router.post("/weather-impact", response_model=WeatherPrediction)
def weather_impact(payload: PredictionRequest, db: Session = Depends(get_db)) -> dict:
    data = payload.model_dump()
    result = predict_weather(data)
    save_prediction_history(db, "weather_impact", data, result)
    return result

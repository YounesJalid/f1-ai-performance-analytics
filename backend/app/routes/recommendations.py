from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.ml.predictors import predict_fatigue, predict_pitstop, predict_tyre_degradation, predict_weather
from app.schemas import PredictionRequest, RecommendationOut
from app.services.recommendation_engine import build_recommendations
from app.services.prediction_history import save_prediction_history

router = APIRouter(tags=["recommendations"])


@router.post("/recommendations", response_model=list[RecommendationOut])
def recommendations(payload: PredictionRequest) -> list[dict]:
    return build_recommendations(payload.model_dump())


@router.post("/race-analysis")
def race_analysis(payload: PredictionRequest, db: Session = Depends(get_db)) -> dict:
    data = payload.model_dump()
    pitstop = predict_pitstop(data)
    tyre = predict_tyre_degradation(data)
    fatigue = predict_fatigue(data)
    weather = predict_weather(data)
    result = {
        "driver_code": payload.driver_code,
        "current_lap": payload.current_lap,
        "pitstop": pitstop,
        "tyre_degradation": tyre,
        "fatigue_risk": fatigue,
        "weather_impact": weather,
        "recommendations": build_recommendations(data),
    }
    save_prediction_history(db, "race_analysis", data, result)
    return result

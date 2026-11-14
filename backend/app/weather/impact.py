from app.services.feature_engineering import weather_features


def analyze_weather_impact(payload: dict) -> dict:
    features = weather_features(payload)
    score = features["weather_risk_score"]
    return {
        "risk_score": round(score, 2),
        "rainfall_impact": features["rainfall_impact"],
        "track_temp_effect": features["track_temp_effect"],
        "humidity_effect": features["humidity_effect"],
        "wind_effect": features["wind_effect"],
    }


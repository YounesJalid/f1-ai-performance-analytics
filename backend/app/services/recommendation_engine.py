from app.ml.predictors import predict_fatigue, predict_pitstop, predict_tyre_degradation, predict_weather


def build_recommendations(payload: dict) -> list[dict]:
    pit = predict_pitstop(payload)
    tyre = predict_tyre_degradation(payload)
    fatigue = predict_fatigue(payload)
    weather = predict_weather(payload)
    recommendations: list[dict] = []

    if pit["action"] == "PIT_NOW":
        recommendations.append({"message": "Box this lap", "priority": "HIGH", "type": "PITSTOP", "timing_urgency": "NOW", "details": pit})
    else:
        recommendations.append({"message": "Stay out", "priority": "MEDIUM", "type": "PITSTOP", "timing_urgency": "MONITOR", "details": pit})

    if tyre["category"] == "HIGH":
        recommendations.append({"message": "Tyre degradation is critical", "priority": "HIGH", "type": "TYRES", "timing_urgency": "SOON", "details": tyre})
    elif tyre["category"] == "LOW" and pit["action"] == "STAY_OUT":
        recommendations.append({"message": "Push now", "priority": "MEDIUM", "type": "PACE", "timing_urgency": "NOW", "details": tyre})

    if fatigue["category"] == "HIGH":
        recommendations.append({"message": "Reduce pace", "priority": "HIGH", "type": "FATIGUE", "timing_urgency": "NOW", "details": fatigue})
    elif fatigue["category"] == "MEDIUM":
        recommendations.append({"message": "Fatigue risk increasing", "priority": "MEDIUM", "type": "FATIGUE", "timing_urgency": "MONITOR", "details": fatigue})

    if weather["weather_strategy_risk_score"] > 0.65:
        recommendations.append({"message": "High weather risk: prepare a wet-weather strategy", "priority": "HIGH", "type": "WEATHER", "timing_urgency": "SOON", "details": weather})

    return recommendations


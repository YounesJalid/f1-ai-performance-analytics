"""Demo-only biometric estimates for Formula 1 overload analysis.

Real driver biometric streams such as heart rate and recovery data are not
publicly available from FastF1/OpenF1. These values are simulated from public
telemetry proxies for demonstration and must not be presented as medical data.
"""

from app.services.feature_engineering import stint_length_or_tyre_age


def simulate_biometrics(payload: dict) -> dict[str, float]:
    braking = float(payload.get("braking_intensity", 0.3))
    high_speed = float(payload.get("high_speed_exposure", 0.5))
    duration = min(float(payload.get("race_duration", 3600)) / 7200, 1.0)
    track_temp = float(payload.get("track_temperature", payload.get("air_temperature", 25)))
    humidity = float(payload.get("humidity", 50))
    degradation = max(float(payload.get("lap_time_delta", 0)), 0) + max(float(payload.get("speed_loss", 0)), 0) * 0.08
    stint = min(stint_length_or_tyre_age(payload) / 35, 1.0)

    heat_stress = min(1.0, max(track_temp - 30, 0) / 30 * 0.7 + max(humidity - 55, 0) / 45 * 0.3)
    physical_load = min(1.0, braking * 0.3 + high_speed * 0.25 + duration * 0.2 + heat_stress * 0.15 + stint * 0.1)
    recovery_need = min(1.0, physical_load * 0.65 + min(degradation / 3, 1) * 0.25 + stint * 0.1)
    heart_rate = 115 + physical_load * 55 + heat_stress * 15

    return {
        "heart_rate_estimate": round(heart_rate, 1),
        "heat_stress_index": round(heat_stress, 3),
        "physical_load_score": round(physical_load, 3),
        "recovery_need_score": round(recovery_need, 3),
    }


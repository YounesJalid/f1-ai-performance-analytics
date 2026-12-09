# Technical Report - Formula 1 AI Performance Optimization MVP

## Project Objective

The project adapts a general AI sports performance and injury-prevention brief to Formula 1. The backend helps analyze race performance, estimate strategic risks, and produce AI race engineer recommendations using open motorsport data.

## Why Formula 1

Formula 1 is suitable for this MVP because public telemetry and timing data are available through FastF1 and related open APIs. The sport also has clear performance variables: lap time, sectors, tyre age, compound, pit timing, weather, speed, throttle, braking, RPM, DRS, and race position.

## Data Sources

- FastF1: primary source for sessions, laps, telemetry, weather, timing, tyre compounds, and track status.
- OpenF1: optional helper for open race data integration.
- Ergast: optional historical source, but not required for the current MVP.

Collected datasets:

- `2024_monaco_r`
- `2024_silverstone_r`
- `2024_monza_r`
- `2023_bahrain_r`

## Preprocessing

The preprocessing pipeline standardizes FastF1 columns, converts time deltas to seconds, removes obvious lap-time outliers, fills missing telemetry values, and exports raw and cleaned CSV files under `backend/data`.

## Feature Engineering

The system creates features for:

- pit stop optimization: tyre age, lap delta, sector average, compound encoding, weather, gaps, performance drop
- tyre degradation: degradation rate, speed loss, consistency, wear index, compound decay
- driver fatigue and physical overload risk estimation: lap inconsistency, braking intensity, high-speed exposure, race duration, track temperature, humidity, performance degradation, tyre degradation, stint length
- weather impact: rainfall, track temperature, humidity, wind, weather risk score

## Pit Stop Optimization

The pit stop model (HistGradientBoosting) predicts whether a driver enters the pit lane on the next lap, using only information known at the end of the current lap. It is trained on real FastF1 pit entries from the 2024 season and evaluated with a GroupKFold split by Grand Prix and a temporal hold-out, against a per-compound tyre-age rule. Results are modest and reported in `docs/model_evaluation/pit_next_lap_report.md`. The suggested pit lap and the estimated performance gain are rule-based estimates, not model outputs.

## Tyre Degradation Prediction

The tyre score is a rule-based indicator (not a trained model) that classifies degradation as `LOW`, `MEDIUM`, or `HIGH` from tyre age, compound, speed loss and lap inconsistency. It is designed for dashboard-level strategy support, not as a race-team-grade tyre model.

## Driver Fatigue and Physical Overload Risk Estimation

This is not medical injury prediction. Real F1 biometric data such as heart rate, hydration, muscular load, and recovery status are not public. The MVP estimates overload risk using telemetry-derived proxy features and optional simulated biometric indicators for demo purposes.

Optional simulated indicators:

- `heart_rate_estimate`
- `heat_stress_index`
- `physical_load_score`
- `recovery_need_score`

These values are generated only for demonstration and should be clearly labeled as simulated.

## Weather Impact

Weather risk is estimated from rainfall, track temperature, humidity, and wind. The API returns a strategy risk score and a tyre strategy recommendation.

## Recommendation System

The recommendation engine combines the pit stop model with the rule-based scores to produce race engineer messages such as `Box this lap`, `Stay out`, `Push now`, `Reduce pace`, and `Fatigue risk increasing`.

## Database Architecture

SQLAlchemy models are defined for:

- races
- drivers
- laps
- telemetry
- pitstops
- weather
- predictions
- recommendations

SQLite is used by default for local development because the project must run without Docker/WSL2. PostgreSQL compatibility is preserved through SQLAlchemy and the `DATABASE_URL` setting.

## API Architecture

Main API endpoints:

- `GET /telemetry`
- `GET /laps`
- `GET /drivers`
- `GET /weather`
- `POST /pitstop-prediction`
- `POST /tyre-degradation`
- `POST /fatigue-risk`
- `POST /weather-impact`
- `POST /recommendations`
- `POST /race-analysis`

Prediction endpoints store history in the database when persistence is available.

## Limitations

- This is a university MVP, not a professional race strategy platform.
- The system does not perform medical-grade injury prediction.
- Fatigue and overload risk are estimated with public telemetry proxies.
- Simulated biometric values are demo-only and not real driver measurements.
- Tyre, overload and weather outputs are rule-based scores: public F1 datasets do not provide ground truth for them.

## Future Improvements

- Add real biometric data if legally and ethically available.
- Extend the pit stop model to more seasons (for example train on 2024, test on 2025).
- Persist all FastF1 data into SQL tables automatically after collection.
- Add richer weather forecasts and live timing integration.
- Add explainability views for feature importance and decision rationale.


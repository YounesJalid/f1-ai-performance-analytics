# Formula 1 AI Performance Optimization Backend

Backend-only MVP for collecting F1 data, processing telemetry, training simple ML models, and serving frontend-ready APIs.

## What It Includes

- FastAPI backend with OpenAPI docs at `/docs`
- FastF1 ingestion for laps, weather, and telemetry
- Optional OpenF1 helper service
- CSV raw and processed storage under `data/`
- SQLAlchemy models for races, drivers, laps, telemetry, pitstops, weather, predictions, and recommendations
- Simple ML models using RandomForest, DecisionTree, and LinearRegression
- Rule-based AI race engineer recommendations
- Telemetry frame generation for animated playback

## Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python scripts/create_db.py
uvicorn app.main:app --reload
```

API docs: `http://localhost:8000/docs`

For local development without Docker, use SQLite in `.env`:

```env
DATABASE_URL=sqlite:///./f1_ai.db
CORS_ORIGINS=["*"]
```

## Collect Historical Data

Examples using FastF1:

```bash
python scripts/collect_fastf1.py --year 2024 --grand-prix Monaco --session R
python scripts/collect_fastf1.py --year 2023 --grand-prix Silverstone --session R
python scripts/collect_fastf1.py --year 2022 --grand-prix Bahrain --session Q
```

This writes:

- raw data to `data/raw/<dataset>/`
- cleaned data to `data/processed/<dataset>/`
- telemetry playback frames to `data/processed/<dataset>/telemetry_frames_<DRIVER>.csv`

### Collect All Available F1 Data

Use the all-data collector for real FastF1 session data plus Jolpica/Ergast-compatible metadata and results:

```bash
python scripts/collect_all_f1_data.py --seasons 2024 2025 2026 --sessions R Q S
```

Collect one race:

```bash
python scripts/collect_all_f1_data.py --season 2024 --race Monaco --sessions R Q S
```

Regenerate only the processed index from already collected data:

```bash
python scripts/collect_all_f1_data.py --rebuild-index-only
```

The script writes:

- `data/raw/<dataset>/` for raw FastF1 telemetry, weather, laps, and Jolpica payloads
- `data/processed/<dataset>/laps.csv`
- `data/processed/<dataset>/weather.csv`
- `data/processed/<dataset>/training_frame.csv`
- `data/processed/<dataset>/telemetry_frames_<DRIVER>.csv`
- `data/processed/<dataset>/historical_replay.csv`
- `data/processed/<dataset>/metadata.json`
- `data/processed/index.json`

FastF1 telemetry collection can be slow. Full seasons with Race, Qualifying, and Sprint can take a long time and use significant disk space because car telemetry is collected per driver. The collector enables FastF1 caching, skips existing datasets by default, retries failed sessions, logs progress, and continues after errors.

Known limitations:

- 2026 appears only when FastF1/Jolpica provide data.
- Sprint exists only for sprint weekends.
- Historical replay uses real lap, timing, tyre, and position data. If exact multi-car GPS is unavailable, replay rows are labeled with `historical_replay_simulated_from_real_data: true`.
- Public data sources do not provide private biometric data.

## Train Models

```bash
python scripts/train_models.py --training-frame data/processed/2024_monaco_r/training_frame.csv
```

Models are saved in `data/models/`. If models are missing, the API uses realistic heuristic fallbacks so the frontend can still integrate.

To combine all processed datasets and train on the combined frame:

```bash
python scripts/combine_training_frames.py --processed-dir data/processed --output data/processed/combined_training_frame.csv
python scripts/train_models.py --training-frame data/processed/combined_training_frame.csv
```

To evaluate models for the final presentation:

```bash
python scripts/evaluate_models.py --training-frame data/processed/combined_training_frame.csv
```

Reports are written to `../docs/model_evaluation/`.

### Next-lap pit stop classifier

Trained on real pit entries from raw FastF1 race laps (local cache, read offline), evaluated by Grand Prix:

```bash
python scripts/build_pit_dataset.py --year 2024
python scripts/train_pit_model.py
```

This writes `data/processed/pit_next_lap_2024.csv`, the model `data/models/pit_next_lap_classifier.joblib`
and the report `../docs/model_evaluation/pit_next_lap_report.md`. Without the model file, `/pitstop-prediction`
falls back to a per-compound tyre-age rule. Optional request fields `total_laps`, `position`, `stint`,
`fresh_tyre`, `used_two_dry_compounds` and `safety_car` give the model more context.

## Import Processed Data To Database

```bash
python scripts/create_db.py
python scripts/import_processed_to_db.py --dataset 2024_monaco_r
```

## Run With Docker

```bash
cd backend
docker compose up --build
```

## Example Requests

Pit stop prediction:

```bash
curl -X POST http://localhost:8000/pitstop-prediction ^
  -H "Content-Type: application/json" ^
  -d "{\"driver_code\":\"VER\",\"current_lap\":24,\"tyre_age\":21,\"lap_time_delta\":1.4,\"average_sector_time\":31.2,\"tyre_compound\":\"MEDIUM\",\"track_temperature\":42,\"air_temperature\":31,\"humidity\":55,\"wind_speed\":5,\"rainfall\":false,\"gap_to_driver_ahead\":2.1,\"gap_to_driver_behind\":4.0,\"speed_loss\":4.0,\"braking_intensity\":0.5,\"high_speed_exposure\":0.7,\"race_duration\":4200,\"lap_inconsistency\":0.45}"
```

Recommendations:

```bash
curl -X POST http://localhost:8000/recommendations -H "Content-Type: application/json" -d @sample_payload.json
```

Telemetry playback:

```bash
curl "http://localhost:8000/telemetry?dataset=2024_monaco_r&driver_code=VER&limit=1000"
```

Data endpoints:

```bash
curl "http://localhost:8000/drivers?dataset=2024_monaco_r"
curl "http://localhost:8000/laps?dataset=2024_monaco_r&driver_code=VER"
curl "http://localhost:8000/weather?dataset=2024_monaco_r"
```

## API Endpoints

- `GET /health`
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
- `POST /ingest/fastf1`

## Notes

This is intentionally simple enough for a university MVP. The ML labels are derived from historical data heuristics because public F1 datasets do not provide direct labels such as driver fatigue or optimal strategy. Those heuristics are isolated in `app/ml/training.py` so they can be replaced with stronger labels later.

## Realism And Limitations

- This is not medical-grade injury prediction.
- Driver fatigue is framed as driver fatigue and physical overload risk estimation.
- Real F1 biometric data is not public, so the model uses telemetry-derived proxies.
- Optional biometric values are simulated for demo purposes only.
- The project uses historical open F1 data and is designed as a university MVP.

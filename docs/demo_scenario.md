# Demo Scenario - 2024 Monaco Grand Prix

## Goal

Demonstrate a Formula 1 AI race engineer assistant using the dataset `2024_monaco_r`.

## Steps

1. Start the backend:

```powershell
cd C:\MyWorkSpaceProject\f1-project\backend
uvicorn app.main:app --reload
```

2. Collect data if needed:

```powershell
python scripts/collect_fastf1.py --year 2024 --grand-prix Monaco --session R
```

3. Combine and train:

```powershell
python scripts/combine_training_frames.py --processed-dir data/processed --output data/processed/combined_training_frame.csv
python scripts/train_models.py --training-frame data/processed/combined_training_frame.csv
```

4. Import processed data into SQLite:

```powershell
python scripts/create_db.py
python scripts/import_processed_to_db.py --dataset 2024_monaco_r
```

5. Show drivers:

```text
GET /drivers?dataset=2024_monaco_r
```

6. Show laps:

```text
GET /laps?dataset=2024_monaco_r&driver_code=VER
```

7. Show telemetry animation:

```text
GET /telemetry?dataset=2024_monaco_r&driver_code=VER&limit=1000
```

8. Run race analysis:

```text
POST /race-analysis
```

Example payload:

```json
{
  "dataset": "2024_monaco_r",
  "driver_code": "VER",
  "current_lap": 24,
  "tyre_age": 21,
  "lap_time_delta": 1.4,
  "average_sector_time": 31.2,
  "tyre_compound": "MEDIUM",
  "track_temperature": 49.4,
  "air_temperature": 21.1,
  "humidity": 69,
  "wind_speed": 1.1,
  "rainfall": false,
  "gap_to_driver_ahead": 2.1,
  "gap_to_driver_behind": 4.0,
  "speed_loss": 4.0,
  "braking_intensity": 0.5,
  "high_speed_exposure": 0.7,
  "race_duration": 4200,
  "lap_inconsistency": 0.45,
  "stint_length": 21
}
```

## Presentation Story

The driver is deep into a stint at Monaco, a circuit where overtaking is difficult. The system combines lap-time degradation, tyre age, heat, braking load, and fatigue proxies. It recommends whether to box, stay out, push, or reduce pace.

## Frontend Consumption

The frontend should use telemetry frames for animation, lap/weather endpoints for charts, `/race-analysis` for dashboard cards, and `/recommendations` for voice engineer messages.


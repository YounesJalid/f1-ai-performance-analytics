# F1 AI Performance Analytics

Full-stack data & AI application for Formula 1 race analysis: telemetry, lap times, tyre strategy, pit stops, weather impact and AI race-engineer recommendations, built on public FastF1 data.

> Formula 1 module I built on my own during my AI / Data / Software internship at **Skills4Mind** (April to June 2026, remote), inside a team project on AI for sports performance and injury prevention.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

## What it does

- **Data pipeline**: collects FastF1 sessions (2023 Bahrain, 2024 and 2025 seasons, races and qualifying), cleans laps and telemetry with pandas/NumPy, builds features and stores them in SQLite (SQLAlchemy).
- **REST API (FastAPI)**: about 35 endpoints for seasons, sessions, laps, stints, pit stops, weather, gap charts, sector deltas, race trace, replay and telemetry comparison.
- **Pit stop model (scikit-learn)**: predicts whether a driver pits on the next lap, trained on real FastF1 pit entries and evaluated by Grand Prix against a tyre-age rule baseline.
- **Rule-based scores**: tyre degradation level, driver overload proxy and weather risk, computed with transparent, fixed formulas (not machine learning).
- **Race engineer messages**: recommendation engine combining the pit model with the rule-based scores.
- **Dashboard (React + TypeScript + Recharts)**: circuit map, telemetry charts (speed, throttle, brake, RPM, gear), tyre strategy, lap heatmap, gap chart, sector delta, historical replay, strategy simulator, driver comparison.

## Architecture

```text
FastF1 --> collection scripts --> preprocessing & feature engineering --> SQLite
                                              |
             pit stop classifier (scikit-learn, joblib) + rule-based scores
                                              |
React / Recharts dashboard <-- FastAPI (data, telemetry, predictions, recommendations)
```

```text
backend/
  app/
    routes/      data, telemetry, predictions, recommendations, ingestion
    services/    FastF1 ingestion, preprocessing, feature engineering, recommendation engine
    ml/          pit stop dataset, training/evaluation, predictors, model registry
    scoring/     rule-based tyre, overload and weather scores
    telemetry/   playback
    database/    SQLAlchemy models and session
  scripts/       data collection, DB import, pit model dataset and training
  tests/         pytest suite
frontend/
  src/components/  20+ visualisation components
docs/            technical report, state of the art, demo scenario, model evaluation
```

## Run it locally

```bash
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python scripts/collect_fastf1.py --year 2024 --grand-prix Monaco --session R
python scripts/import_processed_to_db.py
python scripts/build_pit_dataset.py --year 2024   # needs the 2024 races in the FastF1 cache
python scripts/train_pit_model.py
uvicorn app.main:app --reload     # API docs: http://127.0.0.1:8000/docs

# Frontend
cd frontend
npm install
npm run dev                       # uses http://127.0.0.1:8000 (override with VITE_API_BASE_URL)
```

A `Dockerfile` and `docker-compose.yml` are provided for the backend.

## Tests

```bash
cd backend
pytest -q
```

## Limits (honest scope)

- The **pit stop model** predicts a real event (pit entry on the next lap, FastF1 `PitInTime`), evaluated by Grand Prix on the 2024 season: see `docs/model_evaluation/pit_next_lap_report.md`. Its performance is modest (PR-AUC around 0.13 for a 3 % base rate).
- Public F1 data has **no ground-truth labels** for tyre degradation level, driver fatigue or weather strategy risk. These are therefore **rule-based scores** with hand-chosen weights (`backend/app/scoring/rules.py`), not trained or validated models.
- Driver overload risk is a telemetry-based proxy (braking intensity, lap inconsistency, heat, stint length). It is **not** medical injury prediction.
- This is an internship MVP for analysis and demonstration, not a race-team tool.

## Author

**Younes Jalid**, Bachelor student in Computer Science (AI specialisation), ECE Lyon. [LinkedIn](https://www.linkedin.com/in/younes-jalid-7444b2392)

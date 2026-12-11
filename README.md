# F1 AI Performance Analytics

[![CI](https://github.com/YounesJalid/f1-ai-performance-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/YounesJalid/f1-ai-performance-analytics/actions/workflows/ci.yml)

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

## Results: next-lap pit stop model

**Task.** For each driver at the end of lap *n*, predict whether they enter the pit lane at the end of lap *n+1*.
The label is the real FastF1 `PitInTime`; features only use information known at the end of lap *n*
(tyre age and compound, stint, position, gaps, recent pace, track status, weather).

**Data.** 24 races of the 2024 season, 25,283 driver-laps, 749 pit stops (2.96 % positives).

**Protocol.** Splits by Grand Prix (no race in both train and test), decision threshold chosen on the
training races only, fixed hyperparameters. Compared with a per-compound tyre-age rule.

| Model | PR-AUC (CV by GP) | Recall | F1 | PR-AUC (last 6 races) | Recall | F1 |
|---|---|---|---|---|---|---|
| Random classifier (= base rate) | 0.030 | | | 0.028 | | |
| Tyre-age rule (per compound) | 0.038 | 0.385 | 0.077 | 0.056 | 0.521 | 0.100 |
| Logistic regression | 0.080 | 0.284 | 0.153 | **0.133** | 0.331 | **0.238** |
| HistGradientBoosting (deployed) | **0.130** | 0.336 | **0.185** | 0.125 | 0.467 | 0.184 |

What this shows, honestly:

- The model ranks pit stops clearly better than the tyre-age rule and chance (ROC-AUC 0.81 vs 0.60 for the rule).
- It is **not** a reliable decision tool: at the chosen threshold it misses about 2 pit stops out of 3 and most
  alerts are false. Pit stops triggered by a safety car starting on the next lap cannot be anticipated.
- On the last 6 races, logistic regression is slightly better than the boosted model; the deployed model
  was chosen on the cross-validation results.

Full report: [`docs/model_evaluation/pit_next_lap_report.md`](docs/model_evaluation/pit_next_lap_report.md).
Tyre degradation, driver overload and weather risk are **rule-based scores**, not trained models.

### Replay with the pit probability

The historical replay shows, lap by lap, each driver's probability of entering the pits at the end of the lap
in progress. The deployed model was trained on every 2024 race, so its scores on those races would be in-sample
and too optimistic. The replay therefore uses **out-of-fold** scores: each race is scored by a model trained
without it, with the same 5-fold split by Grand Prix as the evaluation above (pooled, these scores give the same
PR-AUC of 0.130).

The panel highlights drivers above the threshold, marks the drivers who really pitted on that lap, and shows the
precision and recall of the alerts on the replayed race. These vary a lot from race to race: on 2024 Bahrain,
42 pit entries, 52 alerts, 13 correct (precision 25 %, recall 31 %); recall ranges from 8 % (Australia) to
83 % (United States). The probabilities are generated offline:

```bash
cd backend
python scripts/export_pit_probabilities.py   # needs data/processed/pit_next_lap_2024.csv
```

Only 2024 races are available: the 2025 races cannot be loaded from the offline FastF1 cache yet.

![Replay with pit probability](docs/screenshots/replay-pit-probability.png)

### OpenF1 as a data source (validated on past races, not live)

`app/ml/openf1_adapter.py` converts data from the free [OpenF1](https://openf1.org) API into FastF1-style
laps, so the pit features go through the same code. `scripts/compare_openf1_features.py` compares them with
the FastF1-built features on three 2024 races, with thresholds fixed before the comparison
([report](docs/model_evaluation/openf1_feature_parity.md)):

| Race | Rows matched | Pit stops (FastF1 / OpenF1) | Model scores, Spearman | Result |
|---|---|---|---|---|
| Bahrain | 1066 / 1066 | 42 / 42 | 0.997 | pass |
| Saudi Arabia (safety car) | 862 / 862 | 19 / 19 | 0.996 | pass |
| Canada (rain, safety cars) | 1207 / 1207 | 42 / 42 | 0.987 | fail: `gap_behind` 0.929 < 0.95 |

Canada fails because OpenF1 has no lap end time for a car's last lap before retiring, which distorts the gap
of the car ahead of it on two laps. The comparison also found two conversion errors (lap 1 time, stints
starting on the in-lap), fixed before the final run. Live use is **not** validated: during a session OpenF1
data arrives with delays and can be revised, which this comparison does not test.

## Screenshots

Fastest-lap telemetry with the circuit map (2024 Bahrain GP, Albon; real FastF1 car data):

![Telemetry](docs/screenshots/telemetry.png)

Strategy panels after an analysis (2024 Bahrain GP, Albon): the pit stop panel shows the model's probability of
pitting on the next lap; tyre, overload and weather panels are rule-based scores.

![Strategy panels](docs/screenshots/strategy-panels.png)

Tyre strategy (stints per driver, real FastF1 data, 2024 Bahrain GP):

![Tyre strategy](docs/screenshots/tyre-strategy.png)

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
python scripts/export_pit_probabilities.py        # out-of-fold pit probabilities for the replay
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
pytest -q            # 93 tests: data pipeline, pit dataset (label alignment, no future data),
                     # grouped evaluation, out-of-fold replay scores (no race scored by a model that saw it),
                     # OpenF1 client and adapter (recorded OpenF1 responses), live timing, rule-based scores,
                     # API routes.
                     # No network or FastF1 cache needed.
cd ../frontend
npm run lint         # ESLint, no rule disabled
npm run build        # TypeScript check + production build
```

All three run on every push (all branches) and pull request through GitHub Actions (`.github/workflows/ci.yml`).

## Limits (honest scope)

- The **pit stop model** predicts a real event (pit entry on the next lap, FastF1 `PitInTime`), evaluated by Grand Prix on the 2024 season: see `docs/model_evaluation/pit_next_lap_report.md`. Its performance is modest (PR-AUC around 0.13 for a 3 % base rate).
- Public F1 data has **no ground-truth labels** for tyre degradation level, driver fatigue or weather strategy risk. These are therefore **rule-based scores** with hand-chosen weights (`backend/app/scoring/rules.py`), not trained or validated models.
- Driver overload risk is a telemetry-based proxy (braking intensity, lap inconsistency, heat, stint length). It is **not** medical injury prediction.
- This is an internship MVP for analysis and demonstration, not a race-team tool.

## Author

**Younes Jalid**, Bachelor student in Computer Science (AI specialisation), ECE Lyon. [LinkedIn](https://www.linkedin.com/in/younes-jalid-7444b2392)

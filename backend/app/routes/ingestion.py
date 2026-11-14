from fastapi import APIRouter, BackgroundTasks, Query

from app.services.fastf1_ingestion import FastF1IngestionService

router = APIRouter(tags=["ingestion"])


@router.post("/ingest/fastf1")
def ingest_fastf1(background_tasks: BackgroundTasks, year: int, grand_prix: str, session_type: str = "R") -> dict:
    service = FastF1IngestionService()
    background_tasks.add_task(service.collect_session, year, grand_prix, session_type)
    return {
        "status": "queued",
        "message": "Data collection queued. Refresh the dashboard after the task completes.",
        "year": year,
        "grand_prix": grand_prix,
        "session_type": session_type,
    }


@router.post("/collect-session")
def collect_session(
    background_tasks: BackgroundTasks,
    season: int = Query(..., ge=2024, le=2026),
    race: str = Query(..., description="Grand Prix name, e.g. Monaco"),
    session: str = Query("R", pattern="^(R|Q|S)$"),
) -> dict:
    service = FastF1IngestionService()
    background_tasks.add_task(service.collect_session, season, race, session)
    return {
        "status": "queued",
        "message": "Data collection queued. Refresh the dashboard after the task completes.",
        "season": season,
        "race": race,
        "session": session,
    }

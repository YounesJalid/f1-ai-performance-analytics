import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import models  # noqa: F401
from app.database.session import Base, engine
from app.routes import data, ingestion, predictions, recommendations, telemetry


settings = get_settings()
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    description="Backend APIs for Formula 1 telemetry, strategy prediction, and race engineer recommendations.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(data.router)
app.include_router(telemetry.router)
app.include_router(predictions.router)
app.include_router(recommendations.router)
app.include_router(ingestion.router)


@app.on_event("startup")
def startup() -> None:
    try:
        Base.metadata.create_all(bind=engine)
    except Exception as exc:
        logger.warning("Database initialization skipped: %s", exc)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}

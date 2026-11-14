from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import Prediction
from app.database.session import Base
from app.services.prediction_history import save_prediction_history


def test_prediction_history_saves_to_database(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'history.db'}", connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        save_prediction_history(
            db,
            "pitstop",
            {"dataset": "2024_monaco_r", "driver_code": "VER", "current_lap": 24},
            {"action": "PIT_NOW", "confidence": 0.91},
        )
        saved = db.query(Prediction).one()
        assert saved.dataset == "2024_monaco_r"
        assert saved.driver_code == "VER"
        assert saved.score == 0.91


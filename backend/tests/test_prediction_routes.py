import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base, get_db
from app.main import app
from app.ml.predictors import predict_fatigue
from app.services.biometrics import simulate_biometrics

# Minimal request: optional fields such as stint_length are not sent.
MINIMAL_PAYLOAD = {"driver_code": "VER", "current_lap": 24, "tyre_age": 21}


@pytest.fixture
def client(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'routes.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)

    def override_get_db():
        with SessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)


@pytest.mark.parametrize("route", ["/recommendations", "/fatigue-risk", "/pitstop-prediction", "/tyre-degradation", "/weather-impact"])
def test_prediction_routes_accept_minimal_payload(client, route) -> None:
    response = client.post(route, json=MINIMAL_PAYLOAD)
    assert response.status_code == 200, response.text


def test_missing_stint_length_falls_back_to_tyre_age() -> None:
    explicit = predict_fatigue({**MINIMAL_PAYLOAD, "stint_length": 21})
    missing = predict_fatigue({**MINIMAL_PAYLOAD, "stint_length": None})
    assert missing["factors"]["stint_length"] == 21
    assert missing["score"] == explicit["score"]
    assert simulate_biometrics({**MINIMAL_PAYLOAD, "stint_length": None}) == simulate_biometrics({**MINIMAL_PAYLOAD, "stint_length": 21})

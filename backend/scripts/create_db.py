try:
    import _path  # noqa: F401
except ModuleNotFoundError:
    import scripts._path  # noqa: F401

from app.database import models  # noqa: F401
from app.database.session import Base, engine
from sqlalchemy import inspect, text


def _add_missing_prediction_columns() -> None:
    inspector = inspect(engine)
    if "predictions" not in inspector.get_table_names():
        return
    existing = {column["name"] for column in inspector.get_columns("predictions")}
    statements = {
        "dataset": "ALTER TABLE predictions ADD COLUMN dataset VARCHAR(120)",
        "input_features": "ALTER TABLE predictions ADD COLUMN input_features JSON",
        "score": "ALTER TABLE predictions ADD COLUMN score FLOAT",
    }
    with engine.begin() as connection:
        for column, statement in statements.items():
            if column not in existing:
                connection.execute(text(statement))


def main() -> None:
    Base.metadata.create_all(bind=engine)
    _add_missing_prediction_columns()
    print("Database tables created.")


if __name__ == "__main__":
    main()

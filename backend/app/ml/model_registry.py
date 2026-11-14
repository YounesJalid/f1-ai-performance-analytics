from pathlib import Path
from typing import Any

import joblib

from app.config import get_settings
from app.utils.files import ensure_dir


def model_path(name: str) -> Path:
    settings = get_settings()
    return ensure_dir(settings.model_dir) / f"{name}.joblib"


def save_model(name: str, model: Any) -> Path:
    path = model_path(name)
    joblib.dump(model, path)
    return path


def load_model(name: str) -> Any | None:
    path = model_path(name)
    if not path.exists():
        return None
    return joblib.load(path)


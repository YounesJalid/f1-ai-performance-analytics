import pandas as pd
import requests


OPENF1_BASE_URL = "https://api.openf1.org/v1"


def fetch_openf1(endpoint: str, **params: object) -> pd.DataFrame:
    response = requests.get(f"{OPENF1_BASE_URL}/{endpoint}", params=params, timeout=30)
    response.raise_for_status()
    return pd.DataFrame(response.json())


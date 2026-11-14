import argparse
from pathlib import Path

try:
    import _path  # noqa: F401
except ModuleNotFoundError:
    import scripts._path  # noqa: F401
import pandas as pd

from app.ml.training import train_from_frame


def main() -> None:
    parser = argparse.ArgumentParser(description="Train F1 strategy ML models from a processed training frame.")
    parser.add_argument("--training-frame", required=True, help="Path to data/processed/<dataset>/training_frame.csv")
    args = parser.parse_args()

    df = pd.read_csv(Path(args.training_frame))
    saved = train_from_frame(df)
    print(saved)


if __name__ == "__main__":
    main()

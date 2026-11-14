import argparse
from pathlib import Path

try:
    import _path  # noqa: F401
except ModuleNotFoundError:
    import scripts._path  # noqa: F401
import pandas as pd


def main() -> None:
    parser = argparse.ArgumentParser(description="Combine all processed FastF1 training frames into one CSV.")
    parser.add_argument("--processed-dir", default="data/processed")
    parser.add_argument("--output", default="data/processed/combined_training_frame.csv")
    args = parser.parse_args()

    processed_dir = Path(args.processed_dir)
    frames = []
    for path in sorted(processed_dir.glob("*/training_frame.csv")):
        df = pd.read_csv(path)
        df["dataset"] = path.parent.name
        frames.append(df)

    if not frames:
        raise FileNotFoundError(f"No training_frame.csv files found under {processed_dir}")

    combined = pd.concat(frames, ignore_index=True, sort=False)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output, index=False)
    print({"output": str(output), "rows": int(len(combined)), "datasets": len(frames)})


if __name__ == "__main__":
    main()

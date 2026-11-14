import argparse

try:
    import _path  # noqa: F401
except ModuleNotFoundError:
    import scripts._path  # noqa: F401

from app.services.fastf1_ingestion import FastF1IngestionService


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect FastF1 race/session data.")
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--grand-prix", required=True, help='Grand Prix name, e.g. "Monaco"')
    parser.add_argument("--session", default="R", help="FastF1 session type: R, Q, FP1, FP2, FP3, S")
    args = parser.parse_args()

    result = FastF1IngestionService().collect_session(args.year, args.grand_prix, args.session)
    print(result)


if __name__ == "__main__":
    main()

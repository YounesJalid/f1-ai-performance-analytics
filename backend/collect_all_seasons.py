#!/usr/bin/env python3
"""
collect_all_seasons.py
======================
Run this once to collect real F1 data via FastF1 for 2024, 2025, 2026.

Usage:
    cd backend
    python collect_all_seasons.py

Options (env vars):
    SEASONS=2024,2025         comma-separated years (default: 2024,2025)
    SESSIONS=R,Q              comma-separated session codes (default: R,Q)
    DRY_RUN=1                 print what would be collected without doing it

FastF1 downloads from the F1 CDN — run on a machine with internet access.
Already-collected datasets are skipped (idempotent).
"""

import os
import sys
import time
from pathlib import Path

# Ensure backend/ is on the Python path
BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

# ── F1 race calendar ────────────────────────────────────────────────────────
# Complete F1 calendar: races that exist per season.
# Sprint weekend races are flagged with sprint=True.
# Update this list when new seasons are announced.

F1_CALENDAR: dict[int, list[dict]] = {
    2024: [
        {"name": "Bahrain", "sprint": False},
        {"name": "Saudi Arabia", "sprint": False},
        {"name": "Australia", "sprint": False},
        {"name": "Japan", "sprint": False},
        {"name": "China", "sprint": True},
        {"name": "Miami", "sprint": True},
        {"name": "Emilia Romagna", "sprint": False},
        {"name": "Monaco", "sprint": False},
        {"name": "Canada", "sprint": False},
        {"name": "Spain", "sprint": False},
        {"name": "Austria", "sprint": True},
        {"name": "Great Britain", "sprint": False},
        {"name": "Hungary", "sprint": False},
        {"name": "Belgium", "sprint": False},
        {"name": "Netherlands", "sprint": False},
        {"name": "Italy", "sprint": False},
        {"name": "Azerbaijan", "sprint": False},
        {"name": "Singapore", "sprint": False},
        {"name": "United States", "sprint": True},
        {"name": "Mexico City", "sprint": False},
        {"name": "São Paulo", "sprint": True},
        {"name": "Las Vegas", "sprint": False},
        {"name": "Qatar", "sprint": True},
        {"name": "Abu Dhabi", "sprint": False},
    ],
    2025: [
        {"name": "Australia", "sprint": False},
        {"name": "China", "sprint": True},
        {"name": "Japan", "sprint": False},
        {"name": "Bahrain", "sprint": False},
        {"name": "Saudi Arabia", "sprint": False},
        {"name": "Miami", "sprint": True},
        {"name": "Emilia Romagna", "sprint": False},
        {"name": "Monaco", "sprint": False},
        {"name": "Spain", "sprint": False},
        {"name": "Canada", "sprint": False},
        {"name": "Austria", "sprint": True},
        {"name": "Great Britain", "sprint": False},
        {"name": "Belgium", "sprint": True},
        {"name": "Hungary", "sprint": False},
        {"name": "Netherlands", "sprint": False},
        {"name": "Italy", "sprint": False},
        {"name": "Azerbaijan", "sprint": False},
        {"name": "Singapore", "sprint": False},
        {"name": "United States", "sprint": True},
        {"name": "Mexico City", "sprint": False},
        {"name": "São Paulo", "sprint": True},
        {"name": "Las Vegas", "sprint": False},
        {"name": "Qatar", "sprint": True},
        {"name": "Abu Dhabi", "sprint": False},
    ],
    2026: [
        # 2026 calendar TBC — only add confirmed races here
        {"name": "Australia", "sprint": False},
        {"name": "China", "sprint": False},
        {"name": "Bahrain", "sprint": False},
        {"name": "Saudi Arabia", "sprint": False},
        {"name": "Japan", "sprint": False},
        {"name": "Miami", "sprint": False},
        {"name": "Monaco", "sprint": False},
        {"name": "Spain", "sprint": False},
        {"name": "Canada", "sprint": False},
        {"name": "Great Britain", "sprint": False},
        {"name": "Austria", "sprint": False},
        {"name": "Hungary", "sprint": False},
        {"name": "Belgium", "sprint": False},
        {"name": "Netherlands", "sprint": False},
        {"name": "Italy", "sprint": False},
        {"name": "Singapore", "sprint": False},
        {"name": "United States", "sprint": False},
        {"name": "Mexico City", "sprint": False},
        {"name": "São Paulo", "sprint": False},
        {"name": "Las Vegas", "sprint": False},
        {"name": "Abu Dhabi", "sprint": False},
    ],
}


def _dataset_name(year: int, gp: str, session_type: str) -> str:
    slug = (
        gp.lower()
        .replace("grand prix", "")
        .replace("&", "and")
        .replace("-", " ")
        .strip()
        .replace(" ", "_")
    )
    return f"{year}_{slug}_{session_type.lower()}"


def already_collected(processed_dir: Path, dataset: str) -> bool:
    return (processed_dir / dataset / "laps.csv").exists()


def collect(service, year: int, gp: str, session_type: str, processed_dir: Path, dry_run: bool) -> str:
    dataset = _dataset_name(year, gp, session_type)
    if already_collected(processed_dir, dataset):
        return f"  SKIP  {dataset} (already collected)"
    if dry_run:
        return f"  DRY   {dataset}"
    try:
        service.collect_session(year, gp, session_type)
        return f"  OK    {dataset}"
    except Exception as exc:
        return f"  FAIL  {dataset}  ({exc})"


def main() -> None:
    from app.config import get_settings
    from app.services.fastf1_ingestion import FastF1IngestionService

    settings = get_settings()
    processed_dir = Path(settings.processed_data_dir)

    seasons_env = os.environ.get("SEASONS", "2024,2025")
    sessions_env = os.environ.get("SESSIONS", "R,Q")
    dry_run = bool(os.environ.get("DRY_RUN", ""))

    seasons = [int(y.strip()) for y in seasons_env.split(",") if y.strip()]
    session_codes = [s.strip().upper() for s in sessions_env.split(",") if s.strip()]

    print(f"F1 Data Collection")
    print(f"  Seasons  : {seasons}")
    print(f"  Sessions : {session_codes}")
    print(f"  Dry run  : {dry_run}")
    print()

    service = None if dry_run else FastF1IngestionService()

    for year in seasons:
        calendar = F1_CALENDAR.get(year, [])
        if not calendar:
            print(f"[{year}] No calendar defined — skipping.")
            continue
        print(f"[{year}] {len(calendar)} races in calendar")
        for race in calendar:
            gp = race["name"]
            has_sprint = race["sprint"]
            for session_type in session_codes:
                if session_type == "S" and not has_sprint:
                    continue  # no sprint weekend, skip
                msg = collect(service, year, gp, session_type, processed_dir, dry_run)
                print(msg)
                if not dry_run and not msg.startswith("  SKIP"):
                    time.sleep(1)  # be polite to the FastF1 CDN
        print()

    print("Done.")


if __name__ == "__main__":
    main()

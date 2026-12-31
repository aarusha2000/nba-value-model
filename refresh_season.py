"""
Refresh this season's NBA.com data without pulling the older seasons again.

Run on your laptop from the nba-value-model folder, any time after 3 AM Eastern:
    python refresh_season.py

Past seasons don't change, so this only asks NBA.com for 2026-27 (about 40 requests).
If a request fails, the old file stays in place.
Output: seven updated CSVs, copied to nba_raw/upload so they're easy to upload together.
"""

import runpy
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import pull_defense
import pull_game_logs
import pull_lineups
import pull_nba_data

NOW = "2026-27"
RAW = Path("nba_raw")
UPLOAD = RAW / "upload"
FILES = ["player_base", "player_advanced", "team_standings", "player_bio", "game_logs", "defense", "lineups"]


def refresh_table(name):
    """Swap this season's rows in one of the season-stats files."""
    new = pull_nba_data.fetch(lambda: pull_nba_data.DATASETS[name](NOW), f"{name} {NOW}")
    if new is None or new.empty:
        sys.exit(f"{name}: no data came back. Nothing was changed in that file. Try again later.")
    new.insert(0, "SEASON", NOW)
    path = RAW / f"{name}.csv"
    old = pd.read_csv(path)
    pd.concat([old[old["SEASON"] != NOW], new], ignore_index=True).to_csv(path, index=False)
    print(f"{name}: {len(new)} rows for {NOW}")


def refresh_game_logs(today):
    """Pull this season's games, leaving out today's because some may not be finished."""
    new = pull_game_logs.pull_season(NOW)
    if new is None or new.empty:
        sys.exit("game_logs: no data came back. Nothing was changed. Try again later.")
    new = new[[c for c in pull_game_logs.KEEP if c in new.columns]].copy()
    new = new[new["GAME_DATE"].astype(str).str[:10] < today]
    unfinished = new["WL"].isna().sum()
    if unfinished:
        sys.exit(f"game_logs: {unfinished} rows have no final result yet. Nothing was changed. Try again later.")
    new.insert(0, "SEASON", NOW)
    new.to_csv(pull_game_logs.SEASON_DIR / f"game_logs_{NOW}.csv", index=False)
    print(f"game_logs: {new['GAME_ID'].nunique()} games, through {new['GAME_DATE'].astype(str).str[:10].max()}")
    pull_game_logs.main()


def repull(module, pattern):
    """Set this season's files aside, pull them again, and put back any that failed."""
    aside = []
    for path in module.PART_DIR.glob(pattern):
        aside.append((path, path.rename(path.with_suffix(".old"))))
    try:
        module.main()
    finally:
        missing = 0
        for path, old in aside:
            if path.exists():
                old.unlink()
            else:
                old.rename(path)
                missing += 1
    if missing:
        print(f"{missing} files didn't update, so I kept the old ones")
        module.main()                                      # rebuild the combined file with them included


def main():
    clock = datetime.now(ZoneInfo("America/New_York"))
    if clock.hour < 3:
        sys.exit("Last night's games may still be going. Run this after 3 AM Eastern.")

    refresh_game_logs(str(clock.date()))
    for name in ["player_base", "player_advanced", "team_standings"]:
        refresh_table(name)
    runpy.run_path("fix_player_bio.py")                    # adds heights for anyone who just debuted
    repull(pull_defense, f"defense_*_{NOW}.csv")
    repull(pull_lineups, f"lineups_{NOW}_*.csv")

    UPLOAD.mkdir(exist_ok=True)
    for name in FILES:
        shutil.copy(RAW / f"{name}.csv", UPLOAD / f"{name}.csv")
    print(f"\nDONE. Upload all {len(FILES)} files in nba_raw/upload to the raw volume.")


if __name__ == "__main__":
    main()

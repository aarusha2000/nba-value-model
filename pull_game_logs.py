"""
Pull every player's game-by-game log for 2015-16 through 2026-27 from NBA.com.

Run on your laptop from the nba-value-model folder (NBA.com blocks cloud servers).

Why: the season stats list each player under ONE team, even if he was traded.
Game logs show which team he played for in each game, so later we can find:
  1. each player's opening-night team (for a fair comparison with Vegas), and
  2. how many minutes he played for each team (for the team wins model).

One request per season returns every player-game that season (~25,000 rows).
Output: nba_raw/game_logs.csv
"""

import time
from pathlib import Path

import pandas as pd
from nba_api.stats.endpoints import leaguegamelog

SEASONS = [f"{y}-{str(y + 1)[-2:]}" for y in range(2015, 2027)]
KEEP = ["PLAYER_ID", "PLAYER_NAME", "TEAM_ID", "TEAM_ABBREVIATION",
        "GAME_ID", "GAME_DATE", "MATCHUP", "WL", "MIN", "PLUS_MINUS"]
PAUSE = 2.0
TIMEOUT = 90          # these responses are large, so allow extra time
OUT_DIR = Path("nba_raw")
SEASON_DIR = OUT_DIR / "game_logs_by_season"
SEASON_DIR.mkdir(parents=True, exist_ok=True)


def pull_season(season):
    """All player-game rows for one regular season, or None after 3 failed tries."""
    for attempt in range(1, 4):
        try:
            df = leaguegamelog.LeagueGameLog(
                season=season,
                season_type_all_star="Regular Season",
                player_or_team_abbreviation="P",      # "P" = one row per player per game
                timeout=TIMEOUT,
            ).get_data_frames()[0]
            time.sleep(PAUSE)
            return df
        except Exception as err:
            wait = PAUSE * attempt * 5
            print(f"  attempt {attempt} failed ({err}). Waiting {wait:.0f}s")
            time.sleep(wait)
    return None


def main():
    for season in SEASONS:
        path = SEASON_DIR / f"game_logs_{season}.csv"
        if path.exists():
            print(f"{season}: already saved, skipping")
            continue
        df = pull_season(season)
        if df is None or df.empty:
            print(f"{season}: FAILED, not saved. Rerun the script to retry.")
            continue
        df = df[[c for c in KEEP if c in df.columns]].copy()
        df.insert(0, "SEASON", season)
        df.to_csv(path, index=False)
        print(f"{season}: {len(df):,} player-games, {df['GAME_ID'].nunique():,} games (saved)")

    files = sorted(SEASON_DIR.glob("game_logs_*.csv"))
    if files:
        out = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
        out_path = OUT_DIR / "game_logs.csv"
        out.to_csv(out_path, index=False)
        print(f"\nsaved {out_path} ({len(out):,} rows from {len(files)} of {len(SEASONS)} seasons)")


if __name__ == "__main__":
    main()

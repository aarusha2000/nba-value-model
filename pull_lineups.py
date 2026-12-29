"""
Pull every five-man lineup for every team, 2015-16 through 2026-27, from NBA.com.

Run on your laptop from the nba-value-model folder (NBA.com blocks cloud servers).

Why: a player's on/off number depends on who shares the floor with him. Each lineup
row says which five played together, for how long, and by how much they outscored
opponents. With thousands of those, a regression can split the credit between them.

One request per team per season (360 total). Safe to stop and rerun: it skips finished files.
Output: nba_raw/lineups.csv
"""

import time
from pathlib import Path

import pandas as pd
from nba_api.stats.endpoints import leaguedashlineups
from nba_api.stats.static import teams

SEASONS = [f"{y}-{str(y + 1)[-2:]}" for y in range(2015, 2027)]
KEEP = ["GROUP_ID", "TEAM_ID", "TEAM_ABBREVIATION", "GP", "MIN", "PLUS_MINUS"]
PAUSE = 2.0
OUT_DIR = Path("nba_raw")
PART_DIR = OUT_DIR / "lineups_by_team"
PART_DIR.mkdir(parents=True, exist_ok=True)


def pull(season, team_id):
    """Every five-man lineup for one team in one season, or None after 3 failed tries."""
    for attempt in range(1, 4):
        try:
            df = leaguedashlineups.LeagueDashLineups(
                season=season,
                team_id_nullable=team_id,
                group_quantity="5",
                per_mode_detailed="Totals",
                season_type_all_star="Regular Season",
                timeout=90,
            ).get_data_frames()[0]
            time.sleep(PAUSE)
            return df
        except Exception as err:
            wait = PAUSE * attempt * 5
            print(f"  attempt {attempt} failed ({err}). Waiting {wait:.0f}s")
            time.sleep(wait)
    return None


def main():
    all_teams = teams.get_teams()
    for season in SEASONS:
        minutes, lineups, done, biggest = 0, 0, 0, 0
        for team in all_teams:
            path = PART_DIR / f"lineups_{season}_{team['id']}.csv"
            if path.exists():
                df = pd.read_csv(path)
            else:
                df = pull(season, team["id"])
                if df is None or df.empty:
                    print(f"{season} {team['abbreviation']}: NO DATA, rerun later to retry")
                    continue
                df = df[KEEP].copy()
                df.insert(0, "SEASON", season)
                df.to_csv(path, index=False)
            minutes, lineups, done = minutes + df["MIN"].sum(), lineups + len(df), done + 1
            biggest = max(biggest, len(df))
        if done:
            print(f"{season}: {done}/30 teams, {lineups:,} lineups, {minutes / done:,.0f} minutes per team, most in one team {biggest}")

    files = sorted(PART_DIR.glob("lineups_*.csv"))
    if files:
        everything = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
        everything.to_csv(OUT_DIR / "lineups.csv", index=False)
        print(f"\nsaved nba_raw/lineups.csv ({len(everything):,} rows from {len(files)} of 360 files)")


if __name__ == "__main__":
    main()

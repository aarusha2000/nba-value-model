"""
Day 2: pull raw NBA data to your laptop.

Run this on YOUR computer, not in Databricks. stats.nba.com blocks most
cloud servers, so the data has to come from a home internet connection.

Output: a folder called nba_raw/ with one CSV per dataset. Each CSV holds
every season stacked together, with a SEASON column added.
"""

import time
from pathlib import Path

import pandas as pd
from nba_api.stats.endpoints import (
    leaguedashplayerstats,
    leaguestandingsv3,
    playerindex,
)

# 2015-16 through 2026-27 (2026-27 is in progress; we use it for projections)
SEASONS = [f"{y}-{str(y + 1)[-2:]}" for y in range(2015, 2027)]
OUT_DIR = Path("nba_raw")
OUT_DIR.mkdir(exist_ok=True)

PAUSE = 1.5      # seconds between requests so the NBA site doesn't throttle us
TIMEOUT = 60     # seconds to wait for a response
RETRIES = 3


def fetch(make_request, label):
    """Call an endpoint with retries. make_request returns a DataFrame."""
    for attempt in range(1, RETRIES + 1):
        try:
            df = make_request()
            time.sleep(PAUSE)
            return df
        except Exception as err:  # network errors, timeouts, bad responses
            wait = PAUSE * attempt * 3
            print(f"  {label}: attempt {attempt} failed ({err}). Waiting {wait:.0f}s")
            time.sleep(wait)
    print(f"  {label}: gave up after {RETRIES} attempts")
    return None


def player_stats(season, measure):
    """Season totals per player. measure = 'Base' or 'Advanced'."""
    return leaguedashplayerstats.LeagueDashPlayerStats(
        season=season,
        measure_type_detailed_defense=measure,
        per_mode_detailed="Totals",
        season_type_all_star="Regular Season",
        timeout=TIMEOUT,
    ).get_data_frames()[0]


def standings(season):
    """Team wins and losses for the regular season."""
    return leaguestandingsv3.LeagueStandingsV3(
        season=season,
        season_type="Regular Season",
        timeout=TIMEOUT,
    ).get_data_frames()[0]


def player_bio(season):
    """Position, height, weight, draft info for every player that season."""
    return playerindex.PlayerIndex(
        season=season,
        historical_nullable="0",
        timeout=TIMEOUT,
    ).get_data_frames()[0]


DATASETS = {
    "player_base": lambda s: player_stats(s, "Base"),
    "player_advanced": lambda s: player_stats(s, "Advanced"),
    "team_standings": standings,
    "player_bio": player_bio,
}


def main():
    for name, request in DATASETS.items():
        print(f"\n== {name} ==")
        frames = []
        for season in SEASONS:
            df = fetch(lambda: request(season), f"{name} {season}")
            if df is None or df.empty:
                continue
            df.insert(0, "SEASON", season)
            frames.append(df)
            print(f"  {season}: {len(df)} rows")
        if frames:
            out = pd.concat(frames, ignore_index=True)
            path = OUT_DIR / f"{name}.csv"
            out.to_csv(path, index=False)
            print(f"  saved {path} ({len(out)} rows, {out.shape[1]} columns)")


if __name__ == "__main__":
    main()

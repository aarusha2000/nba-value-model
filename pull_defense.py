"""
Pull defensive tracking data from NBA.com: how opponents shoot when each player
is the closest defender, overall and within 6 feet of the rim.

Run on your laptop from the nba-value-model folder (NBA.com blocks cloud servers).
Output: nba_raw/defense.csv, one row per player, per season, per category.
"""

import time
from pathlib import Path

import pandas as pd
from nba_api.stats.endpoints import leaguedashptdefend

SEASONS = [f"{y}-{str(y + 1)[-2:]}" for y in range(2015, 2027)]
CATEGORIES = {"overall": "Overall", "rim": "Less Than 6Ft"}
PAUSE = 2.0
OUT_DIR = Path("nba_raw")
PART_DIR = OUT_DIR / "defense_by_season"
PART_DIR.mkdir(parents=True, exist_ok=True)


def pull(season, category):
    """One season and category, or None after 3 failed tries."""
    for attempt in range(1, 4):
        try:
            df = leaguedashptdefend.LeagueDashPtDefend(
                season=season,
                defense_category=category,
                per_mode_simple="Totals",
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


def tidy(df, season, label):
    """Same column names for both categories. The rim table names its columns differently."""
    cols = list(df.columns)
    made = next(c for c in cols if c in ("D_FGM", "FGM_LT_06"))
    att = next(c for c in cols if c in ("D_FGA", "FGA_LT_06"))
    normal = next(c for c in cols if c in ("NORMAL_FG_PCT", "NS_LT_06_PCT"))
    return pd.DataFrame({
        "SEASON": season,
        "CATEGORY": label,
        "PLAYER_ID": df["CLOSE_DEF_PERSON_ID"],
        "PLAYER_NAME": df["PLAYER_NAME"],
        "SHOTS_DEFENDED": df[att],
        "SHOTS_MADE": df[made],
        "NORMAL_FG_PCT": df[normal],
    })


def main():
    for season in SEASONS:
        for label, category in CATEGORIES.items():
            path = PART_DIR / f"defense_{label}_{season}.csv"
            if path.exists():
                print(f"{season} {label}: already saved, skipping")
                continue
            df = pull(season, category)
            if df is None or df.empty:
                print(f"{season} {label}: NO DATA, not saved")
                continue
            try:
                out = tidy(df, season, label)
            except (StopIteration, KeyError):
                print(f"{season} {label}: unexpected columns: {list(df.columns)}")
                return
            out.to_csv(path, index=False)
            print(f"{season} {label}: {len(out)} players (saved)")

    files = sorted(PART_DIR.glob("defense_*.csv"))
    if files:
        everything = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
        everything.to_csv(OUT_DIR / "defense.csv", index=False)
        print(f"\nsaved nba_raw/defense.csv ({len(everything):,} rows from {len(files)} of 24 files)")


if __name__ == "__main__":
    main()

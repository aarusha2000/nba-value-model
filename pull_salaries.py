"""
Day 2: pull NBA player salaries from ESPN, 2015-16 through 2026-27.

Run on your laptop from the nba-value-model folder (same as pull_nba_data.py).

ESPN lists salaries 40 players per page, about 12 pages per season.
URL pattern: https://www.espn.com/nba/salaries/_/year/2024/page/2
"year/2024" means the 2023-24 season (ESPN uses the year the season ENDS).

Output: nba_raw/salaries.csv with columns
SEASON, PLAYER_NAME_ESPN, POSITION_ESPN, TEAM_ESPN, SALARY

ESPN has no NBA.com player IDs, so these rows get matched to the stats
by player NAME later, in the silver layer.
"""

import time
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

END_YEARS = range(2016, 2028)          # 2016 -> "2015-16", ..., 2027 -> "2026-27"
MAX_PAGES = 20                          # safety stop; real seasons need ~12-15
PAUSE = 2.0                             # seconds between requests, to be polite
HEADERS = {"User-Agent": "Mozilla/5.0 (personal NBA data project)"}
OUT_DIR = Path("nba_raw")
OUT_DIR.mkdir(exist_ok=True)


def season_label(end_year):
    """2024 -> '2023-24', matching the SEASON format in the NBA.com data."""
    return f"{end_year - 1}-{str(end_year)[-2:]}"


def page_url(end_year, page):
    base = f"https://www.espn.com/nba/salaries/_/year/{end_year}"
    return base if page == 1 else f"{base}/page/{page}"


def parse_page(html):
    """Return the salary rows on one ESPN page as a DataFrame (empty if none)."""
    try:
        tables = pd.read_html(StringIO(html), flavor="lxml")
    except ValueError:                  # read_html raises ValueError if no tables
        return pd.DataFrame()

    for table in tables:
        if table.shape[1] < 4:
            continue
        table = table.iloc[:, :4]
        table.columns = ["RK", "NAME", "TEAM", "SALARY"]
        # ESPN repeats its header ("RK, NAME, TEAM, SALARY") as a row; drop it
        table = table[table["RK"].astype(str).str.upper() != "RK"]
        table = table[table["SALARY"].astype(str).str.contains(r"\$", na=False)]
        if not table.empty:
            return table
    return pd.DataFrame()


def clean(df, end_year):
    """Split 'Stephen Curry, PG' into name + position; turn '$51,915,615' into a number."""
    out = pd.DataFrame()
    out["SEASON"] = [season_label(end_year)] * len(df)
    name_pos = df["NAME"].astype(str).str.rsplit(", ", n=1, expand=True)
    out["PLAYER_NAME_ESPN"] = name_pos[0].str.strip().values
    out["POSITION_ESPN"] = (name_pos[1].str.strip().values
                            if name_pos.shape[1] > 1 else None)
    out["TEAM_ESPN"] = df["TEAM"].astype(str).str.strip().values
    out["SALARY"] = (df["SALARY"].astype(str)
                     .str.replace(r"[$,]", "", regex=True)
                     .astype("int64").values)
    return out


def get_page(url, retries=3):
    """Download one page, trying up to 3 times. Returns the response or None."""
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            time.sleep(PAUSE)
            if resp.status_code == 200:
                return resp
            print(f"    HTTP {resp.status_code} (attempt {attempt})")
        except requests.RequestException as err:
            print(f"    request failed (attempt {attempt}): {err}")
        time.sleep(PAUSE * attempt * 3)     # wait longer after each failure
    return None


def pull_season(end_year):
    """Returns (DataFrame, complete?). complete=False if a page failed for good."""
    frames = []
    seen_first_names = set()
    for page in range(1, MAX_PAGES + 1):
        resp = get_page(page_url(end_year, page))
        if resp is None:
            print(f"  page {page}: gave up after 3 attempts")
            return (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()), False

        rows = parse_page(resp.text)
        if rows.empty:
            break                       # ran past the last page
        first = str(rows.iloc[0]["NAME"])
        if first in seen_first_names:
            break                       # ESPN looped back to a page we already have
        seen_first_names.add(first)
        frames.append(clean(rows, end_year))

    return (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()), True


def main():
    # Each finished season is saved on its own, so a crash loses at most one season
    season_dir = OUT_DIR / "salaries_by_season"
    season_dir.mkdir(exist_ok=True)

    for end_year in END_YEARS:
        label = season_label(end_year)
        path = season_dir / f"salaries_{label}.csv"
        if path.exists():
            print(f"{label}: already saved, skipping")
            continue
        df, complete = pull_season(end_year)
        if complete and not df.empty:
            df.to_csv(path, index=False)
            print(f"{label}: {len(df)} players (saved)")
        else:
            print(f"{label}: INCOMPLETE ({len(df)} players), not saved. Rerun the script to retry.")

    # Stack every saved season into one file
    files = sorted(season_dir.glob("salaries_*.csv"))
    if files:
        out = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
        out_path = OUT_DIR / "salaries.csv"
        out.to_csv(out_path, index=False)
        print(f"\nsaved {out_path} ({len(out)} rows from {len(files)} of {len(END_YEARS)} seasons)")
        print(out.head())


if __name__ == "__main__":
    main()

"""
Backup salary source: Basketball-Reference team pages, for seasons where
ESPN's salary list has holes (found: 2017-18 is missing LeBron, Durant, Redick...).

Run on your laptop from the nba-value-model folder:
    python3 pull_salaries_bbref.py 2018        # 2018 = the 2017-18 season

It REPLACES nba_raw/salaries_by_season/salaries_<season>.csv with the
Basketball-Reference version, using the same columns as the ESPN files,
then you rerun pull_salaries.py to rebuild nba_raw/salaries.csv.

Basketball-Reference hides the salary table inside an HTML comment
(<!-- ... -->) and shows it with JavaScript, so a normal table reader can't
see it. This script pulls the table out of the comment first.
"""

import re
import sys
import time
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

# Basketball-Reference's team codes (they differ from NBA.com in a few places: BRK, CHO, PHO)
TEAMS = ["ATL", "BOS", "BRK", "CHO", "CHI", "CLE", "DAL", "DEN", "DET", "GSW",
         "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NOP", "NYK",
         "OKC", "ORL", "PHI", "PHO", "POR", "SAC", "SAS", "TOR", "UTA", "WAS"]
PAUSE = 4.0          # stay well under Basketball-Reference's rate limit (~20 pages/minute)
HEADERS = {"User-Agent": "Mozilla/5.0 (personal NBA data project)"}
SEASON_DIR = Path("nba_raw") / "salaries_by_season"


def season_label(end_year):
    return f"{end_year - 1}-{str(end_year)[-2:]}"


def salary_table(html):
    """Find the salaries table, whether it sits in the page or inside an HTML comment."""
    # Gather the page itself plus every commented-out chunk of it
    chunks = [html] + re.findall(r"<!--(.*?)-->", html, flags=re.DOTALL)
    for chunk in chunks:
        if 'id="salaries2"' not in chunk:
            continue
        try:
            tables = pd.read_html(StringIO(chunk), attrs={"id": "salaries2"}, flavor="lxml")
        except ValueError:          # the table text is here, but hidden inside a comment
            continue
        if tables:
            return tables[0]
    return None


def clean(table, end_year, team_code):
    """Match the ESPN file's columns: SEASON, PLAYER_NAME_ESPN, POSITION_ESPN, TEAM_ESPN, SALARY."""
    # The player column is usually unnamed or 'Player'; salary is the one with '$'
    player_col = next((c for c in table.columns if "player" in str(c).lower()), table.columns[1])
    salary_col = next(c for c in table.columns if table[c].astype(str).str.contains(r"\$").any())

    out = pd.DataFrame({
        "SEASON": season_label(end_year),
        "PLAYER_NAME_ESPN": table[player_col].astype(str).str.strip(),
        "POSITION_ESPN": None,
        "TEAM_ESPN": team_code,
        "SALARY": pd.to_numeric(table[salary_col].astype(str)
                                .str.replace(r"[$,]", "", regex=True), errors="coerce"),
    })
    out = out[out["SALARY"].notna() & (out["PLAYER_NAME_ESPN"].str.lower() != "player")]
    out["SALARY"] = out["SALARY"].astype("int64")
    return out


def main():
    if len(sys.argv) != 2:
        print("Usage: python3 pull_salaries_bbref.py 2018   (for the 2017-18 season)")
        return
    end_year = int(sys.argv[1])
    label = season_label(end_year)

    frames = []
    for team in TEAMS:
        url = f"https://www.basketball-reference.com/teams/{team}/{end_year}.html"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
        except requests.RequestException as err:
            print(f"  {team}: request failed ({err})")
            time.sleep(PAUSE)
            continue
        time.sleep(PAUSE)

        if resp.status_code == 429:
            print("  HTTP 429: Basketball-Reference rate-limited you. Wait an hour, then rerun.")
            return
        if resp.status_code != 200:
            print(f"  {team}: HTTP {resp.status_code}")
            continue

        table = salary_table(resp.text)
        if table is None:
            print(f"  {team}: no salary table found")
            continue
        df = clean(table, end_year, team)
        frames.append(df)
        print(f"  {team}: {len(df)} players")

    if len(frames) < len(TEAMS):
        print(f"\nOnly {len(frames)} of {len(TEAMS)} teams worked. Not saving; rerun later.")
        return

    out = pd.concat(frames, ignore_index=True)
    path = SEASON_DIR / f"salaries_{label}.csv"
    out.to_csv(path, index=False)
    print(f"\n{label}: {len(out)} rows from Basketball-Reference, saved to {path}")
    print("Now rerun: python3 pull_salaries.py   (rebuilds nba_raw/salaries.csv)")


if __name__ == "__main__":
    main()

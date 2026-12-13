"""
Pull Vegas preseason win totals (over/under lines) from Basketball-Reference,
2015-16 through 2026-27.

Run on your laptop from the nba-value-model folder.

One page per season, e.g.
https://www.basketball-reference.com/leagues/NBA_2026_preseason_odds.html
("NBA_2026" means the 2025-26 season: the year the season ENDS.)

Output: nba_raw/vegas_lines.csv with columns
SEASON, TEAM_NAME_BBREF, TITLE_ODDS, VEGAS_WIN_TOTAL

We keep only the preseason line. Actual wins come from the NBA.com standings
you already pulled, so the "Result" column on the page gets dropped.
"""

import time
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

END_YEARS = range(2016, 2028)          # 2016 -> "2015-16", ..., 2027 -> "2026-27"
PAUSE = 4.0                             # Basketball-Reference limits fast scrapers; stay slow
HEADERS = {"User-Agent": "Mozilla/5.0 (personal NBA data project)"}
OUT_DIR = Path("nba_raw")
SEASON_DIR = OUT_DIR / "vegas_by_season"
SEASON_DIR.mkdir(parents=True, exist_ok=True)


def season_label(end_year):
    return f"{end_year - 1}-{str(end_year)[-2:]}"


def page_url(end_year):
    return f"https://www.basketball-reference.com/leagues/NBA_{end_year}_preseason_odds.html"


def find_col(columns, text):
    """Return the first column whose name contains `text` (case-insensitive)."""
    for col in columns:
        if text.lower() in str(col).lower():
            return col
    return None


def parse_page(html, end_year):
    """Pull the odds table out of one page. Returns a clean DataFrame."""
    tables = pd.read_html(StringIO(html), match="O/U", flavor="lxml")
    table = tables[0]

    # Some pages use two header rows; flatten to the last level
    if isinstance(table.columns, pd.MultiIndex):
        table.columns = [c[-1] for c in table.columns]

    team_col = find_col(table.columns, "Team")
    odds_col = find_col(table.columns, "Odds")
    ou_col = find_col(table.columns, "O/U")

    out = pd.DataFrame({
        "SEASON": season_label(end_year),
        "TEAM_NAME_BBREF": table[team_col].astype(str).str.strip(),
        "TITLE_ODDS": table[odds_col].astype(str).str.strip() if odds_col else None,
        # pd.to_numeric turns blanks or junk into NaN instead of crashing
        "VEGAS_WIN_TOTAL": pd.to_numeric(table[ou_col], errors="coerce"),
    })
    # Drop any stray header or summary rows
    out = out[out["TEAM_NAME_BBREF"].str.lower() != "team"]
    return out.reset_index(drop=True)


def main():
    for end_year in END_YEARS:
        label = season_label(end_year)
        path = SEASON_DIR / f"vegas_{label}.csv"
        if path.exists():
            print(f"{label}: already saved, skipping")
            continue

        resp = None
        for attempt in range(1, 4):
            try:
                resp = requests.get(page_url(end_year), headers=HEADERS, timeout=30)
                break
            except requests.RequestException as err:
                print(f"  attempt {attempt} failed: {err}")
                time.sleep(PAUSE * attempt * 2)
        time.sleep(PAUSE)

        if resp is None:
            print(f"{label}: request failed 3 times. Rerun the script later.")
            continue
        if resp.status_code == 429:
            print(f"{label}: HTTP 429 (too many requests). Basketball-Reference "
                  "temporarily blocked you. Wait an hour, then rerun.")
            break
        if resp.status_code != 200:
            print(f"{label}: HTTP {resp.status_code}. Skipping.")
            continue

        try:
            df = parse_page(resp.text, end_year)
        except (ValueError, KeyError, IndexError) as err:
            print(f"{label}: couldn't read the table ({err}). Skipping.")
            continue

        df.to_csv(path, index=False)
        missing = df["VEGAS_WIN_TOTAL"].isna().sum()
        note = f", {missing} teams missing a line" if missing else ""
        print(f"{label}: {len(df)} teams (saved{note})")

    files = sorted(SEASON_DIR.glob("vegas_*.csv"))
    if files:
        out = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
        out_path = OUT_DIR / "vegas_lines.csv"
        out.to_csv(out_path, index=False)
        print(f"\nsaved {out_path} ({len(out)} rows from {len(files)} of {len(END_YEARS)} seasons)")
        print(out.head())


if __name__ == "__main__":
    main()

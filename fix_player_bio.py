"""
Fix for player_bio.csv.

The first pull asked NBA.com for "active players only" each season, so past
seasons came back with ~100 players instead of ~500. Position barely changes
for a player across seasons, so we pull ONE list of every player in NBA
history (historical = "1") and keep one row per player.

Then we check coverage: how many players in player_base.csv have a position.
"""

import pandas as pd
from nba_api.stats.endpoints import playerindex

# 1. One request: every player NBA.com knows about, active or retired
bio = playerindex.PlayerIndex(
    season="2026-27",
    historical_nullable="1",
    timeout=60,
).get_data_frames()[0]
print(f"Players returned: {len(bio)}")

# 2. Find the player ID column (NBA.com calls it PERSON_ID here)
id_col = "PERSON_ID" if "PERSON_ID" in bio.columns else "PLAYER_ID"
bio = bio.drop_duplicates(subset=id_col)

# 3. Coverage check against the players in our stats table
stats = pd.read_csv("nba_raw/player_base.csv")
stat_ids = set(stats["PLAYER_ID"])
bio_ids = set(bio[id_col])
matched = stat_ids & bio_ids
print(f"Players in player_base: {len(stat_ids)}")
print(f"Of those, found in bio list: {len(matched)}")

if "POSITION" in bio.columns:
    has_pos = bio[bio[id_col].isin(stat_ids) & bio["POSITION"].notna() & (bio["POSITION"] != "")]
    print(f"Of those, with a position listed: {len(has_pos)}")
    print("\nPosition counts:")
    print(has_pos["POSITION"].value_counts())
else:
    print("No POSITION column. Columns are:", list(bio.columns))

# 4. Overwrite the broken file
bio.to_csv("nba_raw/player_bio.csv", index=False)
print(f"\nsaved nba_raw/player_bio.csv ({len(bio)} rows, {bio.shape[1]} columns)")

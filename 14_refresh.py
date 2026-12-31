# Databricks notebook source
# refresh the player values after new files are uploaded to the raw volume
# auto_refresh.py starts this from my laptop, and it also works with Run all
import json

import pandas as pd

Z = ["Z_FG3A_RATE", "Z_FTA_RATE", "Z_AST_PCT", "Z_USG_PCT", "Z_OREB_PCT", "Z_DREB_PCT", "Z_BLK_100", "Z_STL_100", "Z_HEIGHT_IN"]
CENTERS = "workspace.nba.gold_role_centers"

def closest_role(players, centers):
    """Give each player the role whose average is nearest to his on all nine stats."""
    x = players[Z].astype(float).fillna(0).clip(-3, 3).to_numpy()
    gaps = ((x[:, None, :] - centers[Z].to_numpy()[None, :, :]) ** 2).sum(axis=2)
    return centers["ROLE"].to_numpy()[gaps.argmin(axis=1)]

def run(name):
    dbutils.notebook.run(f"./{name}", 3600)
    print("finished", name)

# 1. the first time only, save the six group averages so the roles never get reshuffled
if not spark.catalog.tableExists(CENTERS):
    old = spark.table("workspace.nba.gold_cluster_inputs").toPandas().merge(
        spark.table("workspace.nba.gold_player_roles").toPandas()[["SEASON", "PLAYER_ID", "ROLE_ID", "ROLE"]], on=["SEASON", "PLAYER_ID"])
    old[Z] = old[Z].astype(float).clip(-3, 3)
    centers = old.groupby(["ROLE_ID", "ROLE"], as_index=False)[Z].mean()
    match = (closest_role(old, centers) == old["ROLE"]).mean()
    print(f"saved averages put {match:.1%} of player seasons back in their current role")
    assert match > 0.98 and len(centers) == 6
    spark.createDataFrame(centers).write.saveAsTable(CENTERS)
centers = spark.table(CENTERS).toPandas()

# 2. load and clean the new files
for name in ["01_bronze_load", "03_silver", "04_gold"]:
    run(name)

# 3. put every player in his closest role (replaces 05_roles, which would rebuild the groups)
before = spark.table("workspace.nba.gold_player_roles").toPandas()
p = spark.table("workspace.nba.gold_cluster_inputs").toPandas()
p["ROLE"] = closest_role(p, centers)
p = p.merge(centers[["ROLE", "ROLE_ID"]], on="ROLE")
(spark.createDataFrame(p[["SEASON", "PLAYER_ID", "PLAYER_NAME", "POSITION", "MIN", "ROLE_ID", "ROLE"]])
 .write.mode("overwrite").option("overwriteSchema", True).saveAsTable("workspace.nba.gold_player_roles"))
spark.sql("""
CREATE OR REPLACE TABLE workspace.nba.gold_player_features AS
SELECT r.*, ro.ROLE_ID, ro.ROLE,
  CASE WHEN r.HAS_SALARY THEN PERCENT_RANK() OVER (PARTITION BY r.SEASON, r.HAS_SALARY ORDER BY r.SALARY) END AS SALARY_PCTL
FROM workspace.nba.gold_player_rates AS r
INNER JOIN workspace.nba.gold_player_roles AS ro ON r.PLAYER_ID = ro.PLAYER_ID AND r.SEASON = ro.SEASON
""")
now = p[p["SEASON"] == "2026-27"].merge(before[["SEASON", "PLAYER_ID", "ROLE"]], on=["SEASON", "PLAYER_ID"], how="left", suffixes=("", "_BEFORE"))
print(f"2026-27: {len(now)} players, {now['ROLE_BEFORE'].isna().sum()} new, {(now['ROLE_BEFORE'].notna() & (now['ROLE'] != now['ROLE_BEFORE'])).sum()} changed roles")

# 4. ratings, lineups, dollar values, then the website file
for name in ["06_impact_model", "13_on_off", "08_value_model", "11_daily_predictions"]:
    run(name)

# 5. check the result
v = spark.table("workspace.nba.gold_player_value").toPandas()
v = v[v["SEASON"] == "2026-27"].copy()
v["UNDERPAID_M"] = (v["SURPLUS_WHEN_PLAYING"].astype(float) / 1e6).round(1)
same = spark.sql("""SELECT MAX(ABS(a.IMPACT - b.IMPACT)) AS gap FROM workspace.nba.gold_player_impact a
JOIN workspace.nba.gold_player_impact_v7 b USING (SEASON, TEAM_ID, PLAYER_ID)""").toPandas()["gap"][0]
print("official ratings are v7:", same < 1e-9, "| games through", spark.sql("SELECT MAX(GAME_DATE) AS d FROM workspace.nba.bronze_game_logs").toPandas()["d"][0])
cols = ["PLAYER_NAME", "ROLE", "GP", "UNDERPAID_M"]
display(v.nlargest(8, "UNDERPAID_M")[cols])
display(v.nsmallest(8, "UNDERPAID_M")[cols])

# 6. a short summary for auto_refresh.py
names = lambda d: ", ".join(f"{n} {abs(u)}M" for n, u in zip(d["PLAYER_NAME"], d["UNDERPAID_M"]))
dbutils.notebook.exit(json.dumps({
    "players": len(now), "new": int(now["ROLE_BEFORE"].isna().sum()),
    "changed": int((now["ROLE_BEFORE"].notna() & (now["ROLE"] != now["ROLE_BEFORE"])).sum()),
    "v7": bool(same < 1e-9), "underpaid": names(v.nlargest(5, "UNDERPAID_M")), "overpaid": names(v.nsmallest(5, "UNDERPAID_M"))}))

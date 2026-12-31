"""
Update the site's win predictions with last night's results.

GitHub runs this every morning (.github/workflows/daily.yml). It reads final scores
from ESPN's public scoreboard, adds them to docs/data.json, and recalculates every
team's predicted wins with the same formula as 11_daily_predictions:

    trust in the record = games / (games + K)

It starts at the first day the file is missing, so skipped mornings catch up on their own.
Player values don't change here. They need NBA.com stats, which block cloud servers.
"""

import json
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

DATA = Path(__file__).parent / "docs" / "data.json"
URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?limit=100&dates="
NAMES = {"LA Clippers": "Los Angeles Clippers"}          # ESPN's spelling -> ours
CALLED_OFF = {"STATUS_POSTPONED", "STATUS_CANCELED"}
SEASON_GAMES = 82


def scoreboard(day):
    """Every NBA game on one date, or an error after 3 failed tries."""
    request = urllib.request.Request(URL + day.strftime("%Y%m%d"), headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return json.load(reply)["events"]
        except Exception as err:
            print(f"  {day}: attempt {attempt} failed ({err})")
            time.sleep(10 * attempt)
    sys.exit(f"Could not read the scores for {day}. Nothing was changed.")


def results(day):
    """Winner and loser of each game that counts, plus the records ESPN lists. None if a game isn't over."""
    games, records = [], {}
    for event in scoreboard(day):
        game = event["competitions"][0]
        notes = " ".join(n.get("headline", "") for n in game.get("notes", []))
        if event["season"]["type"] != 2 or "Cup Championship" in notes:      # the Cup final isn't in the standings
            continue
        status = event["status"]["type"]
        if status["name"] in CALLED_OFF:
            continue
        if not status["completed"]:
            return None
        sides = {}
        for team in game["competitors"]:
            name = NAMES.get(team["team"]["displayName"], team["team"]["displayName"])
            sides[bool(team["winner"])] = name
            for r in team.get("records", []):
                if r.get("name") == "overall":
                    records[name] = r["summary"]
        games.append((sides[True], sides[False]))
    return games, records


def predict(wins, losses, preseason, k):
    """Wins already earned, plus expected wins in the games left."""
    played = wins + losses
    trust = played / (played + k)
    record = wins / played if played else 0
    return round(wins + (trust * record + (1 - trust) * preseason / SEASON_GAMES) * (SEASON_GAMES - played), 1)


def main():
    data = json.loads(DATA.read_text())
    season = data["seasons"][data["now"]]
    teams = {t["name"]: t for t in season["teams"]}
    data.setdefault("values_updated", data["updated"])                       # player values stay at this date

    day = date.fromisoformat(data["updated"]) + timedelta(days=1)
    yesterday = datetime.now(ZoneInfo("America/New_York")).date() - timedelta(days=1)
    added, records = 0, {}
    while day <= yesterday:
        if all(t["w"][-1] + t["l"][-1] >= SEASON_GAMES for t in teams.values()):
            print("The regular season is over.")
            break
        found = results(day)
        if found is None:
            print(f"{day}: a game isn't final yet, stopping here")
            break
        games, records = found
        games = [g for g in games if g[0] in teams or g[1] in teams]         # drops the All-Star Game
        unknown = {n for pair in games for n in pair} - set(teams)
        if unknown:
            sys.exit(f"Unknown team names on {day}: {unknown}. Nothing was changed.")
        won, lost = [w for w, _ in games], [l for _, l in games]
        for name, t in teams.items():
            t["w"].append(t["w"][-1] + won.count(name))
            t["l"].append(t["l"][-1] + lost.count(name))
            t["p"].append(predict(t["w"][-1], t["l"][-1], t["pre"], season["k"]))
        data["updated"] = str(day)
        added += 1
        print(f"{day}: {len(games)} games")
        day += timedelta(days=1)
        time.sleep(1)

    if not added:
        print("Already up to date.")
        return

    # check the last day's records against ESPN's before saving anything
    wrong = {n: (f"{teams[n]['w'][-1]}-{teams[n]['l'][-1]}", r) for n, r in records.items()
             if f"{teams[n]['w'][-1]}-{teams[n]['l'][-1]}" != r}
    if wrong:
        sys.exit(f"Records don't match ESPN (ours, theirs): {wrong}. Nothing was changed.")

    DATA.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))
    best = max(teams.values(), key=lambda t: t["p"][-1])
    print(f"saved {added} days, now through {data['updated']} | top prediction: {best['name']}, {best['p'][-1]} wins")


if __name__ == "__main__":
    main()

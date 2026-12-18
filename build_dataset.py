"""Build a team-match table from StatsBomb open data (Premier League 2015/16).

One row per team per match: pressing intensity (PPDA) and outcomes
(xG for/against, goals, result). Source: https://github.com/statsbomb/open-data
"""
import json
import pathlib
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
COMP, SEASON = 2, 27  # Premier League 2015/16
CACHE = pathlib.Path("cache")
OUT = pathlib.Path("data/team_matches.csv")

# Defensive actions counted for PPDA (classic definition, pressures excluded)
DEF_TYPES = {"Interception", "Foul Committed"}


def fetch(url, path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as r:
            path.write_bytes(r.read())
    return json.loads(path.read_text())


def is_def_action(e):
    t = e["type"]["name"]
    if t in DEF_TYPES:
        return True
    return t == "Duel" and e.get("duel", {}).get("type", {}).get("name") == "Tackle"


def summarise(match):
    mid = match["match_id"]
    events = fetch(f"{BASE}/events/{mid}.json", CACHE / f"{mid}.json")
    home, away = match["home_team"]["home_team_name"], match["away_team"]["away_team_name"]
    teams = {home: {"passes": 0, "def": 0, "xg": 0.0, "npxg": 0.0, "shots": 0},
             away: {"passes": 0, "def": 0, "xg": 0.0, "npxg": 0.0, "shots": 0}}
    for e in events:
        team = e.get("team", {}).get("name")
        if team not in teams or "location" not in e:
            continue
        x = e["location"][0]  # StatsBomb: every team attacks left to right, pitch is 120 long
        t = e["type"]["name"]
        if t == "Pass" and x < 72:          # pass in own defensive 60%
            teams[team]["passes"] += 1
        elif is_def_action(e) and x > 48:   # defensive action in opponent's 60%
            teams[team]["def"] += 1
        elif t == "Shot":
            xg = e["shot"].get("statsbomb_xg", 0.0)
            teams[team]["xg"] += xg
            teams[team]["shots"] += 1
            if e["shot"]["type"]["name"] != "Penalty":
                teams[team]["npxg"] += xg
    rows = []
    for team, opp, gf, ga, is_home in [
        (home, away, match["home_score"], match["away_score"], 1),
        (away, home, match["away_score"], match["home_score"], 0),
    ]:
        me, them = teams[team], teams[opp]
        rows.append(dict(
            match_id=mid, match_date=match["match_date"], team=team, opponent=opp, home=is_home,
            ppda=them["passes"] / max(me["def"], 1),
            opp_passes=them["passes"], def_actions=me["def"],
            xg_for=me["xg"], xg_against=them["xg"],
            npxg_for=me["npxg"], npxg_against=them["npxg"],
            shots_for=me["shots"], shots_against=them["shots"],
            goals_for=gf, goals_against=ga,
            result="W" if gf > ga else "D" if gf == ga else "L",
        ))
    return rows


def main():
    matches = fetch(f"{BASE}/matches/{COMP}/{SEASON}.json", CACHE / "matches.json")
    with ThreadPoolExecutor(max_workers=16) as pool:
        rows = [r for rs in pool.map(summarise, matches) for r in rs]
    df = pd.DataFrame(rows).sort_values(["match_date", "match_id", "home"])
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"{len(matches)} matches, {len(df)} team-matches -> {OUT}")


if __name__ == "__main__":
    main()

"""Builds colors.json, players/ and rugby-live.json from ESPN's public site API.
Usage: python build_sports.py OUT_DIR [MAX_LEAGUES] [ONLY_LEAGUE_ID_PREFIX]"""
import json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone

BASE = "https://site.api.espn.com/apis/site/v2/sports/"
LEAGUES_URL = "https://raw.githubusercontent.com/zoga2o3-ops/nuvioone-sports-data/main/espn-leagues.txt"
UA = "nuvio-sports-data/1.0 (data job)"
DELAY = 0.25  # seconds between requests: polite to ESPN

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

def try_get(url):
    try:
        time.sleep(DELAY)
        return get(url)
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError) as e:
        print("skip", url, e, file=sys.stderr)
        return None

def leagues(limit=None, prefix=""):
    local = os.environ.get("LEAGUES_FILE")
    if local:
        raw = open(local, encoding="utf-8").read()
    else:
        req = urllib.request.Request(LEAGUES_URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode("utf-8")
    out = []
    for line in raw.splitlines():
        if not line or line.startswith("#"): continue
        parts = line.split("|")
        if len(parts) < 2: continue
        lid, path = parts[0].strip(), parts[1].strip()
        if prefix and not lid.startswith(prefix): continue
        out.append((lid, path))
    return out[:limit] if limit else out

def hexc(s):
    s = (s or "").strip().lstrip("#")
    return s if len(s) == 6 else None

def teams_of(path):
    d = try_get(BASE + path + "/teams")
    if not d: return []
    lst = (d.get("sports") or [{}])[0].get("leagues", [{}])[0].get("teams", [])
    return [t["team"] for t in lst if "team" in t]

def roster_of(path, team_id):
    d = try_get(BASE + path + f"/teams/{team_id}/roster")
    if not d: return []
    athletes = []
    for a in d.get("athletes", []):
        # Football lists players in position groups: {"position":..., "items":[...]}
        athletes.extend(a.get("items", [a]) if "items" in a else [a])
    return athletes

def player(a):
    pos = (a.get("position") or {}).get("displayName")
    bp = a.get("birthPlace") or {}
    head = (a.get("headshot") or {}).get("href")
    return {"id": str(a.get("id", "")), "n": a.get("fullName") or a.get("displayName"),
            "num": a.get("jersey"), "pos": pos, "nat": bp.get("country"),
            "born": None, "h": a.get("displayHeight"), "w": a.get("displayWeight"),
            "side": None, "img": head, "bio": None}

def iso_utc(s):
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def rugby_live(out, prefix="rugby"):
    games = []
    for lid, path in leagues(None, ""):
        if not lid.startswith(prefix) and "rugby" not in path: continue
        d = try_get(BASE + path + "/scoreboard")
        if not d: continue
        for ev in d.get("events", []):
            st = (ev.get("status") or {}).get("type") or {}
            if st.get("state") != "in": continue  # live games only
            comps = (ev.get("competitions") or [{}])[0].get("competitors", [])
            home = next((c for c in comps if c.get("homeAway") == "home"), {})
            away = next((c for c in comps if c.get("homeAway") == "away"), {})
            start = iso_utc(ev.get("date", ""))
            if not start: continue
            games.append({"start": start, "home": (home.get("team") or {}).get("displayName"),
                          "away": (away.get("team") or {}).get("displayName"),
                          "hs": int(home["score"]) if str(home.get("score", "")).isdigit() else None,
                          "as": int(away["score"]) if str(away.get("score", "")).isdigit() else None,
                          "status": st.get("detail") or st.get("shortDetail") or "",
                          "progress": (ev.get("status") or {}).get("displayClock") or ""})
    with open(os.path.join(out, "rugby-live.json"), "w", encoding="utf-8") as f:
        json.dump({"at": int(time.time()), "games": games}, f, ensure_ascii=False)
    print("rugby live games:", len(games), file=sys.stderr)

def main():
    out = sys.argv[1]; limit = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] else None
    prefix = sys.argv[3] if len(sys.argv) > 3 else ""
    os.makedirs(os.path.join(out, "players"), exist_ok=True)
    now = int(time.time() * 1000)
    colors = {"source": "ESPN public site API (unofficial)", "generatedAt": now, "leagues": {}}
    index = {"source": "ESPN public site API (unofficial)", "generatedAt": now, "teams": []}
    for lid, path in leagues(limit, prefix):
        teams = teams_of(path)
        if not teams: continue
        colors["leagues"][lid] = {"teams": []}
        for t in teams:
            tid = str(t.get("id"))
            alt = [x for x in [t.get("alternateColor")] if x]
            colors["leagues"][lid]["teams"].append({"id": tid, "name": t.get("displayName"),
                "short": t.get("shortDisplayName"), "c": hexc(t.get("color")),
                "c2": hexc(t.get("alternateColor")), "alt": alt})
            roster = [player(a) for a in roster_of(path, tid)]
            roster = [p for p in roster if p["n"]]
            with open(os.path.join(out, "players", tid + ".json"), "w", encoding="utf-8") as f:
                json.dump({"players": roster}, f, ensure_ascii=False)
            index["teams"].append({"id": tid, "n": t.get("displayName"), "a": [], "l": lid})
        print("done", lid, len(teams), "teams", file=sys.stderr)
    with open(os.path.join(out, "colors.json"), "w", encoding="utf-8") as f: json.dump(colors, f, ensure_ascii=False)
    with open(os.path.join(out, "players", "index.json"), "w", encoding="utf-8") as f: json.dump(index, f, ensure_ascii=False)
    rugby_live(out)
    print("wrote", out, file=sys.stderr)

if __name__ == "__main__":
    main()

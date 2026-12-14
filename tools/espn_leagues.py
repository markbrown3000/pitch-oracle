# Extra leagues that football-data.co.uk doesn't cover, built from ESPN's public scoreboards (no key needed).
# For each league it collects this season's results and the next week's fixtures, works out the table, and saves
# data/espn_leagues.json in the same shape as the page's own leagues, so ratings and picks work the same way.
# Prices and same-day results for these leagues come from tools/soccer_odds.py, like every other league.
# The first run fetches the whole season so far (a few minutes); later runs only fetch the last few days and the week ahead.
# data/espn_leagues_cache.json keeps the raw matches between runs.
import json, time, datetime
from soccer_odds import get

# our code -> (ESPN slug, name, short name)
LEAGUES = {
    "saudi":    ("ksa.1",   "Saudi Pro League",         "KSA"),
    "a_league": ("aus.1",   "A-League Men",             "AUS"),
    "bra_b":    ("bra.2",   "Brasileirão Série B",      "BRA2"),
    "colombia": ("col.1",   "Colombian Primera A",      "COL"),
    "chile":    ("chi.1",   "Chilean Primera División", "CHI"),
    "wsl":      ("eng.w.1", "Women's Super League",     "WSL"),
}
AHEAD = 8          # days of fixtures to collect
RECHECK = 4        # days back that are always fetched again (late results, postponements)
NEW_DAYS = 28      # a league is labelled "new" in the app for this long after it's added
API = "https://site.api.espn.com/apis/site/v2/sports/soccer/{}/scoreboard"
OUT, CACHE = "data/espn_leagues.json", "data/espn_leagues_cache.json"


def season_dates(js, today):
    """Match days of the current season from the scoreboard's calendar, or every day since the season started."""
    lg = ((js or {}).get("leagues") or [{}])[0]
    s = lg.get("season") or {}
    start = (s.get("startDate") or "")[:10] or (today - datetime.timedelta(days=200)).isoformat()
    end = (s.get("endDate") or "")[:10] or (today + datetime.timedelta(days=AHEAD)).isoformat()
    days = set()
    for c in lg.get("calendar") or []:
        if isinstance(c, str): days.add(c[:10])
        elif isinstance(c, dict):
            for e in c.get("entries") or [c]:
                v = (e.get("startDate") or e.get("value") or "")[:10]
                if v: days.add(v)
    days = {d for d in days if start <= d <= end}
    if not days:   # no calendar: every day from the season start
        d = max(datetime.date.fromisoformat(start), today - datetime.timedelta(days=330))
        while d <= today + datetime.timedelta(days=AHEAD):
            days.add(d.isoformat()); d += datetime.timedelta(days=1)
    return str(s.get("year") or start[:4]), start, sorted(days)


def read_events(js, C):
    for e in (js or {}).get("events", []):
        try:
            c = e["competitions"][0]; st = e["status"]["type"]
            side = {t["homeAway"]: t for t in c["competitors"]}
            for t in side.values():
                tm = t["team"]; C["teams"][tm["id"]] = {"name": tm.get("displayName") or tm.get("name"), "abbr": tm.get("abbreviation") or ""}
            ev = {"id": e["id"], "start": e["date"], "h": side["home"]["team"]["id"], "a": side["away"]["team"]["id"], "state": st.get("state")}
            if st.get("state") == "post":
                # only matches that finished normally after 90 minutes (no postponements, abandonments or extra time)
                if not (st.get("completed") and st.get("name") == "STATUS_FULL_TIME"):
                    C["events"].pop(e["id"], None); continue
                hs, as_ = side["home"].get("score"), side["away"].get("score")
                if hs in (None, "") or as_ in (None, ""): continue
                ev["hs"], ev["as"] = int(hs), int(as_)
            elif st.get("state") != "pre":
                continue   # in play: picked up on a later run
            C["events"][e["id"]] = ev
        except Exception as ex:
            print("skip event", ex)


def build(code, name, short, C, now):
    used, abbr = set(C["abbr"].values()), C["abbr"]
    def ab(tid):
        if tid not in abbr:
            base = "".join(ch for ch in (C["teams"].get(tid, {}).get("abbr") or C["teams"].get(tid, {}).get("name") or "TM").upper() if ch.isalnum())[:3] or "TM"
            a, i = base, 2
            while a in used: a = base[:2] + str(i); i += 1
            abbr[tid] = a; used.add(a)
        return abbr[tid]
    evs = sorted(C["events"].values(), key=lambda e: e["start"])
    matches = [{"date": e["start"][:10], "home": ab(e["h"]), "away": ab(e["a"]), "hs": e["hs"], "as": e["as"]}
               for e in evs if e["state"] == "post"]
    nowiso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    fixtures = [{"id": f"{code}:{e['start'][:10]}:{ab(e['h'])}-{ab(e['a'])}", "start": e["start"], "home": ab(e["h"]), "away": ab(e["a"])}
                for e in evs if e["state"] == "pre" and e["start"] > nowiso]
    tab = {}
    for tid in {t for e in evs for t in (e["h"], e["a"])}:
        tab[ab(tid)] = {"abbr": ab(tid), "team": C["teams"].get(tid, {}).get("name") or ab(tid), "w": 0, "d": 0, "l": 0, "pts": 0, "gf": 0, "ga": 0,
                        "prior": {"att": 1, "def": 1, "pr": 0, "src": "none"}}
    for m in matches:
        h, a = tab[m["home"]], tab[m["away"]]
        h["gf"] += m["hs"]; h["ga"] += m["as"]; a["gf"] += m["as"]; a["ga"] += m["hs"]
        if m["hs"] > m["as"]: h["w"] += 1; a["l"] += 1; h["pts"] += 3
        elif m["hs"] < m["as"]: a["w"] += 1; h["l"] += 1; a["pts"] += 3
        else: h["d"] += 1; a["d"] += 1; h["pts"] += 1; a["pts"] += 1
    standings = sorted(tab.values(), key=lambda t: (-t["pts"], -(t["gf"] - t["ga"]), -t["gf"], t["team"]))
    last = max((m["date"] for m in matches), default="")
    added = C.setdefault("addedAt", now.date().isoformat())
    return {"code": code, "name": name, "short": short, "tier": "other", "source": "espn", "feedSource": "odds",
            "espnSeason": C["season"], "asof": last, "updated": nowiso,
            "newUntil": (datetime.date.fromisoformat(added) + datetime.timedelta(days=NEW_DAYS)).isoformat(),
            "standings": standings, "matches": matches, "fixtures": fixtures,
            "results": [{k: m[k] for k in ("date", "home", "away", "hs", "as")} for m in matches if m["date"] == last]}


def main():
    now = datetime.datetime.now(datetime.timezone.utc); today = now.date()
    try: cache = json.load(open(CACHE))
    except Exception: cache = {}
    try: prev = json.load(open(OUT)).get("leagues", {})
    except Exception: prev = {}
    out = {}
    for code, (slug, name, short) in LEAGUES.items():
        js0 = get(API.format(slug))
        if not js0:
            print(code, "ESPN didn't answer; keeping the last copy")
            if code in prev: out[code] = prev[code]
            continue
        season, start, days = season_dates(js0, today)
        C = cache.get(code)
        if not C or C.get("season") != season:   # first run, or a new season has started
            C = {"season": season, "fetched": [], "events": {}, "teams": {}, "abbr": {}, **({"addedAt": C["addedAt"]} if C and C.get("addedAt") else {})}
        fetched = set(C["fetched"]); lo = (today - datetime.timedelta(days=RECHECK)).isoformat(); hi = (today + datetime.timedelta(days=AHEAD)).isoformat()
        want = [d for d in days if (d <= today.isoformat() and d not in fetched) or lo <= d <= hi]
        n = 0
        for d in want:
            js = get(API.format(slug) + "?dates=" + d.replace("-", "")); time.sleep(0.25)
            if js is None: continue
            read_events(js, C); n += 1
            if d < lo: fetched.add(d)
        C["fetched"] = sorted(fetched); cache[code] = C
        L = build(code, name, short, C, now); out[code] = L
        print(f"{code}: season {season}, {n} days fetched, {len(L['matches'])} results, {len(L['fixtures'])} fixtures, {len(L['standings'])} teams")
    json.dump(cache, open(CACHE, "w"), separators=(",", ":"), ensure_ascii=False)
    json.dump({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "leagues": out}, open(OUT, "w"), separators=(",", ":"), ensure_ascii=False)


if __name__ == "__main__":
    main()

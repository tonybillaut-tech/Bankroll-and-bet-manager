import difflib
import requests
import pandas as pd
from federation_parse import norm_txt

_HDRS = {"User-Agent": "SmartStake-OfficialFeed/1.2"}

_ESPN_LEAGUES = [
    (("a-league", "a league", "australie", "australia", "brisbane roar", "perth glory", "sydney fc", "melbourne"), ("aus.1", "Australian A-League")),
    (("liga portugal 2", "segunda liga", "portugal 2", "chaves", "torreense", "penafiel", "feirense", "vizela", "tondela"), ("por.2", "Portuguese Segunda Liga")),
    (("saudi", "arabie", "roshn", "al hilal", "al nassr", "al ittihad", "al ahli"), ("ksa.1", "Saudi Pro League")),
    (("j-league", "j1 league", "japon", "japan", "kashima", "urawa", "kawasaki", "vissel kobe"), ("jpn.1", "Japanese J1 League")),
    (("k-league", "k league", "coree", "korea", "ulsan", "jeonbuk", "pohang", "fc seoul"), ("kor.1", "South Korean K League 1")),
    (("mls", "major league soccer", "inter miami", "la galaxy", "lafc", "columbus crew"), ("usa.1", "Major League Soccer")),
    (("liga mx", "mexique", "mexico", "club america", "chivas", "tigres", "monterrey", "cruz azul"), ("mex.1", "Liga MX")),
    (("argentin", "liga profesional", "boca juniors", "river plate", "racing club", "independiente"), ("arg.1", "Argentine Primera División")),
    (("brasileirao", "serie a brazil", "bresil", "brazil", "flamengo", "palmeiras", "botafogo", "sao paulo"), ("bra.1", "Brasileirão Série A")),
]

def _find_team_ids(base_url: str, home_team: str, away_team: str) -> list[str]:
    try:
        r = requests.get(f"{base_url}/teams", params={"limit": 100}, headers=_HDRS, timeout=8)
        if r.status_code != 200:
            return []
        sports = (r.json() or {}).get("sports") or []
        leagues = (sports[0].get("leagues") or []) if sports else []
        teams = (leagues[0].get("teams") or []) if leagues else []
    except Exception:
        return []

    catalog = []
    for item in teams:
        t = item.get("team") or {}
        tid = str(t.get("id") or "").strip()
        names = [t.get("displayName"), t.get("shortDisplayName"), t.get("name"), t.get("location")]
        norm_names = [norm_txt(n) for n in names if n]
        if tid and norm_names:
            catalog.append((tid, norm_names))

    matched_ids = []
    for target in (home_team, away_team):
        nt = norm_txt(target)
        if not nt:
            continue
        best_id, best_sc = "", 0.0
        for tid, n_list in catalog:
            for cand in n_list:
                if nt == cand or nt in cand or cand in nt:
                    sc = 1.0
                else:
                    sc = difflib.SequenceMatcher(None, nt, cand).ratio()
                if sc > best_sc:
                    best_sc, best_id = sc, tid
        if best_id and best_sc >= 0.65 and best_id not in matched_ids:
            matched_ids.append(best_id)
    return matched_ids

def _parse_schedule_events(events: list, rows: list, seen: set) -> None:
    for ev in events:
        eid = str(ev.get("id") or "")
        if eid and eid in seen:
            continue
        comp = (ev.get("competitions") or [{}])[0]
        if not ((comp.get("status") or {}).get("type") or {}).get("completed"):
            continue
        dt_str = str(ev.get("date") or "")[:10]
        comps = comp.get("competitors") or []
        hc = next((c for c in comps if c.get("homeAway") == "home"), None)
        ac = next((c for c in comps if c.get("homeAway") == "away"), None)
        if not hc or not ac or len(dt_str) < 10:
            continue
        ht = str((hc.get("team") or {}).get("displayName") or (hc.get("team") or {}).get("shortDisplayName") or "").strip()
        at = str((ac.get("team") or {}).get("displayName") or (ac.get("team") or {}).get("shortDisplayName") or "").strip()
        sc_h = hc.get("score")
        sc_a = ac.get("score")
        val_h = sc_h.get("value") if isinstance(sc_h, dict) else sc_h
        val_a = sc_a.get("value") if isinstance(sc_a, dict) else sc_a
        try:
            hg, ag = int(float(val_h)), int(float(val_a))
        except Exception:
            continue
        if ht and at:
            if eid:
                seen.add(eid)
            rows.append({"Date": dt_str, "HomeTeam": ht, "AwayTeam": at, "FTHG": hg, "FTAG": ag, "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})

def fetch_espn_league_df(league_hint: str, home_team: str, away_team: str) -> tuple[pd.DataFrame, str]:
    blob = norm_txt(f"{league_hint} {home_team} {away_team}")
    slug, label = next(((s, l) for kws, (s, l) in _ESPN_LEAGUES if any(k in blob for k in kws)), ("", ""))
    if not slug:
        return pd.DataFrame(), ""

    host = "site.api." + "espn.com"
    base_url = f"https://{host}/apis/site/v2/sports/soccer/{slug}"
    rows, seen = [], set()

    # 1. Calendrier officiel complet des deux équipes (/teams/{id}/schedule)
    for tid in _find_team_ids(base_url, home_team, away_team):
        try:
            rs = requests.get(f"{base_url}/teams/{tid}/schedule", headers=_HDRS, timeout=8)
            if rs.status_code == 200:
                _parse_schedule_events((rs.json() or {}).get("events") or [], rows, seen)
        except Exception:
            continue

    # 2. Complément via scoreboard courant si nécessaire
    if len(rows) < 8:
        try:
            rb = requests.get(f"{base_url}/scoreboard", params={"limit": 100}, headers=_HDRS, timeout=8)
            if rb.status_code == 200:
                _parse_schedule_events((rb.json() or {}).get("events") or [], rows, seen)
        except Exception:
            pass

    if len(rows) < 8:
        return pd.DataFrame(), label
    df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    return df, label

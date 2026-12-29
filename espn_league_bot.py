from datetime import datetime
import requests
import pandas as pd
from federation_parse import norm_txt

_HDRS = {"User-Agent": "SmartStake-OfficialFeed/1.1"}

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

def _parse_espn_events(events: list, rows: list, seen: set) -> None:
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
        try:
            hg, ag = int(float(hc.get("score"))), int(float(ac.get("score")))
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
    url = f"https://{host}/apis/site/v2/sports/soccer/{slug}/scoreboard"
    yr = datetime.now().year
    rows, seen = [], set()

    # Interrogation par saison (sans date range limité) puis fallback scoreboard courant
    for params in ({"season": yr, "limit": 500}, {"season": yr - 1, "limit": 500}, {"limit": 200}):
        try:
            r = requests.get(url, params=params, headers=_HDRS, timeout=10)
            if r.status_code == 200:
                _parse_espn_events((r.json() or {}).get("events") or [], rows, seen)
            if len(rows) >= 40:
                break
        except Exception:
            continue

    if len(rows) < 8:
        return pd.DataFrame(), label
    df = pd.DataFrame(rows).drop_duplicates(subset=["Date", "HomeTeam", "AwayTeam"]).sort_values("Date").reset_index(drop=True)
    return df, label

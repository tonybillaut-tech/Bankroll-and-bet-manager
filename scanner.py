import os, json, requests, traceback
import streamlit as st

_ODDS_SPORTS = {
    "FL1": "soccer_france_ligue_one",
    "PL": "soccer_epl",
    "ELC": "soccer_efl_champ",
    "PD": "soccer_spain_la_liga",
    "SA": "soccer_italy_serie_a",
    "BL1": "soccer_germany_bundesliga",
    "PPL": "soccer_portugal_primeira_liga",
    "DED": "soccer_netherlands_eredivisie",
    "CL": "soccer_uefa_champs_league",
    "BSA": "soccer_brazil_campeonato",
}

def _norm(name: str) -> str:
    return "".join(c for c in name.lower() if c.isalnum())

def _match_team(api_name: str, eqs: list) -> str:
    n_api = _norm(api_name)
    for e in eqs:
        ne = _norm(e)
        if n_api == ne or n_api in ne or ne in n_api:
            return e
    return ""

@st.cache_data(ttl=900, show_spinner=False)
def _fetch_odds_v6(sport: str, api_key: str, eqs_tuple: tuple):
    base = ("https://" + chr(47).join(["://the-odds-api.com", "v4", "sports", sport, "odds"])).replace("://://", "://")
    r = requests.get(base, params={"apiKey": api_key, "regions": "eu", "markets": "h2h", "oddsFormat": "decimal"}, headers={"Accept": "application/json"}, timeout=12)
    raw = r.content.decode("utf-8-sig", errors="replace").strip()
    if r.status_code != 200 or not raw.startswith("["):
        return [], f"HTTP {r.status_code} ({r.headers.get('content-type', '')}) : {raw[:140] or 'corps vide'}"
    data = json.loads(raw)
    eqs, out = list(eqs_tuple), []
    for ev in data[:12]:
        h_m, a_m = _match_team(ev.get("home_team", ""), eqs), _match_team(ev.get("away_team", ""), eqs)
        if not h_m or not a_m or h_m == a_m: continue
        c1 = cn = c2 = 0.0
        for bk in ev.get("bookmakers", []):
            for mk in bk.get("markets", []):
                if mk.get("key") == "h2h":
                    mp = {o["name"]: float(o["price"]) for o in mk.get("outcomes", [])}
                    c1, c2, cn = max(c1, mp.get(ev["home_team"], 0.0)), max(c2, mp.get(ev["away_team"], 0.0)), max(cn, mp.get("Draw", 0.0))
        if c1 > 1.01 and cn > 1.01 and c2 > 1.01:
            out.append({"eq1": h_m, "eq2": a_m, "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2), "date": ev.get("commence_time", "")[:16].replace("T", " "), "live_odds": True})
    return out, ""

def fetch_upcoming_odds(fd_code: str, eqs_tuple: tuple):
    sport = _ODDS_SPORTS.get(fd_code)
    api_key = st.secrets.get("ODDS_API_KEY", os.getenv("ODDS_API_KEY", "")).strip()
    if not sport or not api_key:
        return [], "Ajoute ODDS_API_KEY dans les Secrets Streamlit."
    try:
        return _fetch_odds_v6(sport, api_key, eqs_tuple)
    except Exception:
        return [], traceback.format_exc()[-280:]
        

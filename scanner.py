import os, requests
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
def fetch_upcoming_odds(fd_code: str, eqs_tuple: tuple):
    sport = _ODDS_SPORTS.get(fd_code)
    api_key = st.secrets.get("ODDS_API_KEY", os.getenv("ODDS_API_KEY", "")).strip()
    eqs = list(eqs_tuple)
    if sport and api_key:
        try:
            s = chr(47)
            url = f"https:{s}{s}://the-odds-api.com{s}v4{s}sports{s}{sport}{s}odds"
            r = requests.get(url, params={"apiKey": api_key, "regions": "eu", "markets": "h2h", "oddsFormat": "decimal"}, headers={"User-Agent": "SmartStake/1.0"}, timeout=12)
            if r.status_code == 200 and r.text.strip():
                out = []
                for ev in r.json()[:12]:
                    h_m, a_m = _match_team(ev.get("home_team", ""), eqs), _match_team(ev.get("away_team", ""), eqs)
                    if not h_m or not a_m or h_m == a_m: continue
                    c1 = cn = c2 = 0.0
                    for bk in ev.get("bookmakers", []):
                        for mk in bk.get("markets", []):
                            if mk.get("key") == "h2h":
                                mp = {o["name"]: float(o["price"]) for o in mk.get("outcomes", [])}
                                c1, c2, cn = max(c1, mp.get(ev["home_team"], 0.0)), max(c2, mp.get(ev["away_team"], 0.0)), max(cn, mp.get("Draw", 0.0))
                    if c1 > 1.01 and cn > 1.01 and c2 > 1.01:
                        dt_s = ev.get("commence_time", "")[:16].replace("T", " ")
                        out.append({"eq1": h_m, "eq2": a_m, "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2), "date": dt_s, "live_odds": True})
                return out, ""
            return [], f"Réponse API ({r.status_code}) : {r.text[:120] or 'corps vide'}"
        except Exception as e:
            return [], str(e)
    return [], "Ajoute ODDS_API_KEY dans les Secrets Streamlit."
    

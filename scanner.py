import os, json, requests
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

BOOKMAKERS = {
    "Tous (Meilleure cote)": "",
    "Winamax": "winamax_fr",
    "Betclic": "betclic_fr",
    "Unibet": "unibet_fr",
    "Parions Sport": "parionssport_fr",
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
def _fetch_odds_v8(fd_code: str, sport: str, api_key: str, fd_token: str, bk_key: str, eqs_tuple: tuple):
    s = chr(47)
    eqs, out = list(eqs_tuple), []
    if sport and api_key:
        try:
            url = ("https://" + s.join(["://the-odds-api.com", "v4", "sports", sport, "odds"])).replace("://://", "://")
            hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36", "Accept": "application/json"}
            params = {"apiKey": api_key, "regions": "fr,eu", "markets": "h2h", "oddsFormat": "decimal"}
            if bk_key: params["bookmakers"] = bk_key
            r = requests.get(url, params=params, headers=hdrs, timeout=10)
            raw = r.content.decode("utf-8-sig", errors="replace").strip()
            if r.status_code == 200 and raw.startswith("["):
                for ev in json.loads(raw)[:12]:
                    h_m, a_m = _match_team(ev.get("home_team", ""), eqs), _match_team(ev.get("away_team", ""), eqs)
                    if not h_m or not a_m or h_m == a_m: continue
                    c1 = cn = c2 = 0.0
                    b1 = bn = b2 = ""
                    for bk in ev.get("bookmakers", []):
                        if bk_key and bk.get("key") != bk_key: continue
                        b_title = bk.get("title", "")
                        for mk in bk.get("markets", []):
                            if mk.get("key") == "h2h":
                                mp = {o["name"]: float(o["price"]) for o in mk.get("outcomes", [])}
                                if mp.get(ev["home_team"], 0.0) > c1: c1, b1 = mp[ev["home_team"]], b_title
                                if mp.get("Draw", 0.0) > cn: cn, bn = mp["Draw"], b_title
                                if mp.get(ev["away_team"], 0.0) > c2: c2, b2 = mp[ev["away_team"]], b_title
                    if c1 > 1.01 and cn > 1.01 and c2 > 1.01:
                        out.append({"eq1": h_m, "eq2": a_m, "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2), "b1": b1, "bn": bn, "b2": b2, "date": ev.get("commence_time", "")[:16].replace("T", " "), "live_odds": True})
                return out, ""
        except Exception:
            pass
    if fd_code and fd_token:
        try:
            fd_url = ("https://" + s.join(["api.football-data.org", "v4", "competitions", fd_code, "matches"])).replace("://://", "://")
            r2 = requests.get(fd_url, params={"status": "SCHEDULED"}, headers={"X-Auth-Token": fd_token}, timeout=10)
            if r2.status_code == 200:
                for m in r2.json().get("matches", [])[:10]:
                    h_m = _match_team(m["homeTeam"].get("shortName") or m["homeTeam"]["name"], eqs)
                    a_m = _match_team(m["awayTeam"].get("shortName") or m["awayTeam"]["name"], eqs)
                    if h_m and a_m and h_m != a_m:
                        out.append({"eq1": h_m, "eq2": a_m, "c1": 2.10, "cn": 3.30, "c2": 3.40, "b1": "", "bn": "", "b2": "", "date": m.get("utcDate", "")[:16].replace("T", " "), "live_odds": False})
                return out, ""
        except Exception as e:
            return [], str(e)
    return [], "Aucun flux disponible."

def fetch_upcoming_odds(fd_code: str, eqs_tuple: tuple, bookmaker_label: str = "Tous (Meilleure cote)"):
    sport = _ODDS_SPORTS.get(fd_code)
    api_key = st.secrets.get("ODDS_API_KEY", os.getenv("ODDS_API_KEY", "")).strip()
    fd_token = st.secrets.get("FD_TOKEN", os.getenv("FD_TOKEN", "")).strip()
    return _fetch_odds_v8(fd_code, sport or "", api_key, fd_token, BOOKMAKERS.get(bookmaker_label, ""), eqs_tuple)
    

import os, json, requests
import streamlit as st
from datetime import datetime, timezone
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params, calc_v5_darwin
from quant import predict_v6_quant
from apex import predict_v7_apex
try:
    from onglets.bt_core import fetch_odds_df
except ImportError:
    fetch_odds_df = None

_ODDS_SPORTS = {
    "FL1": "soccer_france_ligue_one", "PL": "soccer_epl", "ELC": "soccer_efl_champ",
    "PD": "soccer_spain_la_liga", "SA": "soccer_italy_serie_a", "BL1": "soccer_germany_bundesliga",
    "PPL": "soccer_portugal_primeira_liga", "DED": "soccer_netherlands_eredivisie",
    "CL": "soccer_uefa_champs_league", "BSA": "soccer_brazil_campeonato",
}
_EU_8 = ("🇫🇷 Ligue 1", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship", "🇪🇸 La Liga", "🇮🇹 Serie A", "🇩🇪 Bundesliga", "🇵🇹 Primeira Liga", "🇳🇱 Eredivisie")
BOOKMAKERS = {"Tous (Meilleure cote)": "", "Winamax": "winamax_fr", "Betclic": "betclic_fr", "Unibet": "unibet_fr", "Parions Sport": "parionssport_fr"}

def _norm(name: str) -> str:
    return "".join(c for c in name.lower() if c.isalnum())

def _match_team(api_name: str, eqs: list) -> str:
    n_api = _norm(api_name)
    for e in eqs:
        ne = _norm(e)
        if n_api == ne or n_api in ne or ne in n_api: return e
    return ""

@st.cache_data(ttl=120, show_spinner=False)
def _fetch_odds_v11(fd_code: str, sport: str, api_key: str, fd_token: str, bk_key: str, eqs_tuple: tuple):
    s = chr(47)
    now_s = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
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
                    dt_s = ev.get("commence_time", "")[:16].replace("T", " ")
                    if dt_s < now_s: continue
                    h_m, a_m = _match_team(ev.get("home_team", ""), eqs), _match_team(ev.get("away_team", ""), eqs)
                    if not h_m or not a_m or h_m == a_m: continue
                    c1 = cn = c2 = 0.0
                    b1 = bn = b2 = ""
                    for bk in ev.get("bookmakers", []):
                        if bk_key and bk.get("key") != bk_key: continue
                        bt = bk.get("title", "")
                        for mk in bk.get("markets", []):
                            if mk.get("key") == "h2h":
                                mp = {o["name"]: float(o["price"]) for o in mk.get("outcomes", [])}
                                if mp.get(ev["home_team"], 0.0) > c1: c1, b1 = mp[ev["home_team"]], bt
                                if mp.get("Draw", 0.0) > cn: cn, bn = mp["Draw"], bt
                                if mp.get(ev["away_team"], 0.0) > c2: c2, b2 = mp[ev["away_team"]], bt
                    if c1 > 1.01 and cn > 1.01 and c2 > 1.01:
                        out.append({"eq1": h_m, "eq2": a_m, "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2), "b1": b1, "bn": bn, "b2": b2, "date": dt_s, "live_odds": True})
                if out: return out, ""
        except Exception: pass
    if fd_code and fd_token:
        try:
            fd_url = ("https://" + s.join(["api.football-data.org", "v4", "competitions", fd_code, "matches"])).replace("://://", "://")
            r2 = requests.get(fd_url, params={"status": "SCHEDULED"}, headers={"X-Auth-Token": fd_token}, timeout=10)
            if r2.status_code == 200:
                for m in r2.json().get("matches", [])[:15]:
                    dt_s = m.get("utcDate", "")[:16].replace("T", " ")
                    if dt_s < now_s: continue
                    h_m = _match_team(m["homeTeam"].get("shortName") or m["homeTeam"]["name"], eqs)
                    a_m = _match_team(m["awayTeam"].get("shortName") or m["awayTeam"]["name"], eqs)
                    if h_m and a_m and h_m != a_m:
                        out.append({"eq1": h_m, "eq2": a_m, "c1": 2.10, "cn": 3.30, "c2": 3.40, "b1": "", "bn": "", "b2": "", "date": dt_s, "live_odds": False})
                return out, ""
            return [], f"Flux calendrier HTTP {r2.status_code}"
        except Exception as e: return [], str(e)
    return [], "Vérifie FD_TOKEN dans les Secrets Streamlit."

def fetch_upcoming_odds(fd_code: str, eqs_tuple: tuple, bookmaker_label: str = "Tous (Meilleure cote)"):
    sport = _ODDS_SPORTS.get(fd_code)
    api_key = st.secrets.get("ODDS_API_KEY", os.getenv("ODDS_API_KEY", "")).strip()
    fd_token = st.secrets.get("FD_TOKEN", st.secrets.get("FOOTBALL_DATA_KEY", os.getenv("FD_TOKEN", ""))).strip()
    return _fetch_odds_v11(fd_code, sport or "", api_key, fd_token, BOOKMAKERS.get(bookmaker_label, ""), eqs_tuple)

def scan_europe(db: dict, cap: float, is_pro: bool, bookmaker_label: str):
    hits = []
    for lig in _EU_8:
        fd = CHAMPIONNATS.get(lig)
        code_fd = next(iter(fd))
        df = fetch_odds_df(fd) if fetch_odds_df else fetch_matches(fd)[0]
        if df is None or df.empty: continue
        cfg = get_v4_params(db, fd)
        dg, qc, ac = cfg.get("darwin_genes"), cfg.get("quant_params"), cfg.get("apex_params")
        cands_m = [(float(cfg.get("darwin_roi") or -998), "🦖 V5")]
        if is_pro: cands_m.extend([(float(cfg.get("quant_roi") or -999), "⚛️ V6"), (float(cfg.get("apex_roi") or -999), "👑 V7")])
        _, mot = max(cands_m)
        eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))
        evs, _ = fetch_upcoming_odds(code_fd, tuple(eqs), bookmaker_label)
        flag = next(iter(lig.split()))
        for ev in evs[:5]:
            if "V7" in mot and (ax := predict_v7_apex(df, ev["eq1"], ev["eq2"], dg, qc, ac)): t1, tn, t2 = ax["p1"]*100, ax["pn"]*100, ax["p2"]*100
            elif "V6" in mot and (qr := predict_v6_quant(df, ev["eq1"], ev["eq2"], ev["c1"], ev["cn"], ev["c2"], qc)): t1, tn, t2 = qr["p1"]*100, qr["pn"]*100, qr["p2"]*100
            else: t1, tn, t2, _, _ = calc_v5_darwin(df, ev["eq1"], ev["eq2"], cloud_genome=dg)
            ts = max(1.0, t1 + tn + t2)
            for ls, cts, crs, bkn in [(f"Victoire {ev['eq1']} (1)", ts/max(1.0, t1), ev["c1"], ev.get("b1", "")), ("Match Nul (N)", ts/max(1.0, tn), ev["cn"], ev.get("bn", "")), (f"Victoire {ev['eq2']} (2)", ts/max(1.0, t2), ev["c2"], ev.get("b2", ""))]:
                eds = ((crs / cts) - 1.0) * 100.0
                if eds >= 8.0 and crs >= 1.50:
                    hits.append({"lig": lig, "flag": flag, "code": code_fd, "mot": mot, "eq1": ev["eq1"], "eq2": ev["eq2"], "date": ev["date"], "lbl": ls, "cr": crs, "ct": round(cts, 2), "ed": round(eds, 1), "mise": round(min(cap, ((cap*0.05)*(crs/2.0))/max(0.1, crs-1.0)), 2), "bk": bkn, "c1": ev["c1"], "cn": ev["cn"], "c2": ev["c2"], "live": ev["live_odds"]})
    return sorted(hits, key=lambda x: x["ed"], reverse=True)[:5]
                                    

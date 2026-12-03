import gc, io, os, urllib3
from datetime import datetime
import pandas as pd
import requests
import streamlit as st
from database import load_db, save_db, SUPABASE_URL, _sb_headers
from algo_v2 import calc_v2
from algo_v3 import calc_v3_dixon_coles
from algo_v4 import calc_v4_meta
from algo_v5 import calc_v5_darwin

urllib3.disable_warnings()
FD_TOKEN = st.secrets.get("FD_TOKEN", "d2193c7f2b1e47458dbed1b4e8c10732")
_HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36", "Accept": "text/csv,text/plain,*/*", "Referer": "https://football-data.co.uk"}

CHAMPIONNATS = {
    "🇫🇷 Ligue 1": ("FL1", "F1"), "🇫🇷 Ligue 2": ("FL2", "F2"),
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League": ("PL", "E0"), "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship": ("ELC", "E1"),
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League One": ("EL1", "E2"), "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League Two": ("EL2", "E3"),
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 National League": ("ENL", "EC"),
    "🇪🇸 La Liga": ("PD", "SP1"), "🇪🇸 Segunda División": ("SD", "SP2"),
    "🇮🇹 Serie A": ("SA", "I1"), "🇮🇹 Serie B": ("SB", "I2"),
    "🇩🇪 Bundesliga": ("BL1", "D1"), "🇩🇪 2. Bundesliga": ("BL2", "D2"),
    "🇵🇹 Primeira Liga": ("PPL", "P1"), "🇳🇱 Eredivisie": ("DED", "N1"),
    "🇧🇪 Jupiler Pro League": ("BJL", "B1"), "🇹🇷 Süper Lig": ("TSL", "T1"),
    "🏴󠁧󠁢󠁳󠁣󠁴󠁿 Scottish Premiership": ("SPL", "SC0"), "🏴󠁧󠁢󠁳󠁣󠁴󠁿 Scottish Championship": ("SC1", "SC1"),
    "🇬🇷 Super League": ("GSL", "G1"),
    "🇦🇷 Argentine Primera": ("ASL", "NEW:ARG"), "🇦🇹 Autriche Bundesliga": ("ABL", "NEW:AUT"),
    "🇧🇷 Brasileirão": ("BSA", "NEW:BRA"), "🇨🇳 Chine Super League": ("CSL", "NEW:CHN"),
    "🇩🇰 Danemark Superliga": ("DSU", "NEW:DNK"), "🇫🇮 Finlande Veikkausliiga": ("VEI", "NEW:FIN"),
    "🇮🇪 Irlande Premier": ("IRP", "NEW:IRL"), "🇯🇵 Japon J1 League": ("JJL", "NEW:JPN"),
    "🇲🇽 Mexique Liga MX": ("LMX", "NEW:MEX"), "🇳🇴 Norvège Eliteserien": ("TIP", "NEW:NOR"),
    "🇵🇱 Pologne Ekstraklasa": ("PEK", "NEW:POL"), "🇷🇴 Roumanie Liga I": ("RL1", "NEW:ROU"),
    "🇸🇪 Suède Allsvenskan": ("ALL", "NEW:SWE"), "🇨🇭 Suisse Super League": ("SSL", "NEW:SWZ"),
    "🇺🇸 États-Unis MLS": ("MLS", "NEW:USA"),
    "🇪🇺 Ligue des Champions": ("CL", "CL"), "🌍 Coupe du Monde FIFA": ("WC", "WC")
}

def _saisons_auto():
    now = datetime.now()
    y = now.year % 100 if now.month >= 8 else (now.year - 1) % 100
    return (f"{y:02d}{y+1:02d}", f"{y-1:02d}{y:02d}")

def _fix_txt(val) -> str:
    s = str(val or "").strip()
    for enc in ("cp1252", "latin-1"):
        try:
            fixed = s.encode(enc).decode("utf-8")
            if fixed != s: return fixed
        except Exception: pass
    return s

def _parse_csv_df(txt: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(txt))
    ren = {"Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG", "Res": "FTR", "PSCH": "B365H", "PSCD": "B365D", "PSCA": "B365A", "AvgH": "B365H", "AvgD": "B365D", "AvgA": "B365A", "MaxH": "B365H", "MaxD": "B365D", "MaxA": "B365A"}
    df = df.rename(columns={k: v for k, v in ren.items() if k in df.columns and v not in df.columns})
    if not {"HomeTeam", "AwayTeam", "FTR"}.issubset(df.columns): return pd.DataFrame()
    df = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"])
    df["HomeTeam"] = df["HomeTeam"].map(_fix_txt)
    df["AwayTeam"] = df["AwayTeam"].map(_fix_txt)
    return df.reset_index(drop=True)

def get_cap(user_data: dict) -> float:
    if not isinstance(user_data, dict): return 20.0
    cap = float(user_data.get("capital_depart") or 20.0)
    for p in (user_data.get("paris") or []):
        if not isinstance(p, dict): continue
        st_p = str(p.get("Statut", ""))
        mise, cote = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0), float(p.get("Cote", 1.0) or 1.0)
        if "✅" in st_p or "Gagné" in st_p: cap += mise * (cote - 1.0)
        elif "❌" in st_p or "Perdu" in st_p or "⏳" in st_p or "cours" in st_p: cap -= mise
    return round(cap, 2)

def get_v4_params(db: dict, league_code) -> dict:
    key = next(iter(league_code)) if isinstance(league_code, (tuple, list)) else str(league_code)
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    return meta.get(key, {"C": 0.5, "alpha": 0.80, "trained": False, "roi_bt": 0.0, "paris_bt": 0})

def save_v4_params(db: dict, league_code, C_val: float, alpha_val: float, roi_bt: float, paris_bt: int):
    key = next(iter(league_code)) if isinstance(league_code, (tuple, list)) else str(league_code)
    db.setdefault("_v4_meta", {})[key] = {"C": float(C_val), "alpha": round(float(alpha_val), 2), "trained": True, "roi_bt": round(float(roi_bt), 1), "paris_bt": int(paris_bt)}
    try:
        r = requests.post(f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id", headers=_sb_headers(), json={"user_id": "_v4_meta", "v4_meta": db["_v4_meta"]}, timeout=8)
        if r.status_code not in (200, 201, 204): st.error(f"Erreur Supabase ({r.status_code})")
        else: st.rerun()
    except Exception as e: st.error(f"Erreur réseau Supabase : {e}")

@st.cache_data(ttl=1800, max_entries=2, show_spinner=False)
def _fetch_matches_cached(codes):
    fd_code, csv_code = codes
    err_api = ""
    if str(csv_code).startswith("NEW:"):
        cc = csv_code.split(":", 1)[1]
        try:
            rc = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/new/", cc, ".csv"]), headers=_HDRS, timeout=12, verify=False)
            if rc.status_code == 200:
                df = _parse_csv_df(rc.content.decode("utf-8", errors="replace")).tail(380).reset_index(drop=True)
                if len(df) >= 20: return df, ""
        except Exception as e: err_api = str(e)
    elif csv_code and csv_code not in ("CL", "WC"):
        dfs = []
        for s in _saisons_auto():
            try:
                rc = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/mmz4281/", s, "/", csv_code, ".csv"]), headers=_HDRS, timeout=12, verify=False)
                if rc.status_code == 200:
                    d_s = _parse_csv_df(rc.content.decode("cp1252", errors="replace"))
                    if not d_s.empty: dfs.append(d_s)
            except Exception: pass
        if dfs:
            df_all = pd.concat(dfs[::-1], ignore_index=True).tail(380).reset_index(drop=True)
            if len(df_all) >= 20: return df_all, ""

    try:
        r = requests.get("".join(["ht", "tps:", "//", "api.football-data.org/v4/competitions/", fd_code, "/matches?status=FINISHED"]), headers={"X-Auth-Token": FD_TOKEN}, timeout=12, verify=False)
        if r.status_code == 200:
            rows = []
            for m in r.json().get("matches", []):
                ft = m.get("score", {}).get("fullTime", {})
                hg, ag = ft.get("home"), ft.get("away")
                if hg is not None and ag is not None:
                    rows.append({"HomeTeam": _fix_txt(m["homeTeam"].get("shortName") or m["homeTeam"]["name"]), "AwayTeam": _fix_txt(m["awayTeam"].get("shortName") or m["awayTeam"]["name"]), "FTHG": int(hg), "FTAG": int(ag), "FTR": "H" if hg > ag else ("A" if ag > hg else "D")})
            if rows: return pd.DataFrame(rows), ""
        else: err_api = f"HTTP {r.status_code}"
    except Exception as e: err_api = str(e)
    return pd.DataFrame(), err_api

def fetch_matches(codes):
    hist = st.session_state.setdefault("_cached_league_list", [])
    if codes not in hist:
        if len(hist) >= 2: _fetch_matches_cached.clear(); hist.clear(); gc.collect()
        hist.append(codes)
    return _fetch_matches_cached(codes)

from tracker import poisson_score, check_results
        

import gc, io, os, urllib3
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

CHAMPIONNATS = {
    "🇫🇷 Ligue 1": ("FL1", "F1"),
    "🇫🇷 Ligue 2": ("FL2", "F2"),
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League": ("PL", "E0"),
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship": ("ELC", "E1"),
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League One": ("EL1", "E2"),
    "🇪🇸 La Liga": ("PD", "SP1"),
    "🇪🇸 Segunda División": ("SD", "SP2"),
    "🇮🇹 Serie A": ("SA", "I1"),
    "🇮🇹 Serie B": ("SB", "I2"),
    "🇩🇪 Bundesliga": ("BL1", "D1"),
    "🇩🇪 2. Bundesliga": ("BL2", "D2"),
    "🇵🇹 Primeira Liga": ("PPL", "P1"),
    "🇳🇱 Eredivisie": ("DED", "N1"),
    "🇧🇪 Jupiler Pro League": ("BJL", "B1"),
    "🇹🇷 Süper Lig": ("TSL", "T1"),
    "🏴󠁧󠁢󠁳󠁣󠁴󠁿 Scottish Premiership": ("SPL", "SC0"),
    "🇬🇷 Super League": ("GSL", "G1"),
    "🇧🇷 Brasileirão": ("BSA", "BSA"),
    "🇪🇺 Ligue des Champions": ("CL", "CL")
}

def _fix_txt(val) -> str:
    s = str(val or "").strip()
    for enc in ("cp1252", "latin-1"):
        try:
            fixed = s.encode(enc).decode("utf-8")
            if fixed != s:
                return fixed
        except Exception:
            pass
    return s

def get_cap(user_data: dict) -> float:
    if not isinstance(user_data, dict):
        return 20.0
    cap = float(user_data.get("capital_depart") or 20.0)
    paris = user_data.get("paris")
    if not isinstance(paris, list):
        return round(cap, 2)
    for p in paris:
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        mise = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
        cote = float(p.get("Cote", 1.0) or 1.0)
        if "✅" in st_p or "Gagné" in st_p:
            cap += mise * (cote - 1.0)
        elif "❌" in st_p or "Perdu" in st_p or "⏳" in st_p or "cours" in st_p:
            cap -= mise
    return round(cap, 2)

def get_v4_params(db: dict, league_code) -> dict:
    key = next(iter(league_code)) if isinstance(league_code, (tuple, list)) else str(league_code)
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    return meta.get(key, {"C": 0.5, "alpha": 0.80, "trained": False, "roi_bt": 0.0, "paris_bt": 0})

def save_v4_params(db: dict, league_code, C_val: float, alpha_val: float, roi_bt: float, paris_bt: int):
    key = next(iter(league_code)) if isinstance(league_code, (tuple, list)) else str(league_code)
    if "_v4_meta" not in db or not isinstance(db["_v4_meta"], dict):
        db["_v4_meta"] = {}
    db["_v4_meta"][key] = {
        "C": float(C_val), "alpha": round(float(alpha_val), 2), "trained": True,
        "roi_bt": round(float(roi_bt), 1), "paris_bt": int(paris_bt)
    }
    try:
        r = requests.post(f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id", headers=_sb_headers(), json={"user_id": "_v4_meta", "v4_meta": db["_v4_meta"]}, timeout=8)
        if r.status_code not in (200, 201, 204):
            st.error(f"Erreur sauvegarde Supabase ({r.status_code}) : {r.text}")
        else:
            st.rerun()
    except Exception as e:
        st.error(f"Erreur réseau Supabase : {e}")

@st.cache_data(ttl=1800, max_entries=2, show_spinner=False)
def _fetch_matches_cached(codes):
    fd_code, csv_code = codes
    err_api = ""
    try:
        url = "".join(["ht", "tps:", "//", "api.football-data.org/v4/competitions/", fd_code, "/matches?status=FINISHED"])
        r = requests.get(url, headers={"X-Auth-Token": FD_TOKEN}, timeout=12, verify=False)
        if r.status_code == 200:
            rows = []
            for m in r.json().get("matches", []):
                ft = m.get("score", {}).get("fullTime", {})
                hg, ag = ft.get("home"), ft.get("away")
                if hg is not None and ag is not None:
                    rows.append({
                        "HomeTeam": _fix_txt(m["homeTeam"].get("shortName") or m["homeTeam"]["name"]),
                        "AwayTeam": _fix_txt(m["awayTeam"].get("shortName") or m["awayTeam"]["name"]),
                        "FTHG": int(hg), "FTAG": int(ag),
                        "FTR": "H" if hg > ag else ("A" if ag > hg else "D")
                    })
            if rows:
                return pd.DataFrame(rows), ""
        else:
            err_api = f"HTTP {r.status_code}"
    except Exception as e:
        err_api = str(e)

    if csv_code and csv_code not in ("CL", "BSA"):
        for s in ("2526", "2425"):
            try:
                u_csv = "".join(["ht", "tps:", "//", "www.football-data.co.uk/mmz4281/", s, "/", csv_code, ".csv"])
                rc = requests.get(u_csv, headers={"User-Agent": "Mozilla/5.0"}, timeout=12, verify=False)
                if rc.status_code == 200:
                    try:
                        txt = rc.content.decode("utf-8")
                    except UnicodeDecodeError:
                        txt = rc.content.decode("cp1252", errors="replace")
                    df = pd.read_csv(io.StringIO(txt)).dropna(subset=['HomeTeam', 'AwayTeam', 'FTR'])
                    if len(df) >= 20:
                        df["HomeTeam"] = df["HomeTeam"].map(_fix_txt)
                        df["AwayTeam"] = df["AwayTeam"].map(_fix_txt)
                        return df.reset_index(drop=True), ""
            except Exception:
                pass
    return pd.DataFrame(), err_api

def fetch_matches(codes):
    hist = st.session_state.setdefault("_cached_league_list", [])
    if codes not in hist:
        if len(hist) >= 2:
            _fetch_matches_cached.clear()
            hist.clear()
            gc.collect()
        hist.append(codes)
    return _fetch_matches_cached(codes)

from tracker import poisson_score, check_results
    

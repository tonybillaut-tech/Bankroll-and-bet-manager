import pandas as pd
import streamlit as st
from database import load_db, save_db, SUPABASE_URL, _sb_headers, HTTP_SESS
from moteur_fetch import _TIER1_FD, fetch_csv_tier, fetch_fd_live, attach_csv_odds

CHAMPIONNATS = {
    "🇫🇷 Ligue 1": ("FL1", "F1"), "🇫🇷 Ligue 2": ("FL2", "F2"),
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League": ("PL", "E0"), "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship": ("ELC", "E1"),
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League One": ("EL1", "E2"), "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League Two": ("EL2", "E3"),
    "🏴󠁧󠁢󠁥󠁮󠁧󠁿 National League": ("ENL", "EC"),
    "🇪🇸 La Liga": ("PD", "SP1"), "🇪🇸 Segunda División": ("SD", "SP2"),
    "🇮🇹 Serie A": ("SA", "I1"), "🇮🇹 Serie B": ("I2", "I2"),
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
    "🇪🇺 Ligue des Champions": ("CL", "CL"), "🌍 Coupe du Monde FIFA": ("WC", "WC"),
}

def get_cap(user_data: dict) -> float:
    if not isinstance(user_data, dict):
        return 20.0
    cap = float(user_data.get("capital_depart") or 20.0)
    for p in (user_data.get("paris") or []):
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        mise, cote = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0), float(p.get("Cote", 1.0) or 1.0)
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
    db.setdefault("_v4_meta", {})[key] = {
        "C": float(C_val),
        "alpha": round(float(alpha_val), 2),
        "trained": True,
        "roi_bt": round(float(roi_bt), 1),
        "paris_bt": int(paris_bt),
    }
    try:
        r = HTTP_SESS.post(
            f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id",
            headers=_sb_headers(),
            json={"user_id": "_v4_meta", "v4_meta": db["_v4_meta"]},
            timeout=8,
        )
        if r.status_code not in (200, 201, 204):
            st.error(f"Erreur Supabase ({r.status_code})")
        else:
            st.rerun()
    except Exception as e:
        st.error(f"Erreur réseau Supabase : {e}")

@st.cache_data(ttl=1800, max_entries=16, show_spinner=False)
def fetch_matches(codes):
    fd_code, csv_code = codes
    err_api, df_csv = "", pd.DataFrame()
    try:
        df_csv = fetch_csv_tier(csv_code)
    except Exception as e:
        err_api = str(e)
    if fd_code in _TIER1_FD:
        try:
            df_live, err_fd = fetch_fd_live(fd_code)
            if len(df_live) >= 15:
                df_live = attach_csv_odds(df_live, df_csv)
                df_live.attrs["source"] = "Live FD API"
                df_live.attrs["last_date"] = str(df_live["Date"].iloc[-1]) if "Date" in df_live.columns else ""
                return df_live.tail(380).reset_index(drop=True), ""
            if err_fd:
                err_api = err_fd
        except Exception as e:
            err_api = str(e)
    if not df_csv.empty and len(df_csv) >= 20:
        df_csv.attrs["source"] = "CSV Football-Data"
        df_csv.attrs["last_date"] = str(df_csv["Date"].iloc[-1]) if "Date" in df_csv.columns else ""
        return df_csv, ""
    return pd.DataFrame(), err_api

from algo_v2 import calc_v2
from algo_v3 import calc_v3_dixon_coles
from algo_v4 import calc_v4_meta
from algo_v5 import calc_v5_darwin
from tracker import poisson_score, check_results


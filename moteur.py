import io, urllib3
from datetime import datetime
import pandas as pd
import streamlit as st
from database import load_db, save_db, SUPABASE_URL, _sb_headers, HTTP_SESS
from algo_v2 import calc_v2
from algo_v3 import calc_v3_dixon_coles
from algo_v4 import calc_v4_meta
from algo_v5 import calc_v5_darwin

urllib3.disable_warnings()
FD_TOKEN = st.secrets.get("FD_TOKEN", "d2193c7f2b1e47458dbed1b4e8c10732")
_HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36", "Accept": "text/csv,text/plain,*/*", "Referer": "".join(["ht", "tps:", "//", "football-data.co.uk"])}
_TIER1_FD = {"FL1", "PL", "ELC", "PD", "SA", "BL1", "DED", "PPL", "BSA", "CL", "WC"}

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
    df = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).copy()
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
        r = HTTP_SESS.post(f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id", headers=_sb_headers(), json={"user_id": "_v4_meta", "v4_meta": db["_v4_meta"]}, timeout=8)
        if r.status_code not in (200, 201, 204): st.error(f"Erreur Supabase ({r.status_code})")
        else: st.rerun()
    except Exception as e: st.error(f"Erreur réseau Supabase : {e}")

def _fetch_csv_tier(csv_code: str) -> pd.DataFrame:
    base_csv = "".join(["ht", "tps:", "//", "www.football-data.co.uk/"])
    if str(csv_code).startswith("NEW:"):
        cc = csv_code.split(":", 1)[1]
        rc = HTTP_SESS.get(f"{base_csv}new/{cc}.csv", headers=_HDRS, timeout=12, verify=False)
        return _parse_csv_df(rc.content.decode("utf-8", errors="replace")).tail(380).reset_index(drop=True) if rc.status_code == 200 else pd.DataFrame()
    if csv_code and csv_code not in ("CL", "WC"):
        s_cur, s_prev = _saisons_auto()
        rc = HTTP_SESS.get(f"{base_csv}mmz4281/{s_cur}/{csv_code}.csv", headers=_HDRS, timeout=12, verify=False)
        df_cur = _parse_csv_df(rc.content.decode("cp1252", errors="replace")) if rc.status_code == 200 else pd.DataFrame()
        if len(df_cur) >= 25:
            return df_cur.tail(380).reset_index(drop=True)
        rp = HTTP_SESS.get(f"{base_csv}mmz4281/{s_prev}/{csv_code}.csv", headers=_HDRS, timeout=12, verify=False)
        df_prev = _parse_csv_df(rp.content.decode("cp1252", errors="replace")) if rp.status_code == 200 else pd.DataFrame()
        dfs = [d for d in (df_prev, df_cur) if not d.empty]
        if dfs: return pd.concat(dfs, ignore_index=True).tail(380).reset_index(drop=True)
    return pd.DataFrame()

def _fetch_fd_live(fd_code: str) -> tuple[pd.DataFrame, str]:
    base_fd = "".join(["ht", "tps:", "//", "api.football-data.org/v4/competitions/"])
    r = HTTP_SESS.get(f"{base_fd}{fd_code}/matches?status=FINISHED", headers={"X-Auth-Token": FD_TOKEN}, timeout=12, verify=False)
    if r.status_code != 200: return pd.DataFrame(), f"HTTP {r.status_code}"
    rows = []
    for m in r.json().get("matches", []):
        ft = m.get("score", {}).get("fullTime", {})
        if ft.get("home") is None or ft.get("away") is None: continue
        h, a = int(ft["home"]), int(ft["away"])
        dt_s = str(m.get("utcDate", ""))[:10]
        dt_fr = f"{dt_s[8:10]}/{dt_s[5:7]}/{dt_s[:4]}" if len(dt_s) == 10 else ""
        rows.append({"Date": dt_fr, "HomeTeam": _fix_txt(m["homeTeam"].get("shortName") or m["homeTeam"]["name"]), "AwayTeam": _fix_txt(m["awayTeam"].get("shortName") or m["awayTeam"]["name"]), "FTHG": h, "FTAG": a, "FTR": "H" if h > a else ("A" if a > h else "D")})
    return (pd.DataFrame(rows), "")

@st.cache_data(ttl=1800, max_entries=16, show_spinner=False)
def fetch_matches(codes):
    fd_code, csv_code = codes
    err_api, df_csv = "", pd.DataFrame()
    try: df_csv = _fetch_csv_tier(csv_code)
    except Exception as e: err_api = str(e)
    if fd_code in _TIER1_FD:
        try:
            df_live, err_fd = _fetch_fd_live(fd_code)
            if len(df_live) >= 15:
                if not df_csv.empty and {"B365H", "B365D", "B365A"}.issubset(df_csv.columns):
                    odds_map = {(r["HomeTeam"][:6].lower(), r["AwayTeam"][:6].lower()): (r["B365H"], r["B365D"], r["B365A"]) for _, r in df_csv.iterrows()}
                    od = [odds_map.get((r["HomeTeam"][:6].lower(), r["AwayTeam"][:6].lower()), (None, None, None)) for _, r in df_live.iterrows()]
                    df_live["B365H"], df_live["B365D"], df_live["B365A"] = [x[0] for x in od], [x[1] for x in od], [x[2] for x in od]
                df_live.attrs["source"] = "Live FD API"
                df_live.attrs["last_date"] = str(df_live["Date"].iloc[-1]) if "Date" in df_live.columns else ""
                return df_live.tail(380).reset_index(drop=True), ""
            if err_fd: err_api = err_fd
        except Exception as e: err_api = str(e)
    if not df_csv.empty and len(df_csv) >= 20:
        df_csv.attrs["source"] = "CSV Football-Data"
        df_csv.attrs["last_date"] = str(df_csv["Date"].iloc[-1]) if "Date" in df_csv.columns else ""
        return df_csv, ""
    return pd.DataFrame(), err_api

from tracker import poisson_score, check_results

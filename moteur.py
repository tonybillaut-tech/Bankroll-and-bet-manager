import pandas as pd
import streamlit as st
from database import load_db, save_db, SUPABASE_URL, _sb_headers, HTTP_SESS
from data_quality_guard import audit_match_df
from federation_bot import fetch_federation_official_df
from moteur_fetch import (
    _DEFAULT_TIER1_FD,
    get_available_fd_competitions,
    fetch_csv_tier,
    fetch_fd_live,
    attach_csv_odds,
)
from persistent_df_cache import save_cached_df
from sportsdb_bot import auto_fetch_sportsdb_df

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
    "🇮🇱 Israeli Premier League": ("ILH", "ESPN:isr.1"),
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

@st.cache_data(ttl=1800, max_entries=24, show_spinner=False)
def fetch_matches(codes, home_team: str = "", away_team: str = "", league_hint: str = ""):
    fd_code, csv_code = codes if isinstance(codes, (tuple, list)) and len(codes) == 2 else ("", "")
    err_api, df_csv = "", pd.DataFrame()
    candidates: list[tuple[int, pd.DataFrame]] = []

    # 1. Source CSV Football-Data
    if csv_code and not str(csv_code).startswith("ESPN:"):
        try:
            df_csv = fetch_csv_tier(csv_code, home_team=home_team, away_team=away_team)
            if not df_csv.empty and len(df_csv) >= 15:
                v_csv = audit_match_df(df_csv, home_team=home_team, away_team=away_team, source_name="CSV Football-Data")
                if v_csv["valid"]:
                    df_csv.attrs.setdefault("source", f"CSV Football-Data — {v_csv['summary']}")
                    df_csv.attrs["last_date"] = str(df_csv["Date"].iloc[-1]) if "Date" in df_csv.columns else ""
                    candidates.append((v_csv["score"], df_csv))
        except Exception as e:
            err_api = str(e)

    # 2. Source Live Football-Data API (vérification dynamique des droits du token)
    active_fd = set(get_available_fd_competitions().keys()) or _DEFAULT_TIER1_FD
    if fd_code and fd_code in active_fd:
        try:
            df_live, err_fd = fetch_fd_live(fd_code, home_team=home_team, away_team=away_team)
            if len(df_live) >= 15:
                df_live = attach_csv_odds(df_live, df_csv)
                v_live = audit_match_df(df_live, home_team=home_team, away_team=away_team, source_name="Live FD API")
                if v_live["valid"]:
                    df_live.attrs["source"] = f"Live FD API — {v_live['summary']}"
                    df_live.attrs["last_date"] = str(df_live["Date"].iloc[-1]) if "Date" in df_live.columns else ""
                    # Bonus +5 pour privilégier le flux temps réel à qualité égale
                    candidates.append((v_live["score"] + 5, df_live.tail(380).reset_index(drop=True)))
            elif err_fd:
                err_api = err_fd
        except Exception as e:
            err_api = str(e)

    # 3. Relais autonome (ESPN + Portails Officiels + TheSportsDB) si absent ou invalide
    if not candidates and (home_team and away_team or league_hint):
        effective_hint = league_hint or ("Israeli Premier League" if fd_code == "ILH" else str(fd_code))
        try:
            df_fed, _ = fetch_federation_official_df(home_team, away_team, league_hint=effective_hint)
            if not df_fed.empty:
                sc_fed = int(df_fed.attrs.get("quality_score", 75))
                candidates.append((sc_fed, df_fed.tail(380).reset_index(drop=True)))
        except Exception as e:
            err_api = str(e)

        if not candidates:
            try:
                df_sdb, _ = auto_fetch_sportsdb_df(home_team, away_team, league_hint=effective_hint)
                if not df_sdb.empty:
                    sc_sdb = int(df_sdb.attrs.get("quality_score", 70))
                    candidates.append((sc_sdb, df_sdb.tail(380).reset_index(drop=True)))
            except Exception as e:
                err_api = str(e)

    # 4. Arbitrage critique : sélection de la source ayant le plus haut score de fiabilité
    if candidates:
        candidates.sort(key=lambda x: x[0], reverse=True)
        best_df = candidates[0][1]
        lbl_ds = league_hint or (f"{home_team} vs {away_team}".strip(" vs") if (home_team or away_team) else f"Ligue {fd_code or csv_code}")
        save_cached_df(best_df, home_team or str(fd_code), away_team or str(csv_code), league_hint or str(fd_code), lbl_ds)
        return best_df, ""

    return pd.DataFrame(), err_api or "Aucune source fiable trouvée après audit qualité"

from algo_v2 import calc_v2
from algo_v3 import calc_v3_dixon_coles
from algo_v4 import calc_v4_meta
from algo_v5 import calc_v5_darwin
from tracker import poisson_score, check_results

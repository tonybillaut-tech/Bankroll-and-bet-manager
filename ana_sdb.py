import pandas as pd
import streamlit as st
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params
from ana_core import pick_opt
from sportsdb_bot import auto_fetch_sportsdb_df

def _build_odds_fallback_df(t1: str, t2: str, c1: float = 2.40, cn: float = 3.30, c2: float = 2.90) -> pd.DataFrame:
    """Crée un cadre minimal neutre quand un championnat exotique est absent de Football-Data et TheSportsDB."""
    rows = []
    for i in range(10):
        rows.append({
            "Date": f"2026-11-{10 + i:02d}",
            "HomeTeam": t1 if i % 2 == 0 else t2,
            "AwayTeam": t2 if i % 2 == 0 else t1,
            "FTHG": 1,
            "FTAG": 1,
            "FTR": "D",
            "B365H": round(float(c1 or 2.40), 2),
            "B365D": round(float(cn or 3.30), 2),
            "B365A": round(float(c2 or 2.90), 2),
        })
    df = pd.DataFrame(rows)
    df.attrs["source"] = "Mode Cotes Marché (Sans historique CSV)"
    df.attrs["last_date"] = "2026-11-19"
    return df

def try_sportsdb_fallback(t1_raw: str, t2_raw: str, c_lbl: str, allow_odds_only: bool = True) -> bool:
    df_sdb, lg_sdb = auto_fetch_sportsdb_df(t1_raw, t2_raw)
    if isinstance(df_sdb, pd.DataFrame) and len(df_sdb) >= 5:
        st.session_state["custom_df"] = df_sdb
        st.session_state["_custom_df_label"] = lg_sdb or "TheSportsDB"
        st.session_state["a_lig"] = c_lbl
        st.session_state["a_eq1"] = t1_raw
        st.session_state["a_eq2"] = t2_raw
        return True
    if allow_odds_only and t1_raw and t2_raw:
        kc = st.session_state.get("_keep_cotes") or (2.40, 3.30, 2.90)
        st.session_state["custom_df"] = _build_odds_fallback_df(t1_raw, t2_raw, kc[0], kc[1], kc[2])
        st.session_state["_custom_df_label"] = "Mode Cotes Marché (Championnat externe)"
        st.session_state["a_lig"] = c_lbl
        st.session_state["a_eq1"] = t1_raw
        st.session_state["a_eq2"] = t2_raw
        return True
    return False

def load_league_and_bot_ui(db: dict, fr: bool):
    cdf, c_lbl = st.session_state.get("custom_df"), ("📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)")
    opts = ([c_lbl] if isinstance(cdf, pd.DataFrame) and len(cdf) >= 5 else []) + list(CHAMPIONNATS.keys())
    ligue = pick_opt("🏟️ Compétition" if fr else "🏟️ Competition", opts, "a_lig")
    if ligue.startswith("📂"):
        df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), "CUSTOM"
        lg_sub = str(st.session_state.get("_custom_df_label") or "CSV")
        st.caption(f"🌐 **{lg_sub}** • **{len(df)} matchs** chargés" if fr else f"🌐 **{lg_sub}** • **{len(df)} matches** loaded")
    else:
        fd = CHAMPIONNATS.get(ligue)
        code_fd, v4c = next(iter(fd)), get_v4_params(db, fd)
        with st.spinner("Chargement..." if fr else "Loading..."):
            df, err = fetch_matches(fd)
        if df.empty:
            st.error(f"⚠️ Flux indisponible ({err})." if fr else f"⚠️ Feed unavailable ({err}).")
            return ligue, pd.DataFrame(), {}, "", c_lbl
        st.caption(f"✅ **{len(df)} matchs** • Calibration IA active" if fr else f"✅ **{len(df)} matches** • AI calibration active")

    with st.expander("🌐 Championnat hors liste ? (Bot auto TheSportsDB)" if fr else "🌐 League not listed? (Auto TheSportsDB Bot)", expanded=False):
        b1, b2 = st.columns(2)
        e1 = b1.text_input("Équipe 1" if fr else "Team 1", placeholder="Ittihad Kalba", key="ana_sdb_e1")
        e2 = b2.text_input("Équipe 2" if fr else "Team 2", placeholder="Baniyas", key="ana_sdb_e2")
        if st.button("🔎 Charger le championnat automatiquement" if fr else "🔎 Auto-load league history", key="ana_btn_sdb", disabled=(not e1 or not e2), use_container_width=True):
            with st.spinner("Recherche sur TheSportsDB..." if fr else "Searching TheSportsDB..."):
                if try_sportsdb_fallback(e1.strip(), e2.strip(), c_lbl, allow_odds_only=True):
                    st.rerun()
    return ligue, df, v4c, code_fd, c_lbl

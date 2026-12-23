import pandas as pd
import streamlit as st
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params
from ana_core import pick_opt
from sportsdb_bot import auto_fetch_sportsdb_df

def try_sportsdb_fallback(t1_raw: str, t2_raw: str, c_lbl: str) -> bool:
    """Charge uniquement un vrai historique de matchs réels depuis TheSportsDB (aucune donnée fictive)."""
    df_sdb, lg_sdb = auto_fetch_sportsdb_df(t1_raw, t2_raw)
    if isinstance(df_sdb, pd.DataFrame) and len(df_sdb) >= 5:
        st.session_state["custom_df"] = df_sdb
        st.session_state["_custom_df_label"] = lg_sdb or "TheSportsDB"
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
        st.caption(f"🌐 **{lg_sub}** • **{len(df)} matchs réels** chargés" if fr else f"🌐 **{lg_sub}** • **{len(df)} real matches** loaded")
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
        if st.button("🔎 Charger l'historique réel" if fr else "🔎 Fetch real match history", key="ana_btn_sdb", disabled=(not e1 or not e2), use_container_width=True):
            with st.spinner("Recherche sur TheSportsDB..." if fr else "Searching TheSportsDB..."):
                if try_sportsdb_fallback(e1.strip(), e2.strip(), c_lbl):
                    st.rerun()
                st.warning("Aucun historique de matchs réels disponible pour ce championnat (ni Football-Data, ni TheSportsDB)." if fr else "No real match history available for this league.")
    return ligue, df, v4c, code_fd, c_lbl

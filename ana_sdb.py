import pandas as pd
import streamlit as st
from sportsdb_bot import auto_fetch_sportsdb_df

def try_sportsdb_fallback(t1_raw: str, t2_raw: str, c_lbl: str) -> bool:
    df_sdb, lg_sdb = auto_fetch_sportsdb_df(t1_raw, t2_raw)
    if isinstance(df_sdb, pd.DataFrame) and len(df_sdb) >= 8:
        st.session_state["custom_df"] = df_sdb
        st.session_state["_custom_df_label"] = lg_sdb or "TheSportsDB"
        st.session_state["a_lig"] = c_lbl
        st.session_state["a_eq1"] = t1_raw
        st.session_state["a_eq2"] = t2_raw
        return True
    return False

def render_sportsdb_box(c_lbl: str, fr: bool):
    with st.expander("🌐 Championnat hors liste ? (Bot auto TheSportsDB)" if fr else "🌐 League not listed? (Auto TheSportsDB Bot)", expanded=False):
        b1, b2 = st.columns(2)
        e1 = b1.text_input("Équipe 1" if fr else "Team 1", placeholder="Al Ittihad Kalba", key="ana_sdb_e1")
        e2 = b2.text_input("Équipe 2" if fr else "Team 2", placeholder="Bani Yas", key="ana_sdb_e2")
        if st.button("🔎 Charger le championnat automatiquement" if fr else "🔎 Auto-load league history", key="ana_btn_sdb", disabled=(not e1 or not e2), use_container_width=True):
            with st.spinner("Recherche sur TheSportsDB..." if fr else "Searching TheSportsDB..."):
                if try_sportsdb_fallback(e1.strip(), e2.strip(), c_lbl):
                    st.rerun()
                else:
                    st.warning("Aucun historique suffisant trouvé sur TheSportsDB." if fr else "Not enough match history found on TheSportsDB.")

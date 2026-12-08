import streamlit as st
import pandas as pd
from database import load_db
from bt_tournoi import render_tournoi
from i18n import get_lang

try:
    from onglets.bt_core import LIGUES_EU
    from onglets.bt_top10 import render_top10
    from onglets.bt_arena import render_arena
except ImportError:
    from bt_core import LIGUES_EU
    from bt_top10 import render_top10
    from bt_arena import render_arena

@st.cache_resource
def _bg_jobs(): return {}

def render_backtest():
    fr, db, jobs = (get_lang() == "fr"), load_db(), _bg_jobs()
    st.subheader("📊 Backtest & Arène IA" if fr else "📊 Backtest & AI Arena")
    st.caption("Comparez les performances historiques et simulez des duels entre moteurs." if fr else "Compare historical performance and simulate AI duels.")

    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65
    m_duel, m_tour, m_top, m_csv = ("⚔️ Duel IA" if fr else "⚔️ AI Duel"), ("🏟️ Tournoi" if fr else "🏟️ Tournament"), "🏆 Top 10", "🧠 CSV"
    bt_modes = [m_duel, m_tour, m_top] + ([m_csv] if has_c else [])

    mode = st.segmented_control("Mode", bt_modes, default=st.session_state.get("bt_mode", m_duel) if st.session_state.get("bt_mode") in bt_modes else m_duel, label_visibility="collapsed", selection_mode="single", width="stretch", key="bt_mode_seg") or m_duel
    st.session_state["bt_mode"] = mode

    if mode == m_top: render_top10(db, fr); return
    if mode == m_tour: render_tournoi(db, jobs); return
    render_arena(db, jobs, cdf, has_c, mode, m_csv, fr)

def selftest(db: dict, user: str, fr: bool):
    return ("📊 SelfTest Backtest" if fr else "📊 Backtest SelfTest", isinstance(db.get("_v4_meta", {}), dict) and len(LIGUES_EU) >= 8, f"{len(LIGUES_EU)} ligues EU")
    

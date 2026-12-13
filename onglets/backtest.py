import importlib
import streamlit as st
import pandas as pd
from database import load_db
from bt_tournoi import render_tournoi
from bt_core import LIGUES_EU
import bt_top10
from bt_arena import render_arena
from bt_benchmark import render_benchmark
from i18n import get_lang

@st.cache_resource
def _bg_jobs():
    return {}

def render_backtest(user=None):
    fr, db, jobs = (get_lang() == "fr"), load_db(), _bg_jobs()

    st.subheader("📊 Simulation & Arène IA" if fr else "📊 Backtest & AI Arena")
    st.caption("Comparez les performances historiques et simulez des duels entre moteurs." if fr else "Compare historical performance and simulate AI duels.")

    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65
    m_duel = "⚔️ Duel IA" if fr else "⚔️ AI Duel"
    m_tour = "🏟️ Tournoi" if fr else "🏟️ Tournament"
    m_top = "🏆 Top 10"
    m_bench = "🧬 Benchmark"
    m_csv = "🧠 Données" if fr else "🧠 CSV"

    bt_modes = [m_duel, m_tour, m_top, m_bench] + ([m_csv] if has_c else [])
    cur_mode = st.session_state.get("bt_mode", m_duel)
    if cur_mode not in bt_modes:
        cur_mode = m_duel

    r1 = st.segmented_control("Row1", [m_duel, m_tour], default=cur_mode if cur_mode in (m_duel, m_tour) else None, label_visibility="collapsed", selection_mode="single", width="stretch", key="bt_seg_1")
    if r1 and r1 != cur_mode:
        st.session_state["bt_mode"] = r1
        st.rerun()

    row2_opts = [m_top, m_bench] + ([m_csv] if has_c else [])
    r2 = st.segmented_control("Row2", row2_opts, default=cur_mode if cur_mode in row2_opts else None, label_visibility="collapsed", selection_mode="single", width="stretch", key="bt_seg_2")
    if r2 and r2 != cur_mode:
        st.session_state["bt_mode"] = r2
        st.rerun()

    mode = st.session_state.get("bt_mode", m_duel)

    if mode == m_top:
        importlib.reload(bt_top10)
        bt_top10.render_top10(db, fr)
        return
    if mode == m_tour:
        render_tournoi(db, jobs)
        return
    if mode == m_bench:
        render_benchmark(db, cdf, has_c, fr, jobs)
        return
    render_arena(db, jobs, cdf, has_c, mode, m_csv, fr)

def selftest(db: dict, user: str, fr: bool):
    return ("📊 SelfTest Simulation" if fr else "📊 Backtest SelfTest", isinstance(db.get("_v4_meta", {}), dict) and len(LIGUES_EU) >= 8, f"{len(LIGUES_EU)} ligues EU")
    

import importlib
import streamlit as st
import pandas as pd
from database import load_db
from bt_tournoi import render_tournoi
from bt_core import LIGUES_EU
import bt_top10
from bt_arena import render_arena
from bt_benchmark import render_benchmark
from bt_bankroll import render_bankroll_replay
from quotas import get_user_tier
from i18n import get_lang

@st.cache_resource
def _bg_jobs():
    return {}

def render_backtest(user=None):
    fr, db, jobs = (get_lang() == "fr"), load_db(), _bg_jobs()
    ukey = next((k for k in db if k != "_v4_meta" and str(k).lower() == str(user or "").strip().lower()), "") if isinstance(db, dict) else ""
    if not ukey and isinstance(db, dict):
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")]:
            if isinstance(v, str):
                ukey = next((k for k in db if k != "_v4_meta" and str(k).lower() == v.strip().lower()), "")
                if ukey:
                    break
    tier = get_user_tier(db.get(ukey, {}) if isinstance(db, dict) else {})

    st.subheader("📊 Simulation & Arène IA" if fr else "📊 Backtest & AI Arena")
    if tier == "Gratuit":
        st.warning(
            "👑 **L'Arène IA (Duel, Tournoi, Top 10 & Benchmark) est réservée aux abonnés VIP Pro et VIP Oracle+.**\n\n"
            "Passe à l'offre **VIP Pro** ou **VIP Oracle+** dans l'onglet **👑 VIP** pour simuler et comparer tous les moteurs IA !"
            if fr else
            "👑 **The AI Arena (Duel, Tournament, Top 10 & Benchmark) is reserved for VIP Pro and VIP Oracle+ subscribers.**\n\n"
            "Upgrade in the **👑 VIP** tab to simulate and compare all AI engines!"
        )
        return

    st.caption("Comparez les performances historiques et simulez des duels entre moteurs." if fr else "Compare historical performance and simulate AI duels.")

    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65
    m_duel = "⚔️ Duel IA" if fr else "⚔️ AI Duel"
    m_tour = "🏟️ Tournoi" if fr else "🏟️ Tournament"
    m_top = "🏆 Top 10"
    m_bench = "🧬 Benchmark"
    m_hist = "📋 Historique" if fr else "📋 History"
    m_csv = "🧠 Données" if fr else "🧠 CSV"

    bt_modes = [m_duel, m_tour, m_top, m_bench, m_hist] + ([m_csv] if has_c else [])
    st.session_state.setdefault("bt_mode", m_duel)
    cur_mode = st.session_state.get("bt_mode", m_duel)
    if cur_mode not in bt_modes:
        cur_mode = m_duel
        st.session_state["bt_mode"] = cur_mode

    c1, c2, c3 = st.columns(3)
    if c1.button(m_duel, type="primary" if cur_mode == m_duel else "secondary", use_container_width=True, key="btn_bt_duel"):
        st.session_state["bt_mode"] = m_duel
        st.rerun()
    if c2.button(m_tour, type="primary" if cur_mode == m_tour else "secondary", use_container_width=True, key="btn_bt_tour"):
        st.session_state["bt_mode"] = m_tour
        st.rerun()
    if c3.button(m_hist, type="primary" if cur_mode == m_hist else "secondary", use_container_width=True, key="btn_bt_hist"):
        st.session_state["bt_mode"] = m_hist
        st.rerun()

    if has_c:
        c4, c5, c6 = st.columns(3)
        if c4.button(m_top, type="primary" if cur_mode == m_top else "secondary", use_container_width=True, key="btn_bt_top"):
            st.session_state["bt_mode"] = m_top
            st.rerun()
        if c5.button(m_bench, type="primary" if cur_mode == m_bench else "secondary", use_container_width=True, key="btn_bt_bench"):
            st.session_state["bt_mode"] = m_bench
            st.rerun()
        if c6.button(m_csv, type="primary" if cur_mode == m_csv else "secondary", use_container_width=True, key="btn_bt_csv"):
            st.session_state["bt_mode"] = m_csv
            st.rerun()
    else:
        c4, c5 = st.columns(2)
        if c4.button(m_top, type="primary" if cur_mode == m_top else "secondary", use_container_width=True, key="btn_bt_top"):
            st.session_state["bt_mode"] = m_top
            st.rerun()
        if c5.button(m_bench, type="primary" if cur_mode == m_bench else "secondary", use_container_width=True, key="btn_bt_bench"):
            st.session_state["bt_mode"] = m_bench
            st.rerun()

    mode = st.session_state.get("bt_mode", m_duel)

    if mode == m_hist:
        if tier != "Oracle+":
            st.info(
                "🌌 **Le Banc d'essai sur ton Historique Bankroll est réservé aux abonnés VIP Oracle+.**\n\n"
                "Passe en **VIP Oracle+** dans l'onglet **👑 VIP** pour débloquer les analyses illimitées, le Banc d'essai Historique et le Portefeuille Multi-Ligues EU !"
                if fr else
                "🌌 **The Bankroll History Replay Benchmark is reserved for VIP Oracle+ subscribers.**\n\n"
                "Upgrade to **VIP Oracle+** in the **👑 VIP** tab to unlock unlimited analyses, History Replay, and EU Portfolio Backtest!"
            )
            return
        render_bankroll_replay(db, user, fr)
        return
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
    

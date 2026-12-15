import importlib
import streamlit as st
from database import load_db
from bt_tournoi import render_tournoi
from bt_core import LIGUES_EU
import bt_top10
from i18n import get_lang

@st.cache_resource
def _bg_jobs():
    return {}

def render_backtest(user=None):
    fr, db, jobs = (get_lang() == "fr"), load_db(), _bg_jobs()

    st.subheader("📊 Simulation & Top 10 IA" if fr else "📊 Simulation & AI Top 10")
    st.caption("Comparez vos modèles sur une ou plusieurs ligues et consultez le classement." if fr else "Compare your models across one or multiple leagues and view the Top 10.")

    m_top = "🏆 Top 10"
    m_sim = "🏟️ Simulation"

    st.session_state.setdefault("bt_mode", m_top)
    cur_mode = st.session_state.get("bt_mode", m_top)
    if cur_mode not in (m_top, m_sim):
        cur_mode = m_top
        st.session_state["bt_mode"] = cur_mode

    c1, c2 = st.columns(2)
    if c1.button(m_top, type="primary" if cur_mode == m_top else "secondary", use_container_width=True, key="btn_bt_top"):
        st.session_state["bt_mode"] = m_top
        st.rerun()
    if c2.button(m_sim, type="primary" if cur_mode == m_sim else "secondary", use_container_width=True, key="btn_bt_sim"):
        st.session_state["bt_mode"] = m_sim
        st.rerun()

    if st.session_state["bt_mode"] == m_top:
        importlib.reload(bt_top10)
        bt_top10.render_top10(db, fr)
        return

    render_tournoi(db, jobs)

def selftest(db: dict, user: str, fr: bool):
    return ("📊 SelfTest Simulation" if fr else "📊 Backtest SelfTest", isinstance(db.get("_v4_meta", {}), dict) and len(LIGUES_EU) >= 8, f"{len(LIGUES_EU)} ligues EU")
    

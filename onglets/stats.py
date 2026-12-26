import streamlit as st
from database import load_db
from i18n import get_lang
import hof_view, stats_perso

def render_stats(user_data, db, capital_actuel):
    fr = (get_lang() == "fr")
    st.subheader("📈 Statistiques & Hall of Fame" if fr else "📈 Stats & Hall of Fame")
    st.markdown(
        "<style>div[data-testid='stVegaLiteChart']{pointer-events:none!important;touch-action:pan-y!important;}</style>",
        unsafe_allow_html=True,
    )

    fresh_db = load_db() or db or {}
    raw_u = str(st.session_state.get("user") or st.session_state.get("user_id") or "")
    uid = next((k for k in fresh_db if k != "_v4_meta" and k.lower() == raw_u.lower()), raw_u)
    u = fresh_db.get(uid) if (uid and isinstance(fresh_db.get(uid), dict)) else (user_data if isinstance(user_data, dict) else {})
    cap_dep = float(u.get("capital_depart") or 20.0)
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []

    m_perso = "📊 Mes Stats & Duel IA" if fr else "📊 My Stats & AI Duel"
    m_hof = "🏆 Hall of Fame"
    cur_view = st.session_state.setdefault("stats_view_mode", m_perso)
    if cur_view not in (m_perso, m_hof):
        cur_view = m_perso
        st.session_state["stats_view_mode"] = cur_view

    c1, c2 = st.columns(2)
    if c1.button(m_perso, type="primary" if cur_view == m_perso else "secondary", use_container_width=True, key="btn_stats_perso"):
        st.session_state["stats_view_mode"] = m_perso
        st.rerun()
    if c2.button(m_hof, type="primary" if cur_view == m_hof else "secondary", use_container_width=True, key="btn_stats_hof"):
        st.session_state["stats_view_mode"] = m_hof
        st.rerun()

    if st.session_state["stats_view_mode"] == m_hof:
        hof_view.render_hall_of_fame(fresh_db, uid, fr)
        return

    try:
        stats_perso.render_stats_perso(paris, cap_dep, fr)
    except Exception as e:
        st.error(f"Erreur stats : {e}")

def selftest(db: dict, user: str, fr: bool):
    u = db.get(user, {}) if (isinstance(db, dict) and user in db) else {}
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []
    done = [p for p in paris if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))]
    ia = [p for p in done if stats_perso._source_kind(p) == "ia"]
    hu = [p for p in done if stats_perso._source_kind(p) == "humain"]
    mix = [p for p in done if stats_perso._source_kind(p) == "mix"]
    ok = (len(done) == len(ia) + len(hu) + len(mix))
    return ("📈 SelfTest Stats" if fr else "📈 Stats SelfTest", ok, f"{len(ia)} IA + {len(hu)} Humain + {len(mix)} Mix = {len(done)}")

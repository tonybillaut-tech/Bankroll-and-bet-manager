import importlib
import streamlit as st
from database import load_db
from i18n import get_lang
import hof_view, stats_perso

def render_stats(user_data, db, capital_actuel):
    importlib.reload(hof_view)
    importlib.reload(stats_perso)
    fr = (get_lang() == "fr")
    st.subheader("📈 Statistiques, Hall of Fame & Duel IA" if fr else "📈 Stats, Hall of Fame & AI Duel")
    st.markdown("<style>div[data-testid='stVegaLiteChart']{pointer-events:none!important;touch-action:pan-y!important;}</style>", unsafe_allow_html=True)
    fresh_db = load_db() or db or {}
    raw_u = str(st.session_state.get("user") or st.session_state.get("user_id") or "")
    uid = next((k for k in fresh_db if k != "_v4_meta" and k.lower() == raw_u.lower()), raw_u)
    u = fresh_db.get(uid) if (uid and isinstance(fresh_db.get(uid), dict)) else (user_data if isinstance(user_data, dict) else {})
    cap_dep = float(u.get("capital_depart") or 20.0)
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []
    hof_view.render_hall_of_fame(fresh_db, uid, fr)
    st.divider()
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
    

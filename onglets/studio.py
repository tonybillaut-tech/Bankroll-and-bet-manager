import streamlit as st
from database import load_db
from algo_studio import render_algo_studio
from quotas import get_user_tier
from i18n import get_lang

def render_studio(user=None):
    fr = (get_lang() == "fr")
    db = load_db() or {}
    ukey = next((k for k in db if k != "_v4_meta" and str(k).lower() == str(user or "").strip().lower()), "")
    if not ukey:
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")]:
            if isinstance(v, str):
                ukey = next((k for k in db if k != "_v4_meta" and str(k).lower() == v.strip().lower()), "")
                if ukey:
                    break
    u_data = db.get(ukey, {}) if ukey else {}
    tier = get_user_tier(u_data)

    if tier == "Gratuit":
        st.subheader("🧪 Laboratoire IA & Auto-Optimisation" if fr else "🧪 AI Lab & Auto-Optimization")
        st.warning(
            "👑 **Fonctionnalité réservée aux abonnés VIP Pro et VIP Oracle+.**\n\n"
            "Passe à l'offre supérieure dans l'onglet **👑 VIP** pour forger tes propres algorithmes sur mesure et les calibrer sur ta bankroll !"
            if fr else
            "👑 **Feature reserved for VIP Pro and VIP Oracle+ subscribers.**\n\n"
            "Upgrade in the **👑 VIP** tab to build your own custom algorithms and calibrate them on your bankroll!"
        )
        return

    render_algo_studio(db, ukey, u_data, fr)

def selftest(db: dict, user: str, fr: bool):
    return ("🧪 SelfTest Labo IA" if fr else "🧪 AI Lab SelfTest", True, "Onglet Labo IA actif")

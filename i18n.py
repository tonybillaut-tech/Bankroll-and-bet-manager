import streamlit as st

TRANSLATIONS = {
    # Navigation & Shell
    "nav_analyse": {"fr": "⚽ Analyse", "en": "⚽ Analysis"},
    "nav_panier": {"fr": "🛒 Panier", "en": "🛒 Bet Slip"},
    "nav_backtest": {"fr": "📊 Simulation", "en": "📊 Backtest"},
    "nav_csv": {"fr": "🧪 Studio IA", "en": "🧪 AI Studio"},
    "nav_bankroll": {"fr": "📜 Capital", "en": "📜 Bankroll"},
    "nav_charte": {"fr": "🛡️ Charte", "en": "🛡️ Charter"},
    "nav_guide": {"fr": "📘 Guide", "en": "📘 Guide"},
    "nav_stats": {"fr": "📈 Stats", "en": "📈 Stats"},
    "nav_vip": {"fr": "💎 VIP", "en": "💎 VIP"},
    "subtitle": {
        "fr": "v14.0 • V2 à 🧬 V9 Genesis • 37 Ligues",
        "en": "v14.0 • V2 to 🧬 V9 Genesis • 37 Leagues",
    },
    "capital_label": {"fr": "💰 Capital :", "en": "💰 Bankroll:"},
    "logout_btn": {"fr": "🚪 Quitter", "en": "🚪 Logout"},
    "login_title": {"fr": "🔐 Connexion & Inscription", "en": "🔐 Sign In & Sign Up"},
    "email_label": {"fr": "Adresse e-mail", "en": "Email address"},
    "password_label": {"fr": "Mot de passe", "en": "Password"},
    "pseudo_label": {"fr": "Pseudo", "en": "Username"},
    "login_btn": {"fr": "Se connecter", "en": "Sign In"},
    "register_btn": {"fr": "Créer un compte", "en": "Create Account"},
    # VIP
    "vip_title": {"fr": "💎 SmartStake VIP — Pro & Oracle", "en": "💎 SmartStake VIP — Pro & Oracle"},
    "vip_sub": {
        "fr": "Débloquez toute la puissance de l'IA prédictive, les cotes avantageuses en direct et l'accompagnement personnalisé.",
        "en": "Unlock the full power of predictive AI, live Value Bets, and personalized bankroll coaching.",
    },
    "vip_pro_active": {
        "fr": "👑 **Statut actuel : VIP PRO** — Accès aux pronostics IA, mise Kelly fractionnée et alertes cotes avantageuses.",
        "en": "👑 **Current status: VIP PRO** — Access to AI predictions, fractional Kelly, and Value Bet alerts.",
    },
    "vip_oracle_active": {
        "fr": "🌌 **Statut actuel : VIP ORACLE** — Accès intégral illimité à toutes les fonctionnalités.",
        "en": "🌌 **Current status: VIP ORACLE** — Full unlimited access to all features and AI models.",
    },
    "vip_trial_btn": {
        "fr": "🎁 Activer mon essai gratuit de 7 jours (VIP Pro)",
        "en": "🎁 Start my 7-day free trial (VIP Pro)",
    },
    "vip_gp_notice": {
        "fr": "🔒 Paiement sécurisé via Google Play • Résiliable à tout moment dans vos abonnements Google Play.",
        "en": "🔒 Secure payment via Google Play • Cancel anytime in your Google Play subscriptions.",
    },
    "promo_expander": {"fr": "🎟️ Code Promo & Parrainage", "en": "🎟️ Promo Code & Referral"},
}

def get_lang() -> str:
    if "lang" not in st.session_state:
        q_lang = str(st.query_params.get("lang", "")).lower()
        if q_lang in ("fr", "en"):
            st.session_state["lang"] = q_lang
        else:
            accept = ""
            try:
                accept = st.context.headers.get("Accept-Language", "").lower()
            except Exception:
                pass
            st.session_state["lang"] = "fr" if ("fr" in accept or not accept) else "en"
    return st.session_state["lang"]

def set_lang(lang: str):
    if lang in ("fr", "en"):
        st.session_state["lang"] = lang
        st.query_params["lang"] = lang

def t(key: str, default: str = "") -> str:
    lang = get_lang()
    entry = TRANSLATIONS.get(key)
    if entry:
        return entry.get(lang, entry.get("fr", default or key))
    return default or key

def render_lang_selector():
    lang = get_lang()
    c1, c2 = st.columns(2)
    with c1:
        if st.button("🇫🇷 Français", type="primary" if lang == "fr" else "secondary", use_container_width=True, key="lang_btn_fr"):
            set_lang("fr")
            st.rerun()
    with c2:
        if st.button("🇬🇧 English", type="primary" if lang == "en" else "secondary", use_container_width=True, key="lang_btn_en"):
            set_lang("en")
            st.rerun()
            

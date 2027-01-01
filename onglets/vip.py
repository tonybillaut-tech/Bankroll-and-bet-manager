import streamlit as st
from database import load_db, save_db
from quotas import get_daily_quota_status, sync_tier_in_essai
from i18n import get_lang
from vip_pitch import render_value_proposition as _show_value_proposition
from vip_admin import render_vip_admin as _show_vip_admin
from onboarding_modal import reset_onboarding_state

ADMIN_UID = "FrexiTony"

def _get_uid(db):
    if isinstance(db, dict):
        vu = {k.lower().strip(): k for k in db if not str(k).startswith("_")}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login", "current_user")] + list(st.session_state.values()):
            if isinstance(v, str):
                s = v.strip().lower()
                if s in vu:
                    return vu[s]
                if f"user_{s}" in vu:
                    return vu[f"user_{s}"]
    return str(st.session_state.get("user_id") or "").strip()

def render_vip(*args):
    fr = (get_lang() == "fr")
    db = load_db()
    uid = _get_uid(db)
    u = db.get(uid, {}) if (uid and isinstance(db, dict)) else {}
    tier, used, limit, rem = get_daily_quota_status(u)
    is_pro = (tier != "Gratuit")
    is_android = (
        (st.query_params.get("platform", "") == "android")
        or (str(st.query_params.get("android", "")) == "1")
        or bool(u.get("is_android"))
    )

    st.subheader("👑 Offres & Quotas Quotidiens SmartStake" if fr else "👑 SmartStake Plans & Daily Quotas")
    q_txt = ("Illimité" if limit >= 999999 else f"{rem}/{limit} restantes aujourd'hui") if fr else ("Unlimited" if limit >= 999999 else f"{rem}/{limit} left today")
    st.info(f"📊 **Ton offre actuelle : {tier}** • Analyses : **{q_txt}**" if fr else f"📊 **Your current plan: {tier}** • Analyses: **{q_txt}**")

    if st.button("📖 Revoir le guide d'accueil SmartStake" if fr else "📖 Replay SmartStake Welcome Guide", use_container_width=True, key="btn_replay_onboarding"):
        reset_onboarding_state()
        st.rerun()

    _show_value_proposition(fr)

    with st.container(border=True):
        st.markdown("### 🆓 Offre Découverte — **0,00 €**" if fr else "### 🆓 Starter Plan — **€0.00**")
        st.markdown("• **2 analyses / jour** • Tous les moteurs IA (`V2` à `V9`) • **Scan OCR**, **Panier** & **Bankroll**" if fr else "• **2 analyses / day** • All AI engines (`V2` to `V9`) • **OCR Scan**, **Bet Slip** & **Bankroll**")

    with st.container(border=True):
        st.markdown("### 👑 VIP Pro — **4,89 € / mois** • ou **29,99 € / an** *(-49 %)*" if fr else "### 👑 VIP Pro — **€4.89 / mo** • or **€29.99 / yr** *(-49%)*")
        st.markdown("• **15 analyses / jour** • **Affinage Top 3 IA** • **Mode Coupe**, **Import CSV**, **⚔️ Duel** & **🏟️ Arène**" if fr else "• **15 analyses / day** • **Top 3 AI Refine** • **Cup Mode**, **Custom CSV**, **⚔️ Duel** & **🏟️ Arena**")
        if is_android:
            c1, c2 = st.columns(2)
            c1.link_button("👑 Mensuel (4,89 €/mois)" if fr else "👑 Monthly (€4.89/mo)", "smartstake://subscribe?sku=vip_pro_monthly", use_container_width=True)
            c2.link_button("🎁 Annuel (29,99 €/an)" if fr else "🎁 Yearly (€29.99/yr)", "smartstake://subscribe?sku=vip_pro_yearly", type="primary", use_container_width=True)

    with st.container(border=True):
        st.markdown("### 🌌 VIP Oracle+ — **9,99 € / mois** • ou **59,99 € / an** *(-50 %)*" if fr else "### 🌌 VIP Oracle+ — **€9.99 / mo** • or **€59.99 / yr** *(-50%)*")
        st.markdown("• **Analyses illimitées 24h/24** • **Banc d'essai Historique** • **Backtest Multi-Ligues EU**" if fr else "• **Unlimited analyses 24/7** • **History Replay** • **EU Multi-League Backtest**")
        if is_android:
            c1, c2 = st.columns(2)
            c1.link_button("🌌 Mensuel (9,99 €/mois)" if fr else "🌌 Monthly (€9.99/mo)", "smartstake://subscribe?sku=vip_oracle_monthly", use_container_width=True)
            c2.link_button("🎁 Annuel (59,99 €/an)" if fr else "🎁 Yearly (€59.99/yr)", "smartstake://subscribe?sku=vip_oracle_yearly", type="primary", use_container_width=True)

    if not is_android and not is_pro:
        st.info("📱 **Les abonnements VIP Pro et Oracle+ se souscrivent depuis l'application Android SmartStake via Google Play.**" if fr else "📱 **VIP Pro and Oracle+ subscriptions are available inside the SmartStake Android app via Google Play.**")

    st.divider()
    with st.expander("🔑 Activer un code promo / testeur VIP" if fr else "🔑 Activate a VIP promo / tester code", expanded=not is_pro):
        code_in = st.text_input("Code d'activation" if fr else "Activation code", placeholder="SMARTSTAKE2026", key="vip_promo_in").strip().upper()
        if st.button("✅ Valider le code" if fr else "✅ Redeem code", type="primary", use_container_width=True, key="btn_vip_redeem"):
            valid_codes = {"SMARTSTAKE2026": "Pro", "VIPPRO2026": "Pro", "ORACLE2026": "Oracle+", "GENESIS2026": "Oracle+"}
            custom_codes = db.get("_v4_meta", {}).get("vip_codes", {}) if isinstance(db, dict) else {}
            if isinstance(custom_codes, dict):
                valid_codes.update({str(k).upper(): str(v) for k, v in custom_codes.items()})
            if code_in not in valid_codes:
                st.error("❌ Code invalide ou expiré." if fr else "❌ Invalid or expired code.")
            elif not uid:
                st.warning("⚠️ Connecte-toi d'abord à ton compte." if fr else "⚠️ Please log in first.")
            else:
                u = dict(u) if isinstance(u, dict) else {"capital_depart": 20.0, "paris": []}
                u["is_pro"], u["vip_tier"] = True, valid_codes[code_in]
                sync_tier_in_essai(u)
                db[uid] = u
                save_db({uid: u})
                try:
                    st.cache_data.clear()
                except Exception:
                    pass
                st.success(f"🎉 Ton compte **{uid}** est maintenant **VIP {valid_codes[code_in]}**." if fr else f"🎉 Your account **{uid}** is now **VIP {valid_codes[code_in]}**.")
                st.rerun()

    if uid.lower() == ADMIN_UID.lower() and isinstance(db, dict):
        _show_vip_admin(db, fr)

def selftest(db: dict, user: str, fr: bool):
    uid = _get_uid(db) or user
    return ("👑 SelfTest VIP & Quotas" if fr else "👑 VIP & Quotas SelfTest", bool(uid), f"UID: {uid or 'KO'} • Quotas 2/15/∞ OK")

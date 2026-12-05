import streamlit as st
from datetime import datetime
from utils import (
    get_user_tier, set_user_tier, get_user_trial_info, start_free_trial,
    get_user_promo_credits, use_promo_credit, add_promo_credits,
    get_referral_code, apply_referral_code, redeem_promo_code,
    get_pro_checkout_url, get_oracle_checkout_url,
    verify_stripe_session, get_stripe_portal_url, STRIPE_ENABLED
)
from i18n import get_lang, t

def render_vip_tab(user, sb):
    lang = get_lang()
    email = user.get("email", "")
    tier = get_user_tier(email, sb)
    is_pro = tier in ("pro", "oracle")
    is_oracle = (tier == "oracle")
    is_android = st.query_params.get("platform") == "android"

    # Retour automatique depuis Google Play Billing
    gp_tier = st.query_params.get("gp_tier")
    if gp_tier in ("pro", "oracle") and email and tier != gp_tier:
        set_user_tier(email, gp_tier, sb)
        st.query_params.pop("gp_tier", None)
        st.success(
            f"🎉 Abonnement Google Play **{gp_tier.upper()}** activé ! Bienvenue dans l'espace VIP."
            if lang == "fr" else
            f"🎉 Google Play **{gp_tier.upper()}** subscription activated! Welcome to VIP."
        )
        st.rerun()

    # Retour automatique depuis Stripe Checkout
    session_id = st.query_params.get("session_id")
    if session_id and email:
        ok, new_tier, msg = verify_stripe_session(session_id, email, sb)
        st.query_params.pop("session_id", None)
        if ok:
            st.success(msg)
            st.rerun()
        else:
            st.warning(msg)

    st.markdown(f"### {t('vip_title')}")
    st.caption(t("vip_sub"))

    if is_oracle:
        st.success(t("vip_oracle_active"))
    elif is_pro:
        st.info(t("vip_pro_active"))
    else:
        trial_info = get_user_trial_info(email, sb)
        if trial_info.get("active"):
            days = trial_info.get("days_left", 0)
            st.info(
                f"🎁 **Essai gratuit VIP Pro actif** — Il vous reste **{days} jour(s)** d'accès complet."
                if lang == "fr" else
                f"🎁 **VIP Pro free trial active** — You have **{days} day(s)** of full access left."
            )
        elif not trial_info.get("used"):
            if st.button(t("vip_trial_btn"), type="primary", use_container_width=True):
                if start_free_trial(email, sb):
                    st.success("✅ Essai gratuit de 7 jours activé !" if lang == "fr" else "✅ 7-day free trial activated!")
                    st.rerun()

    # Tableau comparatif bilingue
    if lang == "fr":
        st.markdown("""

| Fonctionnalité | Gratuit | 👑 VIP Pro | 🌌 VIP Oracle |
| :--- | :---: | :---: | :---: |
| Suivi Bankroll & Statistiques | ✅ | ✅ | ✅ |
| Calculateur de mise & Cotes | ✅ | ✅ | ✅ |
| Pronostics IA & Probabilités réelles | 2 / jour | Illimité | Illimité + Multi-modèles |
| Détecteur Value Bets (+EV) | ❌ | ✅ | ✅ + Alertes temps réel |
| Critère de Kelly automatique | ❌ | ✅ | ✅ + Gestion multi-bankrolls |
| Scan Ticket OCR (Photo bookmaker) | 3 / mois | Illimité | Illimité |
| Coach IA & Analyse de biais | ❌ | Basique | ✅ Illimité + Rapports PDF |
""")
    else:
        st.markdown("""

| Feature | Free | 👑 VIP Pro | 🌌 VIP Oracle |
| :--- | :---: | :---: | :---: |
| Bankroll & Stats Tracking | ✅ | ✅ | ✅ |
| Stake & Odds Calculator | ✅ | ✅ | ✅ |
| AI Predictions & True Probabilities | 2 / day | Unlimited | Unlimited + Multi-models |
| Value Bet Detector (+EV) | ❌ | ✅ | ✅ + Real-time Alerts |
| Automated Kelly Criterion | ❌ | ✅ | ✅ + Multi-bankroll Manager |
| OCR Bet Slip Scanner (Bookmaker Photo) | 3 / month | Unlimited | Unlimited |
| AI Coach & Bias Analysis | ❌ | Basic | ✅ Unlimited + PDF Reports |
""")

    st.divider()

    # Boutons de souscription (Google Play natif sur Android / Stripe sur Web)
    if is_android:
        c_pro, c_orc = st.columns(2)
        with c_pro:
            st.markdown("#### 👑 VIP Pro")
            st.caption("4,90 €/mois • ou **29,90 €/an** (-49 %)" if lang == "fr" else "€4.90/mo • or **€29.90/yr** (-49%)")
            st.link_button(
                "👑 VIP Pro • 4,90 €/mois" if lang == "fr" else "👑 VIP Pro • €4.90/mo",
                f"?platform=android&lang={lang}&tab=vip&gp_buy=vip_pro:pro-mensuel",
                use_container_width=True
            )
            st.link_button(
                "👑 VIP Pro • 29,90 €/an" if lang == "fr" else "👑 VIP Pro • €29.90/yr",
                f"?platform=android&lang={lang}&tab=vip&gp_buy=vip_pro:pro-annuel",
                type="secondary" if is_pro else "primary",
                use_container_width=True
            )
        with c_orc:
            st.markdown("#### 🌌 VIP Oracle")
            st.caption("9,90 €/mois • ou **59,90 €/an** (-49 %)" if lang == "fr" else "€9.90/mo • or **€59.90/yr** (-49%)")
            st.link_button(
                "🌌 VIP Oracle • 9,90 €/mois" if lang == "fr" else "🌌 VIP Oracle • €9.90/mo",
                f"?platform=android&lang={lang}&tab=vip&gp_buy=vip_oracle:oracle-mensuel",
                type="primary",
                use_container_width=True
            )
            st.link_button(
                "🌌 VIP Oracle • 59,90 €/an" if lang == "fr" else "🌌 VIP Oracle • €59.90/yr",
                f"?platform=android&lang={lang}&tab=vip&gp_buy=vip_oracle:oracle-annuel",
                use_container_width=True
            )
        st.caption(t("vip_gp_notice"))
    else:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### 👑 VIP Pro")
            st.caption("**4,90 € / mois** ou **29,90 € / an** (2 mois offerts)" if lang == "fr" else "**€4.90 / mo** or **€29.90 / yr** (2 months free)")
            if STRIPE_ENABLED:
                url_pro_m = get_pro_checkout_url(email, annual=False)
                url_pro_y = get_pro_checkout_url(email, annual=True)
                if url_pro_m:
                    st.link_button("👑 Passer VIP Pro (4,90 €/mois)" if lang == "fr" else "👑 Get VIP Pro (€4.90/mo)", url_pro_m, use_container_width=True)
                if url_pro_y:
                    st.link_button("👑 Passer VIP Pro Annuel (29,90 €/an)" if lang == "fr" else "👑 Get VIP Pro Annual (€29.90/yr)", url_pro_y, type="primary", use_container_width=True)
            else:
                st.warning("Configuration Stripe en attente." if lang == "fr" else "Stripe configuration pending.")

        with c2:
            st.markdown("#### 🌌 VIP Oracle")
            st.caption("**9,90 € / mois** ou **59,90 € / an** (2 mois offerts)" if lang == "fr" else "**€9.90 / mo** or **€59.90 / yr** (2 months free)")
            if STRIPE_ENABLED:
                url_orc_m = get_oracle_checkout_url(email, annual=False)
                url_orc_y = get_oracle_checkout_url(email, annual=True)
                if url_orc_m:
                    st.link_button("🌌 Passer VIP Oracle (9,90 €/mois)" if lang == "fr" else "🌌 Get VIP Oracle (€9.90/mo)", url_orc_m, use_container_width=True)
                if url_orc_y:
                    st.link_button("🌌 Passer VIP Oracle Annuel (59,90 €/an)" if lang == "fr" else "🌌 Get VIP Oracle Annual (€59.90/yr)", url_orc_y, type="primary", use_container_width=True)
            else:
                st.warning("Configuration Stripe en attente." if lang == "fr" else "Stripe configuration pending.")

        if is_pro and STRIPE_ENABLED:
            portal_url = get_stripe_portal_url(email)
            if portal_url:
                st.link_button(
                    "⚙️ Gérer ou résilier mon abonnement (Portail Stripe)" if lang == "fr" else "⚙️ Manage or cancel subscription (Stripe Portal)",
                    portal_url,
                    use_container_width=True
                )

    st.divider()

    # Code promo & Parrainage
    with st.expander(t("promo_expander")):
        col_p1, col_p2 = st.columns(2)
        with col_p1:
            promo_input = st.text_input("Entrer un code promo" if lang == "fr" else "Enter a promo code", key="vip_promo_code").strip()
            if st.button("Appliquer le code" if lang == "fr" else "Apply code", key="btn_apply_promo", use_container_width=True):
                if promo_input:
                    ok, msg = redeem_promo_code(email, promo_input, sb)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
        with col_p2:
            ref_code = get_referral_code(email, sb)
            st.text_input("Votre code de parrainage à partager" if lang == "fr" else "Your referral code to share", value=ref_code, disabled=True)
            friend_code = st.text_input("Code d'un parrain" if lang == "fr" else "Friend's referral code", key="vip_friend_code").strip()
            if st.button("Valider le parrainage" if lang == "fr" else "Submit referral", key="btn_apply_ref", use_container_width=True):
                if friend_code:
                    ok, msg = apply_referral_code(email, friend_code, sb)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
    

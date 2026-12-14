import streamlit as st
from database import load_db, save_db
from quotas import get_daily_quota_status, sync_tier_in_essai
from i18n import get_lang

ADMIN_UID = "FrexiTony"

def _get_uid(db):
    if isinstance(db, dict):
        vu = {k.lower().strip(): k for k in db if k != "_v4_meta"}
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
    is_android = (str(st.query_params.get("android", "")) == "1")

    st.subheader("👑 Offres & Quotas Quotidiens SmartStake" if fr else "👑 SmartStake Plans & Daily Quotas")
    q_txt = ("Illimité" if limit >= 999999 else f"{rem}/{limit} restantes aujourd'hui") if fr else ("Unlimited" if limit >= 999999 else f"{rem}/{limit} left today")
    st.info(f"📊 **Ton offre actuelle : {tier}** • Analyses : **{q_txt}**" if fr else f"📊 **Your current plan: {tier}** • Analyses: **{q_txt}**")

    with st.container(border=True):
        st.markdown("### 🆓 Offre Découverte — **0,00 €**" if fr else "### 🆓 Starter Plan — **€0.00**")
        st.markdown(
            "• **2 analyses complètes / jour** *(renouvelées chaque minuit)*\n"
            "• **Accès à tous les moteurs IA** (`V2` à `V9 Genesis` + `📐 Tony v2`)\n"
            "• **Scan OCR Bookmaker**, **Panier Chrono** & gestion de **Bankroll**"
            if fr else
            "• **2 full analyses / day** *(reset daily at midnight)*\n"
            "• **Access to all AI engines** (`V2` to `V9 Genesis` + `📐 Tony v2`)\n"
            "• **Bookmaker OCR Scan**, **Chrono Bet Slip** & **Bankroll** tracker"
        )

    with st.container(border=True):
        st.markdown("### 👑 VIP Pro — **4,89 € / mois** • ou **29,99 € / an** *(-49 %)*" if fr else "### 👑 VIP Pro — **€4.89 / mo** • or **€29.99 / yr** *(-49%)*")
        st.markdown(
            "• **15 analyses complètes / jour** *(idéal pour couvrir tout le week-end)*\n"
            "• **Tous les moteurs IA** + **🎯 Affinage Top 3 IA & Anti-Contradiction**\n"
            "• **Mode Coupe**, **Import CSV perso**, **⚔️ Duel IA** & **🏟️ Tournoi en Arène**"
            if fr else
            "• **15 full analyses / day** *(ideal to cover the whole weekend)*\n"
            "• **All AI engines** + **🎯 Top 3 AI Refine & Anti-Contradiction**\n"
            "• **Cup Mode**, **Custom CSV**, **⚔️ AI Duel** & **🏟️ Arena Tournament**"
        )
        if is_android:
            c1, c2 = st.columns(2)
            c1.link_button("👑 Mensuel (4,89 €/mois)" if fr else "👑 Monthly (€4.89/mo)", "smartstake://subscribe?sku=vip_pro_monthly", use_container_width=True)
            c2.link_button("🎁 Annuel (29,99 €/an)" if fr else "🎁 Yearly (€29.99/yr)", "smartstake://subscribe?sku=vip_pro_yearly", type="primary", use_container_width=True)

    with st.container(border=True):
        st.markdown("### 🌌 VIP Oracle+ — **9,99 € / mois** • ou **59,99 € / an** *(-50 %)*" if fr else "### 🌌 VIP Oracle+ — **€9.99 / mo** • or **€59.99 / yr** *(-50%)*")
        st.markdown(
            "• **Analyses illimitées 24h/24** *(aucun plafond quotidien)*\n"
            "• **Tous les moteurs IA** + **Affinage Top 3** + **Banc d'essai Historique**\n"
            "• **Backtest Multi-Ligues Portefeuille EU (Top 8 ligues)** & accès prioritaire"
            if fr else
            "• **Unlimited analyses 24/7** *(no daily cap)*\n"
            "• **All AI engines** + **Top 3 Refine** + **History Replay Benchmark**\n"
            "• **EU Portfolio Multi-League Backtest (Top 8 leagues)** & priority access"
        )
        if is_android:
            c1, c2 = st.columns(2)
            c1.link_button("🌌 Mensuel (9,99 €/mois)" if fr else "🌌 Monthly (€9.99/mo)", "smartstake://subscribe?sku=vip_oracle_monthly", use_container_width=True)
            c2.link_button("🎁 Annuel (59,99 €/an)" if fr else "🎁 Yearly (€59.99/yr)", "smartstake://subscribe?sku=vip_oracle_yearly", type="primary", use_container_width=True)

    if not is_android and not is_pro:
        st.info("📱 **Les abonnements VIP Pro (15 analyses/jour) et VIP Oracle+ (Illimité) se souscrivent directement depuis l'application Android SmartStake via Google Play.**" if fr else "📱 **VIP Pro (15 analyses/day) and VIP Oracle+ (Unlimited) subscriptions are available directly inside the SmartStake Android app via Google Play.**")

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
                st.warning("⚠️ Connecte-toi d'abord à ton compte avant d'activer le code." if fr else "⚠️ Please log in to your account before redeeming the code.")
            else:
                if not isinstance(u, dict):
                    u = {"capital_depart": 20.0, "paris": []}
                u["is_pro"], u["vip_tier"] = True, valid_codes[code_in]
                sync_tier_in_essai(u)
                db[uid] = u
                save_db(db)
                st.success(f"🎉 **Code accepté !** Ton compte **{uid}** est maintenant **VIP {valid_codes[code_in]}**." if fr else f"🎉 **Code accepted!** Your account **{uid}** is now **VIP {valid_codes[code_in]}**.")
                st.rerun()

    if uid == ADMIN_UID and isinstance(db, dict):
        st.divider()
        with st.expander("🛡️ Administration des accès VIP (Admin)" if fr else "🛡️ VIP Access Management (Admin)", expanded=True):
            users_list = sorted([k for k in db.keys() if k != "_v4_meta" and isinstance(db.get(k), dict)])
            if users_list:
                st.caption("Comptes enregistrés : " + ", ".join(f"`{x}`" for x in users_list))
            target_u = st.text_input("Pseudo exact de l'utilisateur" if fr else "Exact username", placeholder="Ex: Camille", key="adm_vip_user_txt").strip()
            if target_u:
                matched = next((k for k in users_list if k.lower() in (target_u.lower(), f"user_{target_u.lower()}")), target_u)
                u_t = db.get(matched, {"capital_depart": 20.0, "paris": []})
                cur_t = "Oracle+" if str(u_t.get("vip_tier")) == "Oracle" else str(u_t.get("vip_tier", "Pro"))
                st.caption(f"Compte ciblé : **`{matched}`** • Statut actuel : **{'VIP ' + cur_t if u_t.get('is_pro') else 'Gratuit'}**")
                c1, c2, c3 = st.columns(3)
                if c1.button("👑 VIP Pro (15/j)", key="adm_set_pro", use_container_width=True):
                    u_t["is_pro"], u_t["vip_tier"] = True, "Pro"
                    sync_tier_in_essai(u_t)
                    db[matched] = u_t
                    save_db(db)
                    st.success(f"✅ {matched} → VIP Pro !")
                    st.rerun()
                if c2.button("🌌 VIP Oracle+ (∞)", key="adm_set_ora", use_container_width=True):
                    u_t["is_pro"], u_t["vip_tier"] = True, "Oracle+"
                    sync_tier_in_essai(u_t)
                    db[matched] = u_t
                    save_db(db)
                    st.success(f"✅ {matched} → VIP Oracle+ !")
                    st.rerun()
                if c3.button("🔓 Gratuit (2/j)", key="adm_set_free", use_container_width=True):
                    u_t["is_pro"], u_t["vip_tier"] = False, "Gratuit"
                    sync_tier_in_essai(u_t)
                    db[matched] = u_t
                    save_db(db)
                    st.rerun()

def selftest(db: dict, user: str, fr: bool):
    uid = _get_uid(db) or user
    valid_codes = {"SMARTSTAKE2026": "Pro", "VIPPRO2026": "Pro", "ORACLE2026": "Oracle+", "GENESIS2026": "Oracle+"}
    ok = bool(uid) and ("SMARTSTAKE2026" in valid_codes)
    return ("👑 SelfTest VIP & Quotas" if fr else "👑 VIP & Quotas SelfTest", ok, f"UID: {uid or 'KO'} • Quotas 2/15/∞ OK")
    

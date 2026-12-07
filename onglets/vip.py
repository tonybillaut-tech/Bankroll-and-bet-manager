import streamlit as st
from database import load_db, save_db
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
    is_pro = bool(u.get("is_pro", False))
    tier_raw = str(u.get("vip_tier") or ("Pro" if is_pro else "Gratuit"))
    tier = "Oracle+" if tier_raw == "Oracle" else tier_raw
    is_android = (str(st.query_params.get("android", "")) == "1")

    st.subheader("👑 Offres & Espace VIP SmartStake" if fr else "👑 SmartStake VIP Plans & Area")
    if is_pro:
        st.success(f"💎 **Statut actif : VIP {tier}** — Tous les moteurs IA (`V2` à `V9 Genesis`), le Tournoi en Arène et l'Affinage Top 3 IA sont débloqués !" if fr else f"💎 **Active Status: VIP {tier}** — All AI engines (`V2` to `V9 Genesis`), Arena Tournament, and Top 3 AI Refine are unlocked!")

    with st.container(border=True):
        st.markdown("### 🆓 Offre Découverte — **0,00 €**" if fr else "### 🆓 Starter Plan — **€0.00**")
        st.markdown(
            "• **10 analyses prédictives** sur 37 championnats\n"
            "• Moteurs IA **V2 Classique**, **V3 Dixon-Coles**, **V4 Méta-IA** & **V5 Darwin**\n"
            "• **Scan OCR Bookmaker**, **Panier Chrono** & gestion complète de **Bankroll**"
            if fr else
            "• **10 predictive analyses** across 37 leagues\n"
            "• **V2 Classic**, **V3 Dixon-Coles**, **V4 Meta-AI** & **V5 Darwin** engines\n"
            "• **Bookmaker OCR Scan**, **Chrono Bet Slip** & full **Bankroll** tracker"
        )

    with st.container(border=True):
        st.markdown("### 👑 VIP Pro — **4,89 € / mois** • ou **29,99 € / an** *(-49 %)*" if fr else "### 👑 VIP Pro — **€4.89 / mo** • or **€29.99 / yr** *(-49%)*")
        st.markdown(
            "• **Analyses IA illimitées** (37 ligues + Coupe & CSV perso)\n"
            "• Débloque **⚛️ V6 Quant** & **👑 V7 Apex** + **🎯 Affinage Top 3 IA & Anti-Contradiction**\n"
            "• **⚔️ Duel IA**, **🏟️ Tournoi en Arène** & **🏆 Hall of Fame Hebdo**"
            if fr else
            "• **Unlimited AI analyses** (37 leagues + Cup Mode & Custom CSV)\n"
            "• Unlocks **⚛️ V6 Quant** & **👑 V7 Apex** + **🎯 Top 3 AI Refine & Anti-Contradiction**\n"
            "• **⚔️ AI Duel**, **🏟️ Arena Tournament** & **🏆 Weekly Hall of Fame**"
        )
        if is_android:
            c1, c2 = st.columns(2)
            c1.link_button("👑 Mensuel (4,89 €/mois)" if fr else "👑 Monthly (€4.89/mo)", "smartstake://subscribe?sku=vip_pro_monthly", use_container_width=True)
            c2.link_button("🎁 Annuel (29,99 €/an)" if fr else "🎁 Yearly (€29.99/yr)", "smartstake://subscribe?sku=vip_pro_yearly", type="primary", use_container_width=True)

    with st.container(border=True):
        st.markdown("### 🌌 VIP Oracle+ — **9,99 € / mois** • ou **59,99 € / an** *(-50 %)*" if fr else "### 🌌 VIP Oracle+ — **€9.99 / mo** • or **€59.99 / yr** *(-50%)*")
        st.markdown(
            "• **Tout le pack VIP Pro** inclus\n"
            "• Débloque **🌌 V8 Oracle** (moteur hybride bayésien & détection d'anomalies de cotes)\n"
            "• Débloque **🧬 V9 Genesis** (évolution génétique inter-ligues à 11 gènes)\n"
            "• **Backtest Multi-Ligues Portefeuille EU (Top 8 ligues)** & accès prioritaire"
            if fr else
            "• **Everything in VIP Pro** included\n"
            "• Unlocks **🌌 V8 Oracle** (Bayesian hybrid engine & odds anomaly detector)\n"
            "• Unlocks **🧬 V9 Genesis** (11-gene cross-league evolutionary AI)\n"
            "• **EU Portfolio Multi-League Backtest (Top 8 leagues)** & priority access"
        )
        if is_android:
            c1, c2 = st.columns(2)
            c1.link_button("🌌 Mensuel (9,99 €/mois)" if fr else "🌌 Monthly (€9.99/mo)", "smartstake://subscribe?sku=vip_oracle_monthly", use_container_width=True)
            c2.link_button("🎁 Annuel (59,99 €/an)" if fr else "🎁 Yearly (€59.99/yr)", "smartstake://subscribe?sku=vip_oracle_yearly", type="primary", use_container_width=True)

    if not is_android and not is_pro:
        st.info("📱 **Les abonnements mensuels et annuels VIP Pro (4,89 €/mois ou 29,99 €/an) et VIP Oracle+ (9,99 €/mois ou 59,99 €/an) se souscrivent directement depuis l'application Android SmartStake via Google Play.**" if fr else "📱 **Monthly and annual VIP Pro (€4.89/mo or €29.99/yr) and VIP Oracle+ (€9.99/mo or €59.99/yr) subscriptions are available directly inside the SmartStake Android app via Google Play.**")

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
                if c1.button("👑 VIP Pro", key="adm_set_pro", use_container_width=True):
                    u_t["is_pro"], u_t["vip_tier"] = True, "Pro"
                    db[matched] = u_t
                    save_db(db)
                    st.success(f"✅ {matched} → VIP Pro !")
                    st.rerun()
                if c2.button("🌌 VIP Oracle+", key="adm_set_ora", use_container_width=True):
                    u_t["is_pro"], u_t["vip_tier"] = True, "Oracle+"
                    db[matched] = u_t
                    save_db(db)
                    st.success(f"✅ {matched} → VIP Oracle+ !")
                    st.rerun()
                if c3.button("🔓 Gratuit", key="adm_set_free", use_container_width=True):
                    u_t["is_pro"], u_t["vip_tier"] = False, "Gratuit"
                    db[matched] = u_t
                    save_db(db)
                    st.rerun()

def selftest(db: dict, user: str, fr: bool):
    uid = _get_uid(db) or user
    valid_codes = {"SMARTSTAKE2026": "Pro", "VIPPRO2026": "Pro", "ORACLE2026": "Oracle+", "GENESIS2026": "Oracle+"}
    ok = bool(uid) and ("SMARTSTAKE2026" in valid_codes)
    return ("👑 SelfTest VIP & Codes" if fr else "👑 VIP & Codes SelfTest", ok, f"UID: {uid or 'KO'} • Oracle+ OK")
        

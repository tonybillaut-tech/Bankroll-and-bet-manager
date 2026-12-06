import streamlit as st
from database import load_db, save_db
from i18n import get_lang

ADMIN_UID = "FrexiTony"

def _get_uid(db):
    if isinstance(db, dict):
        vu = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in vu:
                return vu[v.strip().lower()]
    return st.session_state.get("user_id", "")

def render_vip(*args):
    fr = (get_lang() == "fr")
    db = load_db()
    uid = _get_uid(db)
    u = db.get(uid, {}) if uid else {}
    is_pro = bool(u.get("is_pro", False))
    tier = str(u.get("vip_tier") or ("Pro" if is_pro else "Gratuit"))

    st.subheader("👑 Espace VIP SmartStake" if fr else "👑 SmartStake VIP Area")
    if is_pro:
        st.success(f"💎 **Statut actif : VIP {tier}** — Tous les moteurs IA (`V2` à `V8 Oracle`), le Tournoi en Arène et l'Affinage Top 3 IA sont débloqués !" if fr else f"💎 **Active Status: VIP {tier}** — All AI engines (`V2` to `V8 Oracle`), Arena Tournament, and Top 3 AI Refine are unlocked!")
    else:
        st.info("📱 **Les abonnements VIP Pro et VIP Oracle se souscrivent directement depuis l'application Android SmartStake via Google Play.**" if fr else "📱 **VIP Pro and VIP Oracle subscriptions are available directly inside the SmartStake Android app via Google Play.**")

    st.divider()
    with st.expander("🔑 Activer un code promo / testeur VIP" if fr else "🔑 Activate a VIP promo / tester code", expanded=not is_pro):
        code_in = st.text_input("Code d'activation" if fr else "Activation code", placeholder="SMARTSTAKE2026", key="vip_promo_in").strip().upper()
        if st.button("✅ Valider le code" if fr else "✅ Redeem code", type="primary", use_container_width=True, key="btn_vip_redeem"):
            valid_codes = {"SMARTSTAKE2026": "Pro", "VIPPRO2026": "Pro", "ORACLE2026": "Oracle"}
            custom_codes = db.get("_v4_meta", {}).get("vip_codes", {}) if isinstance(db, dict) else {}
            if isinstance(custom_codes, dict):
                valid_codes.update({str(k).upper(): str(v) for k, v in custom_codes.items()})
            if code_in in valid_codes and uid:
                u["is_pro"] = True
                u["vip_tier"] = valid_codes[code_in]
                db[uid] = u
                save_db(db)
                st.success(f"🎉 **Code accepté !** Ton compte **{uid}** est maintenant **VIP {valid_codes[code_in]}**." if fr else f"🎉 **Code accepted!** Your account **{uid}** is now **VIP {valid_codes[code_in]}**.")
                st.rerun()
            else:
                st.error("❌ Code invalide ou expiré." if fr else "❌ Invalid or expired code.")

    if uid == ADMIN_UID and isinstance(db, dict):
        st.divider()
        with st.expander("🛡️ Administration des accès VIP (Admin)" if fr else "🛡️ VIP Access Management (Admin)", expanded=False):
            users_list = sorted([k for k in db.keys() if k != "_v4_meta" and isinstance(db.get(k), dict)])
            if users_list:
                sel_u = st.selectbox("Utilisateur" if fr else "User", users_list, key="adm_vip_user")
                u_t = db.get(sel_u, {})
                st.caption(f"Statut actuel : **{'VIP ' + str(u_t.get('vip_tier', 'Pro')) if u_t.get('is_pro') else 'Gratuit'}**")
                c1, c2, c3 = st.columns(3)
                if c1.button("👑 VIP Pro", key="adm_set_pro", use_container_width=True):
                    u_t["is_pro"], u_t["vip_tier"] = True, "Pro"
                    db[sel_u] = u_t; save_db(db); st.rerun()
                if c2.button("🌌 VIP Oracle", key="adm_set_ora", use_container_width=True):
                    u_t["is_pro"], u_t["vip_tier"] = True, "Oracle"
                    db[sel_u] = u_t; save_db(db); st.rerun()
                if c3.button("🔓 Gratuit", key="adm_set_free", use_container_width=True):
                    u_t["is_pro"], u_t["vip_tier"] = False, "Gratuit"
                    db[sel_u] = u_t; save_db(db); st.rerun()
                    

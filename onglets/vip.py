import streamlit as st
import hashlib, hmac
from database import save_db, redeem_vip_code

STRIPE_PRO_Y = st.secrets.get("STRIPE_LINK", "https://stripe.com")
STRIPE_PRO_M = st.secrets.get("STRIPE_LINK_PRO_M", STRIPE_PRO_Y)
STRIPE_ORC_M = st.secrets.get("STRIPE_LINK_ORACLE_M", STRIPE_PRO_Y)
STRIPE_ORC_Y = st.secrets.get("STRIPE_LINK_ORACLE_Y", STRIPE_PRO_Y)
CODE_PROMO_VIP = str(st.secrets.get("VIP_CODE", "SMARTSTAKE2026")).strip().upper()
CODE_PROMO_ORC = str(st.secrets.get("ORACLE_CODE", "ORACLE2026")).strip().upper()

def _vip_sig(username: str, tier: str = "pro") -> str:
    secret = st.secrets.get("SUPABASE_KEY", "smartstake_secret_2026").encode("utf-8")
    return hmac.new(secret, f"{tier}:{username.lower()}".encode("utf-8"), hashlib.sha256).hexdigest()[:16]

def _pay_link(base_url: str, user: str) -> str:
    sep = "&" if "?" in base_url else "?"
    return f"{base_url}{sep}client_reference_id={user}" if "://stripe.com" in base_url else base_url

def _trigger_gp(prod_id: str, plan_id: str):
    st.components.v1.html(f"""<script>
    try {{
      const w = window.parent;
      if (w.AndroidBilling) {{ w.AndroidBilling.buy('{prod_id}', '{plan_id}'); }}
      else if (window.AndroidBilling) {{ window.AndroidBilling.buy('{prod_id}', '{plan_id}'); }}
    }} catch(e) {{}}
    </script>""", height=0)

def render_vip(db, user, is_pro, is_android=False):
    st.subheader("💎 Offres & Abonnements SmartStake")
    u_data = db.get(user, {}) if isinstance(db, dict) else {}
    tier = str(u_data.get("vip_tier") or ("oracle" if u_data.get("is_oracle") else ("pro" if is_pro else "free"))).lower()

    gp_t = st.query_params.get("gp_tier", "")
    if is_android and gp_t in ("pro", "oracle"):
        u_data["is_pro"] = True
        u_data["vip_tier"] = gp_t
        if gp_t == "oracle": u_data["is_oracle"] = True
        db[user] = u_data; save_db(db)
        is_pro, tier = True, gp_t
        del st.query_params["gp_tier"]
        st.balloons()

    if st.query_params.get("vip_ok") in ("1", "oracle"):
        t_req = "oracle" if st.query_params.get("vip_ok") == "oracle" else "pro"
        sig = st.query_params.get("sig", "")
        if sig and hmac.compare_digest(sig, _vip_sig(user, t_req)):
            u_data["is_pro"] = True
            u_data["vip_tier"] = t_req
            if t_req == "oracle": u_data["is_oracle"] = True
            db[user] = u_data; save_db(db)
            is_pro, tier = True, t_req
            for k in ("vip_ok", "sig"):
                if k in st.query_params: del st.query_params[k]
            st.balloons()

    if tier == "oracle":
        st.success(f"🌌 **Statut VIP ORACLE actif** pour **{user}** — Accès intégral aux **7 moteurs IA** dont **🌌 V8 Oracle**, **👑 V7 Apex** et **⚛️ V6 Quant**.")
    elif is_pro:
        st.success(f"👑 **Statut VIP PRO actif** pour **{user}** — Accès illimité jusqu'à **👑 V7 Apex** et **⚛️ V6 Quant** *(passe à **🌌 VIP Oracle** ci-dessous pour débloquer **🌌 V8 Oracle**)*.")
    else:
        restants = max(0, 10 - int(u_data.get("essai") or 0))
        st.warning(f"🆓 **Mode Découverte** : il te reste **{restants} analyse(s) gratuite(s)** sur 10 (moteurs V2 à 🦖 V5 Darwin).")

    st.markdown("""

    | Fonctionnalité | 🆓 Découverte | 👑 VIP Pro | 🌌 VIP Oracle |
    | :--- | :---: | :---: | :---: |
    | **Tarif Mensuel** | **0 €** | **4,90 € / mois** | **9,90 € / mois** |
    | **Tarif Annuel** *(Économie -49 %)* | **0 €** | **29,90 € / an** | **59,90 € / an** |
    | **📸 Scan Capture Bookmaker IA en 1 clic** | 10 essais | ✅ Illimité | ✅ Illimité |
    | **Moteurs ⚡ V2, 🧬 V3, 🤖 V4 & 🦖 V5 Darwin** | 10 essais | ✅ Illimité | ✅ Illimité |
    | **⚛️ V6 Quant & 👑 V7 Apex + Mode Coupe 🏆** | 🔒 | ✅ Inclus | ✅ Inclus |
    | **🔬 Spécialisation Chirurgicale Top 3 IA** | 🔒 | ✅ Inclus | ✅ Inclus |
    | **🌌 V8 Oracle (Évolution dirigée & Smart Money)** | 🔒 | 🔒 | ✅ **Exclusif** |
    """)

    if is_android:
        c_pro, c_orc = st.columns(2)
        with c_pro:
            st.markdown("#### 👑 VIP Pro")
            st.caption("4,90 €/mois • ou **29,90 €/an** (-49 %)")
            if st.button("👑 VIP Pro • 4,90 €/mois", key="gp_pro_m", use_container_width=True):
                _trigger_gp("vip_pro", "pro-mensuel")
            if st.button("👑 VIP Pro • 29,90 €/an", key="gp_pro_y", type="secondary" if is_pro else "primary", use_container_width=True):
                _trigger_gp("vip_pro", "pro-annuel")
        with c_orc:
            st.markdown("#### 🌌 VIP Oracle")
            st.caption("9,90 €/mois • ou **59,90 €/an** (-49 %)")
            if st.button("🌌 VIP Oracle • 9,90 €/mois", key="gp_orc_m", type="primary", use_container_width=True):
                _trigger_gp("vip_oracle", "oracle-mensuel")
            if st.button("🌌 VIP Oracle • 59,90 €/an", key="gp_orc_y", use_container_width=True):
                _trigger_gp("vip_oracle", "oracle-annuel")
        st.caption("🔒 Paiement sécurisé via Google Play • Résiliable à tout moment dans vos abonnements Google Play.")
    else:
        c_pro, c_orc = st.columns(2)
        with c_pro:
            st.markdown("#### 👑 VIP Pro")
            st.caption("4,90 €/mois • ou **29,90 €/an** (-49 %)")
            st.link_button("👑 VIP Pro • 4,90 €/mois", _pay_link(STRIPE_PRO_M, user), use_container_width=True)
            st.link_button("👑 VIP Pro • 29,90 €/an", _pay_link(STRIPE_PRO_Y, user), type="secondary" if is_pro else "primary", use_container_width=True)
        with c_orc:
            st.markdown("#### 🌌 VIP Oracle")
            st.caption("9,90 €/mois • ou **59,90 €/an** (-49 %)")
            st.link_button("🌌 VIP Oracle • 9,90 €/mois", _pay_link(STRIPE_ORC_M, user), type="primary", use_container_width=True)
            st.link_button("🌌 VIP Oracle • 59,90 €/an", _pay_link(STRIPE_ORC_Y, user), use_container_width=True)
        st.caption("🔒 Paiement sécurisé par carte bancaire via Stripe • Activation immédiate.")

    st.caption("⚠️ *Les performances affichées dans l'Arène IA proviennent de simulations historiques (backtests) et ne garantissent pas les résultats futurs.*")
    st.divider()
    with st.expander("🎟️ Activer un Code Promo / Accès Testeur", expanded=True):
        code_in = st.text_input("Entre ton code d'activation", key="vip_code_input").strip().upper()
        if st.button("Valider le code", use_container_width=True):
            if code_in and code_in in {CODE_PROMO_ORC, "ORACLE2026"}:
                u_data.update(is_pro=True, is_oracle=True, vip_tier="oracle")
                db[user] = u_data; save_db(db)
                st.success("✅ Code **VIP ORACLE** validé ! Accès intégral à **🌌 V8 Oracle**, **👑 V7 Apex** et **⚛️ V6 Quant**.")
                st.rerun()
            elif code_in and (code_in in {CODE_PROMO_VIP, "SMARTSTAKE2026"} or redeem_vip_code(code_in, user)):
                u_data.update(is_pro=True, vip_tier="pro")
                db[user] = u_data; save_db(db)
                st.success("✅ Code **VIP PRO** validé ! **👑 V7 Apex** & **⚛️ V6 Quant** débloqués.")
                st.rerun()
            else:
                st.error("Code invalide.")
                

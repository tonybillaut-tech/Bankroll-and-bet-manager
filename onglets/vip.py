import streamlit as st
import hashlib, hmac
from database import save_db, redeem_vip_code

STRIPE_URL = st.secrets.get("STRIPE_LINK", "https://stripe.com")
CODE_PROMO_VIP = str(st.secrets.get("VIP_CODE", "SMARTSTAKE2026")).strip().upper()

def _vip_sig(username: str) -> str:
    secret = st.secrets.get("SUPABASE_KEY", "smartstake_secret_2026").encode("utf-8")
    return hmac.new(secret, f"vip:{username.lower()}".encode("utf-8"), hashlib.sha256).hexdigest()[:16]

def render_vip(db, user, is_pro, is_android=False):
    st.subheader("💎 Espace VIP Pro — SmartStake")
    u_data = db.get(user, {}) if isinstance(db, dict) else {}

    if not is_pro and st.query_params.get("vip_ok") == "1":
        sig = st.query_params.get("sig", "")
        if sig and hmac.compare_digest(sig, _vip_sig(user)):
            u_data["is_pro"] = True
            db[user] = u_data
            save_db(db)
            is_pro = True
            del st.query_params["vip_ok"]
            if "sig" in st.query_params:
                del st.query_params["sig"]
            st.balloons()

    if is_pro:
        st.success(f"👑 **Statut VIP PRO actif** pour **{user}** — Accès illimité aux 6 moteurs dont **👑 V7 Apex** et **⚛️ V6 Quant**.")
    else:
        essais = int(u_data.get("essai") or 0)
        restants = max(0, 10 - essais)
        st.warning(f"🆓 **Mode Découverte** : il te reste **{restants} analyse(s) gratuite(s)** sur 10 (moteurs V2 à 🦖 V5 Darwin).")

    st.markdown("""
    ### Ce que débloque l'abonnement VIP Pro (29,90 €/an) :
    * **👑 Moteur Exclusif V7 Apex (VIP uniquement) :** méta-modèle hybride auto-évolutif fusionnant **🦖 V5 Darwin** et **⚛️ V6 Quant** avec indice de consensus parental
    * **⚛️ Moteur Exclusif V6 Quant (VIP uniquement) :** modèle quantitatif évolutif à 7 gènes intégrant les **xG pondérés**, la **dominance corners**, le **facteur fatigue / repos** et la **matrice des 64 scores**
    * **🔬 Spécialisation Chirurgicale Top 3 IA :** ré-entraînement en direct des 3 meilleures IA sur votre duel pour obtenir un vote de consensus (`3/3`, `2/3`, `1/3`)
    * **Analyses prédictives illimitées** sur les **19 championnats** + ligues personnalisées CSV + accès complet à **🦖 V5 Darwin**
    * **Détection automatique des Value Bets** et calcul de mise optimale (critère de Kelly fractionné)
    """)
    st.caption("⚠️ *Les performances affichées dans l'Arène IA proviennent de simulations historiques (backtests) et ne garantissent pas les résultats futurs.*")

    if not is_pro:
        st.divider()
        if is_android:
            st.info("📱 **Abonnement via Google Play Store :** bientôt disponible directement depuis l'application Android.")
        else:
            sep = "&" if "?" in STRIPE_URL else "?"
            pay_url = f"{STRIPE_URL}{sep}client_reference_id={user}" if "://stripe.com" in STRIPE_URL else STRIPE_URL
            st.link_button("🚀 Débloquer 👑 V7 Apex, ⚛️ V6 Quant & VIP Pro", pay_url, type="primary", use_container_width=True)
            st.caption("🔒 Paiement sécurisé par carte bancaire via Stripe • Activation immédiate.")

    st.divider()
    with st.expander("🎟️ Activer un Code Promo / Accès Testeur", expanded=True):
        code_in = st.text_input("Entre ton code d'activation", key="vip_code_input").strip().upper()
        if st.button("Valider le code", use_container_width=True):
            valid_codes = {CODE_PROMO_VIP, "SMARTSTAKE2026"}
            if code_in and (code_in in valid_codes or redeem_vip_code(code_in, user)):
                u_data["is_pro"] = True
                db[user] = u_data
                save_db(db)
                st.success("✅ Code validé ! Ton compte est désormais **VIP PRO** (👑 V7 Apex & ⚛️ V6 Quant débloqués).")
                st.rerun()
            else:
                st.error("Code invalide.")
                

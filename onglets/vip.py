import streamlit as st
from database import load_db, save_db
from i18n import get_lang, t

def render_vip(db, user, is_pro, is_android):
    fr = (get_lang() == "fr")
    lang = get_lang()
    fresh_db = load_db() or db
    u = fresh_db.get(user, {}) if user else {}
    is_pro = bool(is_pro or u.get("is_pro", False))
    is_oracle = bool(u.get("is_oracle", False))
    essai = int(u.get("essai") or 0)

    st.markdown(f"### {t('vip_title')}")
    st.caption(t("vip_sub"))

    if is_oracle:
        st.success(t("vip_oracle_active"))
    elif is_pro:
        st.info(t("vip_pro_active"))
    else:
        st.info(
            f"🆓 **Mode Découverte** — **{max(0, 10 - essai)} / 10** analyses gratuites restantes."
            if fr else
            f"🆓 **Free Trial** — **{max(0, 10 - essai)} / 10** free analyses remaining."
        )

    if fr:
        st.markdown("""

| Fonctionnalité | Gratuit | 👑 VIP Pro | 🌌 VIP Oracle |
| :--- | :---: | :---: | :---: |
| Suivi Bankroll & Statistiques | ✅ | ✅ | ✅ |
| Calculateur de mise & Cotes | ✅ | ✅ | ✅ |
| Pronostics IA (`V2` à `V5`) | 10 essais | Illimité | Illimité |
| Moteurs Avancés (`⚛️ V6`, `👑 V7`, `🌌 V8`) | ❌ | ✅ | ✅ |
| Spécialisation Top 3 IA & Filtres | ❌ | ✅ | ✅ |
| Scan Ticket OCR (Photo bookmaker) | ✅ | ✅ | ✅ |
""")
    else:
        st.markdown("""

| Feature | Free | 👑 VIP Pro | 🌌 VIP Oracle |
| :--- | :---: | :---: | :---: |
| Bankroll & Stats Tracking | ✅ | ✅ | ✅ |
| Stake & Odds Calculator | ✅ | ✅ | ✅ |
| AI Predictions (`V2` to `V5`) | 10 trials | Unlimited | Unlimited |
| Advanced Engines (`⚛️ V6`, `👑 V7`, `🌌 V8`) | ❌ | ✅ | ✅ |
| Top 3 AI Specialization & Filters | ❌ | ✅ | ✅ |
| OCR Bet Slip Scanner (Bookmaker Photo) | ✅ | ✅ | ✅ |
""")

    st.divider()

    if is_android:
        c_pro, c_orc = st.columns(2)
        with c_pro:
            st.markdown("#### 👑 VIP Pro")
            st.caption("4,90 €/mois • ou **29,90 €/an** (-49 %)" if fr else "€4.90/mo • or **€29.90/yr** (-49%)")
            st.link_button("👑 VIP Pro • 4,90 €/mois" if fr else "👑 VIP Pro • €4.90/mo", f"?platform=android&lang={lang}&tab=vip&gp_buy=vip_pro:pro-mensuel", use_container_width=True)
            st.link_button("👑 VIP Pro • 29,90 €/an" if fr else "👑 VIP Pro • €29.90/yr", f"?platform=android&lang={lang}&tab=vip&gp_buy=vip_pro:pro-annuel", type="secondary" if is_pro else "primary", use_container_width=True)
        with c_orc:
            st.markdown("#### 🌌 VIP Oracle")
            st.caption("9,90 €/mois • ou **59,90 €/an** (-49 %)" if fr else "€9.90/mo • or **€59.90/yr** (-49%)")
            st.link_button("🌌 VIP Oracle • 9,90 €/mois" if fr else "🌌 VIP Oracle • €9.90/mo", f"?platform=android&lang={lang}&tab=vip&gp_buy=vip_oracle:oracle-mensuel", type="primary", use_container_width=True)
            st.link_button("🌌 VIP Oracle • 59,90 €/an" if fr else "🌌 VIP Oracle • €59.90/yr", f"?platform=android&lang={lang}&tab=vip&gp_buy=vip_oracle:oracle-annuel", use_container_width=True)
        st.caption(t("vip_gp_notice"))
    else:
        st.info(
            "📱 Les abonnements **VIP Pro** et **VIP Oracle** se souscrivent directement depuis l'application Android **SmartStake** via Google Play."
            if fr else
            "📱 **VIP Pro** and **VIP Oracle** subscriptions can be activated directly inside the **SmartStake** Android app via Google Play."
        )
        

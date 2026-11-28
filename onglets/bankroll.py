import streamlit as st
import pandas as pd
from database import load_db, save_db
from moteur import check_results

def _get_uid(db):
    if isinstance(db, dict):
        v_users = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in v_users:
                return v_users[v.strip().lower()]
    return st.session_state.get("user_id", "")

def render_bankroll(user_data, db, capital_actuel):
    st.subheader("💰 Gestion de Bankroll")
    fresh_db = load_db() or db
    uid = _get_uid(fresh_db)
    u_fresh = fresh_db.get(uid, user_data) if uid else user_data
    cap_depart = float(u_fresh.get("capital_depart") or 20.0)
    paris = u_fresh.get("paris") if isinstance(u_fresh.get("paris"), list) else []

    gains_potentiels = 0.0
    mises_en_cours = 0.0
    for p in paris:
        st_p = str(p.get("Statut", ""))
        if "⏳" in st_p or "cours" in st_p:
            mise = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
            cote = float(p.get("Cote", 1.0) or 1.0)
            mises_en_cours += mise
            gains_potentiels += mise * cote

    bk_si_gain = round(capital_actuel + gains_potentiels, 2)
    bk_si_perte = round(capital_actuel, 2)
    diff_depart = round(capital_actuel - cap_depart, 2)

    st.metric(
        "💰 Montant de la Bankroll",
        f"{capital_actuel:.2f} €",
        delta=f"{diff_depart:+.2f} € vs départ ({cap_depart:.2f} €)"
    )

    c1, c2 = st.columns(2)
    c1.metric(
        "📈 Si gain(s)",
        f"{bk_si_gain:.2f} €",
        delta=f"+{gains_potentiels:.2f} €" if mises_en_cours > 0 else "Aucun pari en cours"
    )
    c2.metric(
        "📉 Si perte(s)",
        f"{bk_si_perte:.2f} €",
        delta=f"-{mises_en_cours:.2f} € engagés" if mises_en_cours > 0 else "0.00 € en jeu",
        delta_color="inverse" if mises_en_cours > 0 else "off"
    )

    with st.expander("⚙️ Modifier le montant de la Bankroll", expanded=False):
        nouveau_solde = st.number_input("Nouveau solde de Bankroll (€)", 1.0, 100000.0, float(capital_actuel), step=5.0, key="in_bk_act")
        if st.button("💾 Mettre à jour ma Bankroll", type="primary", use_container_width=True):
            nouveau_depart = round(cap_depart + (float(nouveau_solde) - float(capital_actuel)), 2)
            u_fresh["capital_depart"] = max(0.0, nouveau_depart)
            if uid:
                fresh_db[uid] = u_fresh
                save_db(fresh_db)
            st.rerun()

    if paris:
        st.dataframe(pd.DataFrame(paris), use_container_width=True)
        if st.button("🔄 Vérifier les résultats des matchs", use_container_width=True):
            u_fresh["paris"] = check_results(paris)
            if uid:
                fresh_db[uid] = u_fresh
                save_db(fresh_db)
            st.rerun()

        en_cours = [(i, p) for i, p in enumerate(paris) if "⏳" in str(p.get("Statut", "")) or "cours" in str(p.get("Statut", ""))]
        if en_cours:
            with st.expander(f"✍️ Valider un pari manuellement ({len(en_cours)} en cours)", expanded=True):
                for idx_p, p in en_cours:
                    m_lbl = p.get("Match", "Match")
                    pr_lbl = p.get("Pronostic") or p.get("Choix") or ""
                    ct_val = float(p.get("Cote", 1.0) or 1.0)
                    ms_val = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
                    st.markdown(f"**{m_lbl}** • `{pr_lbl}` *(Cote {ct_val:.2f} • {ms_val:.2f} €)*")
                    b1, b2, b3, b4 = st.columns(4)
                    if b1.button("✅ Gagné", key=f"win_{idx_p}", use_container_width=True):
                        paris[idx_p]["Statut"] = "✅ Gagné"
                        u_fresh["paris"] = paris
                        if uid:
                            fresh_db[uid] = u_fresh
                            save_db(fresh_db)
                        st.rerun()
                    if b2.button("❌ Perdu", key=f"los_{idx_p}", use_container_width=True):
                        paris[idx_p]["Statut"] = "❌ Perdu"
                        u_fresh["paris"] = paris
                        if uid:
                            fresh_db[uid] = u_fresh
                            save_db(fresh_db)
                        st.rerun()
                    if b3.button("🔄 Remb.", key=f"rem_{idx_p}", use_container_width=True):
                        paris[idx_p]["Statut"] = "🔄 Remboursé"
                        u_fresh["paris"] = paris
                        if uid:
                            fresh_db[uid] = u_fresh
                            save_db(fresh_db)
                        st.rerun()
                    if b4.button("🗑️ Suppr.", key=f"del_{idx_p}", use_container_width=True):
                        paris.pop(idx_p)
                        u_fresh["paris"] = paris
                        if uid:
                            fresh_db[uid] = u_fresh
                            save_db(fresh_db)
                        st.rerun()
    else:
        st.info("Aucun pari enregistré pour le moment. Lance une analyse dans l'onglet ⚽ Analyse.")

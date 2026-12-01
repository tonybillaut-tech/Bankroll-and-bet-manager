import streamlit as st
from datetime import datetime
from database import save_db
from moteur import CHAMPIONNATS, fetch_matches
from ana_core import pick_opt

def render_combo_manual(db, user, u, cap):
    st.markdown("### 🎫 Créateur de Ticket Combiné Manuel")
    st.caption("Compose librement un combiné de 2 à 6 matchs sans analyse IA.")

    lig = pick_opt("🏟️ Compétition", list(CHAMPIONNATS.keys()), "cm_lig", 0)
    fd = CHAMPIONNATS.get(lig)
    code_fd = next(iter(fd))
    with st.spinner("Chargement des équipes..."):
        df, err = fetch_matches(fd)
    if df.empty:
        st.error(f"⚠️ Flux indisponible ({err})."); return

    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))
    eq1 = pick_opt("🏠 Domicile", eqs, "cm_eq1", 0)
    eq2 = pick_opt("✈️ Extérieur", eqs, "cm_eq2", 1)
    if eq1 == eq2:
        st.warning("Choisis deux équipes différentes."); return

    c_ch, c_ct = st.columns([2, 1])
    choix_map = {f"1 • {eq1}": f"Victoire {eq1} (1)", "N • Match Nul": "Match Nul (N)", f"2 • {eq2}": f"Victoire {eq2} (2)"}
    sel_k = c_ch.selectbox("Issue choisie", list(choix_map.keys()), key="cm_issue")
    cote_in = c_ct.number_input("Cote", 1.01, 50.0, value=None, placeholder="1.85", step=0.05, key="cm_cote")

    legs = st.session_state.setdefault("man_combo_legs", [])
    if st.button("➕ Ajouter ce match au Ticket", type="secondary", use_container_width=True):
        if not cote_in:
            st.warning("⚠️ Saisis la cote de ta sélection."); return
        match_lbl = f"{eq1} vs {eq2}"
        legs[:] = [x for x in legs if x["match"] != match_lbl]
        if len(legs) >= 6:
            st.warning("Maximum 6 sélections par ticket combiné."); return
        legs.append({"match": match_lbl, "lbl": choix_map[sel_k], "cote": round(float(cote_in), 2), "code": code_fd})
        st.session_state["flash_msg"] = f"➕ Ajouté ({len(legs)}/6) : {match_lbl} → {choix_map[sel_k]} @ {float(cote_in):.2f}"
        st.rerun()

    if legs:
        st.divider()
        st.markdown(f"#### 📋 Ton Ticket ({len(legs)}/6 sélections)")
        c_tot = 1.0
        for i, lg in enumerate(legs):
            c_tot *= lg["cote"]
            col_t, col_x = st.columns([5, 1])
            col_t.markdown(f"**{i+1}. {lg['match']}** • `{lg['lbl']}` @ **{lg['cote']:.2f}**")
            if col_x.button("✖️", key=f"mcm_del_{i}", use_container_width=True):
                legs.pop(i); st.rerun()

        c_tot = round(c_tot, 2)
        def_m = min(max(0.50, round(cap * 0.02, 2)), max(0.50, float(cap)))
        m_val = st.number_input("Mise du combiné (€)", 0.50, max(1.0, float(cap)), def_m, step=0.50, key="mcm_mise")
        st.info(f"📊 Cote totale : **{c_tot:.2f}** • Gain potentiel : **{round(m_val * c_tot, 2):.2f} €**")

        b1, b2 = st.columns(2)
        if b1.button("🗑️ Vider le ticket", key="mcm_clr", use_container_width=True):
            st.session_state["man_combo_legs"] = []; st.rerun()
        if len(legs) >= 2 and b2.button(f"📥 Valider ({m_val:.2f} €)", key="mcm_save", type="primary", use_container_width=True):
            codes = {x["code"] for x in legs}
            code_t = next(iter(codes)) if len(codes) == 1 else "MULTI"
            u.setdefault("paris", []).append({
                "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "Code": code_t,
                "Moteur": "👤 Humain",
                "Match": " + ".join(x["match"] for x in legs),
                "Pronostic": " | ".join(x["lbl"] for x in legs),
                "Cote": c_tot,
                "Mise (€)": round(float(m_val), 2),
                "Statut": "⏳ En cours"
            })
            db[user] = u; save_db(db); st.session_state["man_combo_legs"] = []
            st.session_state["flash_msg"] = f"✅ Ticket Combiné Manuel validé ({len(legs)} matchs • Cote {c_tot:.2f} • {m_val:.2f} €) !"
            st.rerun()
      

import streamlit as st
from ana_blocks import _do_add_bet

def render_manual_bet_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, code_val, m_lbl, ko, c3, dt_now, probs, extra, fr: bool):
    t1, tn, t2 = probs
    with st.expander("✍️ Placer un pari en mode manuel (👤 Humain)" if fr else "✍️ Place a manual bet (👤 Manual)", expanded=False):
        opts = [
            (f"Victoire {eq1} (1)", float(c1_b), round(t1, 1)),
            ("Match Nul (N)", float(cn_b), round(tn, 1)),
            (f"Victoire {eq2} (2)", float(c2_b), round(t2, 1)),
            (f"1 DNB ({eq1})", round(float(c1_b) * (float(cn_b) - 1.0) / max(1.01, float(cn_b)), 2), round(t1 * 100.0 / max(1.0, t1 + t2), 1)),
            (f"2 DNB ({eq2})", round(float(c2_b) * (float(cn_b) - 1.0) / max(1.01, float(cn_b)), 2), round(t2 * 100.0 / max(1.0, t1 + t2), 1)),
        ]
        labels = [o[0] for o in opts]
        k_base = f"man_{code_val}_{eq1}_{eq2}"
        choix = st.selectbox("Pronostic" if fr else "Pick", labels, key=f"{k_base}_pick")
        idx = labels.index(choix)
        _, def_cote, pr_sel = opts[idx]

        cm1, cm2 = st.columns(2)
        cote_in = cm1.number_input("Cote" if fr else "Odds", min_value=1.01, max_value=100.0, value=max(1.01, def_cote), step=0.05, key=f"{k_base}_cote_{idx}")
        mise_in = cm2.number_input("Mise (€)" if fr else "Stake (€)", min_value=0.05, max_value=max(1.0, float(cap or 100.0)), value=min(1.0, max(0.10, round(float(cap or 20.0) * 0.02, 2))), step=0.10, key=f"{k_base}_mise")
        hors_cadre = st.checkbox("Hors cadre (exclu des stats principales)" if fr else "Out of framework", value=False, key=f"{k_base}_hc")

        edge_m = round(((cote_in * (pr_sel / 100.0)) - 1.0) * 100.0, 1)
        bet_obj = {
            "Date": dt_now,
            "Kickoff": ko,
            "Code": code_val,
            "Moteur": "👤 Humain",
            "Sources": ["humain"],
            "Match": m_lbl,
            "Pronostic": choix,
            "Cote": round(float(cote_in), 2),
            "Cote_init": round(float(cote_in), 2),
            "Cotes3": c3,
            "Proba": pr_sel,
            "Edge": edge_m,
            "Mise (€)": round(float(mise_in), 2),
            "HorsCadre": bool(hors_cadre),
            **extra,
        }
        bm1, bm2 = st.columns(2)
        bm1.button(
            "🛒 Panier Manuel" if fr else "🛒 Manual Slip",
            key=f"{k_base}_pan",
            use_container_width=True,
            on_click=_do_add_bet,
            args=(db, user, u, {**bet_obj, "Statut": "🛒 Panier"}, f"🛒 Pari manuel ajouté : {choix}" if fr else f"🛒 Manual bet added: {choix}"),
        )
        bm2.button(
            f"📥 {'Valider Manuel' if fr else 'Place Manual'} ({mise_in:.2f} €)",
            key=f"{k_base}_val",
            type="primary",
            use_container_width=True,
            on_click=_do_add_bet,
            args=(db, user, u, {**bet_obj, "Statut": "⏳ En cours"}, f"✅ Pari manuel validé : {choix} ({mise_in:.2f} €)" if fr else f"✅ Manual bet placed: {choix} (€{mise_in:.2f})"),
        )

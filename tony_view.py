import streamlit as st
import pandas as pd
from ana_blocks import _do_add_bet
from tony_v1 import calc_tony_v1

def render_tony_v1_box(db, user, u, cap, dd_m, df, eq1, eq2, c1_b, cn_b, c2_b, code_val, m_lbl, ko, c3, dt_now, extra, top_ia_lbl, fr):
    tv1 = calc_tony_v1(df, eq1, eq2, c1=c1_b, cn=cn_b, c2=c2_b, capital=cap)
    p1_t, pn_t, p2_t = tv1["p1"] * 100.0, tv1["pn"] * 100.0, tv1["p2"] * 100.0
    ct1, ctn, ct2 = tv1["ct1"], tv1["ctn"], tv1["ct2"]

    tony_opts = [
        (f"Victoire {eq1} (1)", f"Victoire {eq1} (1)", f"{eq1} Win (1)", p1_t, ct1, c1_b, round(tv1["mise_1"] * dd_m, 2), tv1["obj_1"]),
        ("Match Nul (N)", "Match Nul (N)", "Draw (X)", pn_t, ctn, cn_b, round(tv1["mise_n"] * dd_m, 2), tv1["obj_n"]),
        (f"Victoire {eq2} (2)", f"Victoire {eq2} (2)", f"{eq2} Win (2)", p2_t, ct2, c2_b, round(tv1["mise_2"] * dd_m, 2), tv1["obj_2"]),
    ]
    best_t = max(tony_opts, key=lambda x: x[3])
    t_lbl_db, t_lbl_fr, t_lbl_en, t_prob, t_ct, t_cre, t_mise, t_obj = best_t
    t_disp = t_lbl_fr if fr else t_lbl_en
    converge = (t_lbl_db == top_ia_lbl)
    over_50 = (t_prob > 50.0)

    with st.expander(f"📐 Tony (v1) • {p1_t:.0f}% / {pn_t:.0f}% / {p2_t:.0f}%" + (" • 🔥 >50%" if over_50 else "") + (" • ✅ Accord IA" if converge else ""), expanded=True):
        tc1, tcn, tc2 = st.columns(3)
        tc1.metric(f"1 ({eq1[:10]})", f"{p1_t:.1f}%", f"Th. {ct1:.2f}")
        tcn.metric("Nul" if fr else "Draw", f"{pn_t:.1f}%", f"Th. {ctn:.2f}")
        tc2.metric(f"2 ({eq2[:10]})", f"{p2_t:.1f}%", f"Th. {ct2:.2f}")

        if converge:
            st.success(f"🤝 **Convergence IA + Tony (v1)** sur **{t_disp}** !" if fr else f"🤝 **AI + Tony (v1) Agreement** on **{t_disp}**!")

        if over_50 and t_mise > 0 and t_cre > t_ct:
            t_edge = ((t_cre / t_ct) - 1.0) * 100.0
            st.caption(
                f"🎯 **Signal Tony (v1) (>50%) :** {t_disp} (**{t_prob:.1f}%**) • Cote **{t_cre:.2f}** (théorique **{t_ct:.2f}**, **+{t_edge:.1f}%**) • Objectif **{t_obj:.2f} €** • Mise : **{t_mise:.2f} €**"
                if fr else
                f"🎯 **Tony (v1) Signal (>50%):** {t_disp} (**{t_prob:.1f}%**) • Odds **{t_cre:.2f}** (fair **{t_ct:.2f}**, **+{t_edge:.1f}%**) • Target **{t_obj:.2f} €** • Stake: **{t_mise:.2f} €**"
            )
            tb1, tb2 = st.columns(2)
            base_t = {"Date": dt_now, "Kickoff": ko, "Code": code_val, "Moteur": "📐 Tony (v1)", "Match": m_lbl, "Pronostic": t_lbl_db, "Cote": round(t_cre, 2), "Cote_init": round(t_cre, 2), "Cotes3": c3, "Proba": round(t_prob, 1), "Edge": round(t_edge, 1), "Mise (€)": t_mise, **extra}
            tb1.button("🛒 Panier Tony" if fr else "🛒 Tony Slip", key=f"t_pan_{code_val}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, {**base_t, "Statut": "🛒 Panier"}, f"🛒 Panier Tony (v1) : {t_disp}"))
            tb2.button(f"📥 Valider ({t_mise:.2f} €)" if fr else f"📥 Bet ({t_mise:.2f} €)", key=f"t_val_{code_val}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, {**base_t, "Statut": "⏳ En cours"}, f"✅ Validé Tony (v1) : {t_disp}"))
        elif not over_50:
            st.caption(f"🛡️ **Aucun signal Tony (v1)** : probabilité max à **{t_prob:.1f}%** (seuil requis > 50%)." if fr else f"🛡️ **No Tony (v1) signal**: max probability at **{t_prob:.1f}%** (requires > 50%).")
        else:
            st.caption(f"ℹ️ **Condition >50% OK ({t_disp} à {t_prob:.1f}%)**, mais cote réelle **{t_cre:.2f}** ≤ théorique **{t_ct:.2f}**." if fr else f"ℹ️ **>50% condition met ({t_disp} at {t_prob:.1f}%)**, but odds **{t_cre:.2f}** ≤ fair **{t_ct:.2f}**.")

        det = tv1.get("detail") or {}
        if det:
            df_t = pd.DataFrame({
                "V": [det["general_1"][0], det["general_2"][0], det["domicile_1"][0], det["exterieur_2"][0], det["total_1"][0], det["total_2"][0], det["total_3"][0]],
                "N": [det["general_1"][1], det["general_2"][1], det["domicile_1"][1], det["exterieur_2"][1], det["total_1"][1], det["total_2"][1], det["total_3"][1]],
                "D": [det["general_1"][2], det["general_2"][2], det["domicile_1"][2], det["exterieur_2"][2], det["total_1"][2], det["total_2"][2], det["total_3"][2]],
            }, index=["Général 1 (11m)", "Général 2 (11m)", "Domicile 1 (6m)", "Extérieur 2 (6m)", "Total 1", "Total 2", "Total 3 (Bilan)"])
            st.dataframe(df_t, use_container_width=True)
            

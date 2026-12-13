import streamlit as st
import pandas as pd
from ana_blocks import _do_add_bet
from tony_v1 import calc_tony_v1
from tony_v2 import calc_tony_v2
from sizing import PROB_MIN_PCT

def render_tony_v1_box(db, user, u, cap, dd_m, df, eq1, eq2, c1_b, cn_b, c2_b, code_val, m_lbl, ko, c3, dt_now, extra, top_ia_lbl, fr):
    tv1 = calc_tony_v1(df, eq1, eq2, c1=c1_b, cn=cn_b, c2=c2_b, capital=cap)
    tv2 = calc_tony_v2(df, eq1, eq2, c1=c1_b, cn=cn_b, c2=c2_b, capital=cap)

    p1_1, pn_1, p2_1 = tv1["p1"] * 100.0, tv1["pn"] * 100.0, tv1["p2"] * 100.0
    p1_2, pn_2, p2_2 = tv2["p1"] * 100.0, tv2["pn"] * 100.0, tv2["p2"] * 100.0
    g2 = tv2.get("detail", {}).get("params", (11, 6, 1.0, 1.0))

    opts_2 = [
        (f"Victoire {eq1} (1)", f"Victoire {eq1} (1)", f"{eq1} Win (1)", p1_2, tv2["ct1"], c1_b, round(tv2["mise_1"] * dd_m, 2), tv2["obj_1"]),
        ("Match Nul (N)", "Match Nul (N)", "Draw (X)", pn_2, tv2["ctn"], cn_b, round(tv2["mise_n"] * dd_m, 2), tv2["obj_n"]),
        (f"Victoire {eq2} (2)", f"Victoire {eq2} (2)", f"{eq2} Win (2)", p2_2, tv2["ct2"], c2_b, round(tv2["mise_2"] * dd_m, 2), tv2["obj_2"]),
    ]
    t_lbl_db, t_lbl_fr, t_lbl_en, t_prob, t_ct, t_cre, t_mise, t_obj = max(opts_2, key=lambda x: x[3])
    t_disp = t_lbl_fr if fr else t_lbl_en
    converge = (t_lbl_db == top_ia_lbl)
    over_50 = (t_prob >= PROB_MIN_PCT)

    hdr = f"🧬 Tony (v2) • {p1_2:.0f}% / {pn_2:.0f}% / {p2_2:.0f}% (v1: {p1_1:.0f}/{pn_1:.0f}/{p2_1:.0f})"
    if over_50:
        hdr += " • 🔥 >50%"
    if converge:
        hdr += " • ✅ Accord IA"

    with st.expander(hdr, expanded=True):
        tc1, tcn, tc2 = st.columns(3)
        tc1.metric(f"1 ({eq1[:10]})", f"{p1_2:.1f}%", f"Th. {tv2['ct1']:.2f} (v1: {p1_1:.0f}%)")
        tcn.metric("Nul" if fr else "Draw", f"{pn_2:.1f}%", f"Th. {tv2['ctn']:.2f} (v1: {pn_1:.0f}%)")
        tc2.metric(f"2 ({eq2[:10]})", f"{p2_2:.1f}%", f"Th. {tv2['ct2']:.2f} (v1: {p2_1:.0f}%)")
        st.caption(f"⚙️ Gènes ligue : Fenêtre `{g2[0]}m` / Loc `{g2[1]}m` • Poids terrain `{g2[2]}` • Nul `{g2[3]}`")

        if converge:
            st.success(f"🤝 **Convergence IA + Tony (v2)** sur **{t_disp}** !" if fr else f"🤝 **AI + Tony (v2) Agreement** on **{t_disp}**!")

        if over_50 and t_mise > 0:
            t_edge = ((t_cre / t_ct) - 1.0) * 100.0
            st.caption(
                f"🎯 **Signal Tony (v2) (>50%) :** {t_disp} (**{t_prob:.1f}%**) • Cote **{t_cre:.2f}** (théorique **{t_ct:.2f}**, **{t_edge:+.1f}%**) • Mise pondérée : **{t_mise:.2f} €**"
                if fr else
                f"🎯 **Tony (v2) Signal (>50%):** {t_disp} (**{t_prob:.1f}%**) • Odds **{t_cre:.2f}** (fair **{t_ct:.2f}**, **{t_edge:+.1f}%**) • Weighted stake: **{t_mise:.2f} €**"
            )
            tb1, tb2 = st.columns(2)
            base_t = {"Date": dt_now, "Kickoff": ko, "Code": code_val, "Moteur": "🧬 Tony (v2)", "Match": m_lbl, "Pronostic": t_lbl_db, "Cote": round(t_cre, 2), "Cote_init": round(t_cre, 2), "Cotes3": c3, "Proba": round(t_prob, 1), "Edge": round(t_edge, 1), "Mise (€)": t_mise, **extra}
            tb1.button("🛒 Panier Tony v2" if fr else "🛒 Tony v2 Slip", key=f"t2_pan_{code_val}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, {**base_t, "Statut": "🛒 Panier"}, f"🛒 Panier Tony (v2) : {t_disp}"))
            tb2.button(f"📥 Valider ({t_mise:.2f} €)" if fr else f"📥 Bet ({t_mise:.2f} €)", key=f"t2_val_{code_val}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, {**base_t, "Statut": "⏳ En cours"}, f"✅ Validé Tony (v2) : {t_disp}"))
        else:
            st.caption(f"🛡️ **Aucun signal Tony (v2)** : probabilité max à **{t_prob:.1f}%** (seuil requis > 50%)." if fr else f"🛡️ **No Tony (v2) signal**: max probability at **{t_prob:.1f}%** (requires > 50%).")

        det = tv2.get("detail") or {}
        if det and "general_1" in det:
            df_t = pd.DataFrame({
                "V": [det["general_1"][0], det["general_2"][0], det["domicile_1"][0], det["exterieur_2"][0], det["total_3"][0]],
                "N": [det["general_1"][1], det["general_2"][1], det["domicile_1"][1], det["exterieur_2"][1], det["total_3"][1]],
                "D": [det["general_1"][2], det["general_2"][2], det["domicile_1"][2], det["exterieur_2"][2], det["total_3"][2]],
            }, index=[f"Général 1 ({g2[0]}m)", f"Général 2 ({g2[0]}m)", f"Domicile 1 ({g2[1]}m)", f"Extérieur 2 ({g2[1]}m)", "Bilan Pondéré"])
            st.dataframe(df_t, use_container_width=True)
            

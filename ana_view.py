import streamlit as st
import pandas as pd
from ana_refine import render_refine, get_refine_factor
from ana_blocks import _do_add_bet, manual_box, score_exact_box
from panier_clean import now_paris
from tony_v1 import calc_tony_v1
from i18n import get_lang

def _sync_lambdas(t1, t2, l1, l2):
    tot_l = max(1.2, float(l1) + float(l2))
    r = max(0.25, min(4.0, (float(t1) / max(1.0, float(t2))) ** 0.55))
    return round(tot_l * r / (1.0 + r), 2), round(tot_l / (1.0 + r), 2)

def calc_weighted_kelly(cap, r_pct, dd_m, prob_pct, c_th, c_re, edge, is_c):
    p_win = min(0.99, max(0.01, float(prob_pct) / 100.0))
    kelly_frac = max(0.0, ((p_win * float(c_re)) - 1.0) / max(0.05, float(c_re) - 1.0))
    kelly_base = min(float(cap) * (float(r_pct) / 100.0), float(cap) * kelly_frac) * float(dd_m)
    mkt_ratio = min(1.0, float(c_th) / max(1.01, float(c_re)))
    eff = 0.0 if is_c else (0.5 if edge < 8.0 else 1.0)
    mise = 0.0 if (is_c or cap <= 0) else round(kelly_base * mkt_ratio * eff, 2)
    return mise, mkt_ratio, eff

def _render_tony_v1_box(db, user, u, cap, dd_m, df, eq1, eq2, c1_b, cn_b, c2_b, code_val, m_lbl, ko, c3, dt_now, extra, top_ia_lbl, fr):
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

    with st.expander(f"📐 Tony (v1) • {p1_t:.0f}% / {pn_t:.0f}% / {p2_t:.0f}%" + (" • ✅ Accord IA" if converge else ""), expanded=True):
        tc1, tcn, tc2 = st.columns(3)
        tc1.metric(f"1 ({eq1[:10]})", f"{p1_t:.1f}%", f"Th. {ct1:.2f}")
        tcn.metric("Nul" if fr else "Draw", f"{pn_t:.1f}%", f"Th. {ctn:.2f}")
        tc2.metric(f"2 ({eq2[:10]})", f"{p2_t:.1f}%", f"Th. {ct2:.2f}")

        if converge:
            st.success(f"🤝 **Convergence IA + Tony (v1)** sur **{t_disp}** !" if fr else f"🤝 **AI + Tony (v1) Agreement** on **{t_disp}**!")

        if t_mise > 0 and t_cre > t_ct:
            t_edge = ((t_cre / t_ct) - 1.0) * 100.0
            st.caption(
                f"🎯 **Signal Tony (v1) :** {t_disp} • Cote **{t_cre:.2f}** (théorique **{t_ct:.2f}**, **+{t_edge:.1f}%**) • Objectif **{t_obj:.2f} €** • Mise : **{t_mise:.2f} €**"
                if fr else
                f"🎯 **Tony (v1) Signal:** {t_disp} • Odds **{t_cre:.2f}** (fair **{t_ct:.2f}**, **+{t_edge:.1f}%**) • Target **{t_obj:.2f} €** • Stake: **{t_mise:.2f} €**"
            )
            tb1, tb2 = st.columns(2)
            base_t = {"Date": dt_now, "Kickoff": ko, "Code": code_val, "Moteur": "📐 Tony (v1)", "Match": m_lbl, "Pronostic": t_lbl_db, "Cote": round(t_cre, 2), "Cote_init": round(t_cre, 2), "Cotes3": c3, "Proba": round(t_prob, 1), "Edge": round(t_edge, 1), "Mise (€)": t_mise, **extra}
            tb1.button("🛒 Panier Tony" if fr else "🛒 Tony Slip", key=f"t_pan_{code_val}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, {**base_t, "Statut": "🛒 Panier"}, f"🛒 Panier Tony (v1) : {t_disp}"))
            tb2.button(f"📥 Valider ({t_mise:.2f} €)" if fr else f"📥 Bet ({t_mise:.2f} €)", key=f"t_val_{code_val}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, {**base_t, "Statut": "⏳ En cours"}, f"✅ Validé Tony (v1) : {t_disp}"))
        else:
            st.caption(f"ℹ️ Favori Tony (v1) : **{t_disp}** ({t_prob:.1f}% • cote th. **{t_ct:.2f}** vs réelle **{t_cre:.2f}** — pas d'écart positif)." if fr else f"ℹ️ Tony (v1) top pick: **{t_disp}** ({t_prob:.1f}% • fair **{t_ct:.2f}** vs odds **{t_cre:.2f}** — no positive edge).")

        det = tv1.get("detail") or {}
        if det:
            df_t = pd.DataFrame({
                "V": [det["general_1"][0], det["general_2"][0], det["domicile_1"][0], det["exterieur_2"][0], det["total_1"][0], det["total_2"][0], det["total_3"][0]],
                "N": [det["general_1"][1], det["general_2"][1], det["domicile_1"][1], det["exterieur_2"][1], det["total_1"][1], det["total_2"][1], det["total_3"][1]],
                "D": [det["general_1"][2], det["general_2"][2], det["domicile_1"][2], det["exterieur_2"][2], det["total_1"][2], det["total_2"][2], det["total_3"][2]],
            }, index=["Général 1 (11m)", "Général 2 (11m)", "Domicile 1 (6m)", "Extérieur 2 (6m)", "Total 1", "Total 2", "Total 3 (Bilan)"])
            st.dataframe(df_t, use_container_width=True)

def render_ana_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, code_fd, res):
    fr = (get_lang() == "fr")
    eq1, eq2, ko = res["eq1"], res["eq2"], str(res.get("kickoff") or "").strip()
    m_lbl = f"{eq1} vs {eq2} ({ko})" if ko else f"{eq1} vs {eq2}"
    code_val = res.get("code") or code_fd
    cup_cfg = res.get("cup_cfg") if isinstance(res.get("cup_cfg"), dict) else None
    cross_league = bool(cup_cfg and cup_cfg.get("l1") and cup_cfg.get("l2") and cup_cfg.get("l1") != cup_cfg.get("l2"))
    c3 = [round(float(res["c1"]), 2), round(float(res["cn"]), 2), round(float(res["c2"]), 2)]
    t1, tn, t2, c1_b, cn_b, c2_b, dnb = res["t1"], res["tn"], res["t2"], res["c1"], res["cn"], res["c2"], res["dnb"]
    l1, l2 = _sync_lambdas(t1, t2, res["l1"], res["l2"])
    if ko: st.caption(f"🕒 **{'Coup d\'envoi' if fr else 'Kickoff'} :** {ko}")
    if res.get("q_info"): st.caption(res["q_info"])
    m1, mn, m2 = st.columns(3)
    fw = "Juste" if fr else "Fair"
    m1.metric(f"🏠 {eq1}", f"{t1:.1f}%", f"{fw} {100/max(1.0, t1):.2f}")
    mn.metric("🤝 Nul" if fr else "🤝 Draw", f"{tn:.1f}%", f"{fw} {100/max(1.0, tn):.2f}")
    m2.metric(f"✈️ {eq2}", f"{t2:.1f}%", f"{fw} {100/max(1.0, t2):.2f}")
    if cross_league:
        st.info("🧭 **Championnats différents** — mise pondérée automatiquement selon le désaccord du marché." if fr else "🧭 **Different leagues** — stake weighted automatically based on market disagreement.")
    tot = max(1.0, t1 + tn + t2)
    cands = [
        (f"1 DNB ({eq1})", f"1 Remboursé si Nul ({eq1})", f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1_b*(cn_b-1)/cn_b, round(t1*100/max(1.0, t1+t2), 1)),
        (f"2 DNB ({eq2})", f"2 Remboursé si Nul ({eq2})", f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2_b*(cn_b-1)/cn_b, round(t2*100/max(1.0, t1+t2), 1)),
    ] if dnb else [
        (f"Victoire {eq1} (1)", f"Victoire {eq1} (1)", f"{eq1} Win (1)", tot/max(1.0, t1), c1_b, round(t1, 1)),
        ("Match Nul (N)", "Match Nul (N)", "Draw (X)", tot/max(1.0, tn), cn_b, round(tn, 1)),
        (f"Victoire {eq2} (2)", f"Victoire {eq2} (2)", f"{eq2} Win (2)", tot/max(1.0, t2), c2_b, round(t2, 1)),
    ]

    top_cand = max(cands, key=lambda x: x[5])
    lbl_db, lbl_fr, lbl_en, c_th, c_re, pr_c = top_cand
    disp = lbl_fr if fr else lbl_en
    edge = ((c_re / c_th) - 1.0) * 100.0
    dt_now = now_paris().strftime("%d/%m/%Y %H:%M")
    extra = {"CupCfg": cup_cfg} if cup_cfg else {}

    if edge >= 5.0:
        _, ref_tag = get_refine_factor(res, dnb, target_lbl=lbl_db) if is_pro else (1.0, "")
        is_c = ("Contradiction" in ref_tag)
        mise, mkt_ratio, eff = calc_weighted_kelly(cap, r_pct, dd_m, pr_c, c_th, c_re, edge, is_c)
        banner_txt = (
            f"{'🚨' if is_c else ('⚠️' if eff < 1.0 else '💎')} **COTE AVANTAGEUSE : {disp}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Align. **{mkt_ratio*100:.0f}%** • Mise : **{mise:.2f} €**"
            if fr else
            f"{'🚨' if is_c else ('⚠️' if eff < 1.0 else '💎')} **VALUE BET : {disp}** • Odds **{c_re:.2f}** (fair **{c_th:.2f}**, **+{edge:.1f}%**) • Align. **{mkt_ratio*100:.0f}%** • Stake: **{mise:.2f} €**"
        )
        (st.error if is_c else (st.warning if eff < 1.0 else st.success))(banner_txt)
        ab1, ab2 = st.columns(2)
        base = {"Date": dt_now, "Kickoff": ko, "Code": code_val, "Moteur": res.get("moteur", "—"), "Match": m_lbl, "Pronostic": lbl_db, "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Cotes3": c3, "Proba": pr_c, "Edge": round(edge, 1), "Mise (€)": mise, **extra}
        ep, ev = {**base, "Statut": "🛒 Panier"}, {**base, "Statut": "⏳ En cours"}
        ab1.button("🛒 Panier" if fr else "🛒 Bet Slip", key=f"br_{code_val}_{eq1}_{eq2}_0", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, ep, f"🛒 Panier : {disp}"))
        if is_c or mise <= 0:
            ab2.button("🛑 Bloqué (0 €)" if fr else "🛑 Blocked", key=f"sb_{code_val}_{eq1}_{eq2}_0", disabled=True, use_container_width=True)
        else:
            ab2.button(f"{'⚠️' if eff < 1.0 else '📥'} {'Valider' if fr else 'Bet'} ({mise:.2f} €)", key=f"sb_{code_val}_{eq1}_{eq2}_0", type="primary", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, ev, f"✅ Validé : {disp}"))
    else:
        st.info(
            f"🛡️ **Aucune cote avantageuse sur le favori ({disp} à {pr_c:.1f}%)** — cote **{c_re:.2f}** vs juste **{c_th:.2f}** ({edge:+.1f}% < +5%)."
            if fr else
            f"🛡️ **No Value Bet on top probability ({disp} at {pr_c:.1f}%)** — odds **{c_re:.2f}** vs fair **{c_th:.2f}** ({edge:+.1f}% < +5%)."
        )
        ew = {"Date": dt_now, "Kickoff": ko, "Code": code_val, "Moteur": res.get("moteur", "🤖 IA"), "Match": m_lbl, "Pronostic": lbl_db, "Cote": round(float(c_re), 2), "Cote_init": round(float(c_re), 2), "Cotes3": c3, "Proba": pr_c, "Edge": round(edge, 1), "Mise (€)": 0.0, "Statut": "🛒 Panier", **extra}
            st.button(f"🛒 {'Ajouter au panier IA' if fr else 'Add to AI slip'} ({disp} @{c_re:.2f})", key=f"bw_{code_val}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, ew, f"🛒 Panier IA : {disp}"))

    if not cross_league and isinstance(df, pd.DataFrame) and len(df) >= 10:
        _render_tony_v1_box(db, user, u, cap, dd_m, df, eq1, eq2, c1_b, cn_b, c2_b, code_val, m_lbl, ko, c3, dt_now, extra, lbl_db, fr)

    manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, code_val, ko, probs=(round(t1, 1), round(tn, 1), round(t2, 1)))
    if is_pro:
        render_refine(df, eq1, eq2, c1_b, cn_b, c2_b, dnb, v4c, res)
    score_exact_box(l1, l2, cap, r_pct, dd_m, fr)
    

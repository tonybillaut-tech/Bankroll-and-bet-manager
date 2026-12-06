import streamlit as st
from datetime import datetime
from ana_refine import render_refine, get_refine_factor
from ana_widgets import do_add_bet, manual_box, score_exact_box
from i18n import get_lang

def _sync_lambdas(t1, t2, l1, l2):
    tot_l = max(1.2, float(l1) + float(l2))
    r = max(0.25, min(4.0, (float(t1) / max(1.0, float(t2))) ** 0.55))
    return round(tot_l * r / (1.0 + r), 2), round(tot_l / (1.0 + r), 2)

def render_ana_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, code_fd, res):
    fr = (get_lang() == "fr")
    eq1, eq2 = res["eq1"], res["eq2"]
    kickoff = str(res.get("kickoff") or "").strip()
    match_lbl = f"{eq1} vs {eq2} ({kickoff})" if kickoff else f"{eq1} vs {eq2}"
    t1, tn, t2, c1_b, cn_b, c2_b, dnb = res["t1"], res["tn"], res["t2"], res["c1"], res["cn"], res["c2"], res["dnb"]
    l1, l2 = _sync_lambdas(t1, t2, res["l1"], res["l2"])
    if kickoff: st.caption(f"🕒 **{'Coup d\'envoi' if fr else 'Kickoff'} :** {kickoff}")
    if res.get("q_info"): st.caption(res["q_info"])
    m1, mn, m2 = st.columns(3)
    fair_w = "Juste" if fr else "Fair"
    m1.metric(f"🏠 {eq1}", f"{t1:.1f}%", f"{fair_w} {100/max(1.0, t1):.2f}")
    mn.metric("🤝 Nul" if fr else "🤝 Draw", f"{tn:.1f}%", f"{fair_w} {100/max(1.0, tn):.2f}")
    m2.metric(f"✈️ {eq2}", f"{t2:.1f}%", f"{fair_w} {100/max(1.0, t2):.2f}")
    tot = max(1.0, t1 + tn + t2)
    cands = (
        [(f"1 DNB ({eq1})", f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1_b*(cn_b-1)/cn_b, round(t1*100/max(1.0, t1+t2), 1)), (f"2 DNB ({eq2})", f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2_b*(cn_b-1)/cn_b, round(t2*100/max(1.0, t1+t2), 1))]
        if dnb else
        [(f"Victoire {eq1} (1)", f"{eq1} Win (1)", tot/max(1.0, t1), c1_b, round(t1, 1)), ("Match Nul (N)", "Draw (X)", tot/max(1.0, tn), cn_b, round(tn, 1)), (f"Victoire {eq2} (2)", f"{eq2} Win (2)", tot/max(1.0, t2), c2_b, round(t2, 1))]
    )
    found = False
    for idx, (lbl_db, lbl_en, c_th, c_re, pr_c) in enumerate(cands):
        disp = lbl_db if fr else lbl_en
        p_dec = max(0.01, pr_c / 100.0)
        ev = c_re * p_dec
        edge = (ev - 1.0) * 100.0
        if edge >= 5.0 and c_re >= 1.40:
            found = True
            ref_mult, ref_tag = get_refine_factor(res, dnb, target_lbl=lbl_db) if is_pro else (1.0, "")
            is_contra = ("Contradiction" in ref_tag)
            conf_mkt = min(1.0, (1.0 / c_re) / p_dec)
            conf_ia = 0.0 if is_contra else (0.45 if ref_mult <= 0.0 else min(1.0, ref_mult))
            conf_tot = round(conf_mkt * conf_ia, 3)
            mise_kelly = min(cap, ((cap * r_pct / 100.0) * (c_re / 2.0)) / max(0.1, c_re - 1.0)) * dd_m

            if is_contra or conf_tot <= 0.0:
                mise, conf_pct = 0.0, 0
                st.error(f"🚨 **CONTRADICTION : {disp}** • EV **{ev:.2f}** (`+{edge:.1f}%`) • Confiance : **0 %** • Mise : **0.00 €** *({ref_tag})*" if fr else f"🚨 **CONTRADICTION: {disp}** • EV **{ev:.2f}** (`+{edge:.1f}%`) • Confidence: **0%** • Stake: **0.00 €** *({ref_tag})*")
            else:
                conf_pct = round(conf_tot * 100.0)
                mise = round(max(0.50, mise_kelly * conf_tot), 2) if cap >= 0.50 else 0.0
                ref_note = f" • {ref_tag}" if ref_tag else ""
                box_fn = st.success if conf_pct >= 65 else st.warning
                box_fn(
                    f"💎 **{disp}** @ **{c_re:.2f}** (juste **{c_th:.2f}**) • EV : **{ev:.2f}** (`+{edge:.1f}%`) • Align. marché : **{round(conf_mkt*100)}%** • Confiance : **{conf_pct}%**{ref_note} → Mise : **{mise:.2f} €**"
                    if fr else
                    f"💎 **{disp}** @ **{c_re:.2f}** (fair **{c_th:.2f}**) • EV: **{ev:.2f}** (`+{edge:.1f}%`) • Market align: **{round(conf_mkt*100)}%** • Confidence: **{conf_pct}%**{ref_note} → Stake: **{mise:.2f} €**"
                )

            ab1, ab2 = st.columns(2)
            e_pan = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": kickoff, "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": match_lbl, "Pronostic": lbl_db, "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)], "Proba": pr_c, "Edge": round(edge, 1), "Conf": conf_pct, "Mise (€)": mise, "Statut": "🛒 Panier"}
            e_val = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": kickoff, "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": match_lbl, "Pronostic": lbl_db, "Cote": round(c_re, 2), "Mise (€)": mise, "Statut": "⏳ En cours"}
            ab1.button("🛒 Panier" if fr else "🛒 Bet Slip", key=f"br_{eq1}_{eq2}_{idx}", use_container_width=True, on_click=do_add_bet, args=(db, user, u, e_pan, f"🛒 Ajouté au panier : {disp} @ {c_re:.2f}" if fr else f"🛒 Added to slip: {disp} @ {c_re:.2f}"))
            if is_contra or mise <= 0:
                ab2.button("🛑 Bloqué (0 €)" if fr else "🛑 Blocked (0 €)", key=f"sv_blk_{eq1}_{eq2}_{idx}", disabled=True, use_container_width=True)
            else:
                ab2.button(f"📥 {'Valider' if fr else 'Bet'} ({mise:.2f} €)", key=f"sv_{eq1}_{eq2}_{idx}", type="primary", use_container_width=True, on_click=do_add_bet, args=(db, user, u, e_val, f"✅ Pari validé : {disp} @ {c_re:.2f} ({mise:.2f} €)" if fr else f"✅ Bet placed: {disp} @ {c_re:.2f} ({mise:.2f} €)"))
    if not found:
        st.info("🛡️ **Aucun Value Bet IA (EV < 1.05)** — cote trop serrée. Utilise le **🛒 Panier** ou le **👤 Pari humain simple** ci-dessous." if fr else "🛡️ **No AI Value Bet (EV < 1.05)** — odds too tight. Use the **🛒 Bet Slip** or **👤 Manual single bet** below.")
        best_db, best_en, best_th, best_re, best_pr = max(cands, key=lambda x: x[3] / x[2])
        best_disp = best_db if fr else best_en
        best_edge = round(((best_re * (best_pr / 100.0)) - 1.0) * 100.0, 1)
        e_wait = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": kickoff, "Code": res.get("code", code_fd), "Moteur": res.get("moteur", "🤖 IA"), "Match": match_lbl, "Pronostic": best_db, "Cote": round(float(best_re), 2), "Cote_init": round(float(best_re), 2), "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)], "Proba": best_pr, "Edge": best_edge, "Conf": 0, "Mise (€)": 0.0, "Statut": "🛒 Panier"}
        st.button(f"🛒 {'Ajouter au panier IA' if fr else 'Add to AI slip'} ({best_disp} @{best_re:.2f})", key=f"br_ia_w_{eq1}_{eq2}", use_container_width=True, on_click=do_add_bet, args=(db, user, u, e_wait, f"🛒 Ajouté au panier IA : {best_disp} @ {best_re:.2f}" if fr else f"🛒 Added to AI slip: {best_disp} @ {best_re:.2f}"))

    manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, res.get("code", code_fd), kickoff, probs=(round(t1, 1), round(tn, 1), round(t2, 1)))
    if is_pro: render_refine(df, eq1, eq2, c1_b, cn_b, c2_b, dnb, v4c, res)
    score_exact_box(l1, l2, cap, r_pct, dd_m, fr)
    

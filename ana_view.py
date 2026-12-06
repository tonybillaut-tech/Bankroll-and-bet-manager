import streamlit as st
import math
from datetime import datetime
from database import load_db, save_db
from ana_refine import render_refine, get_refine_factor
from i18n import get_lang

def _sync_lambdas(t1, t2, l1, l2):
    tot_l = max(1.2, float(l1) + float(l2))
    r = max(0.25, min(4.0, (float(t1) / max(1.0, float(t2))) ** 0.55))
    return round(tot_l * r / (1.0 + r), 2), round(tot_l / (1.0 + r), 2)

def _do_add_bet(db, user, u, entry, msg):
    fresh = load_db() or db or {}
    uid = user
    if not uid or uid not in fresh:
        vu = {k.lower(): k for k in fresh if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in vu:
                uid = vu[v.strip().lower()]
                break
    target = fresh.get(uid) if (uid and isinstance(fresh.get(uid), dict)) else u
    target.setdefault("paris", []).append(entry)
    if uid:
        fresh[uid] = target
        save_db(fresh)
    st.session_state["flash_msg"] = msg

def manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, code_fd, kickoff="", probs=(0.0, 0.0, 0.0)):
    fr = (get_lang() == "fr")
    match_lbl = f"{eq1} vs {eq2} ({kickoff})" if kickoff else f"{eq1} vs {eq2}"
    with st.expander("👤 Pari humain simple (panier ou validation)" if fr else "👤 Manual single bet (slip or confirm)", expanded=False):
        opts = {
            f"1 • {eq1} @{c1_b:.2f}": (f"Victoire {eq1} (1)", f"{eq1} Win (1)", c1_b, probs[0]),
            f"N • {'Nul' if fr else 'Draw'} @{cn_b:.2f}": ("Match Nul (N)", "Draw (X)", cn_b, probs[1]),
            f"2 • {eq2} @{c2_b:.2f}": (f"Victoire {eq2} (2)", f"{eq2} Win (2)", c2_b, probs[2]),
        }
        ch = st.selectbox("Choix" if fr else "Selection", list(opts.keys()), key=f"m_ch_{eq1}_{eq2}")
        m_val = st.number_input("Mise (€)" if fr else "Stake (€)", 0.50, max(1.0, float(cap)), min(max(0.50, round(cap * 0.02, 2)), max(0.50, float(cap))), step=0.50, key=f"m_v_{eq1}_{eq2}")
        lbl_db, lbl_ui, cote_m, pr_m = opts[ch]
        disp = lbl_db if fr else lbl_ui
        edge_m = round(((float(cote_m) * float(pr_m) / 100.0) - 1.0) * 100.0, 1) if pr_m > 0 else 0.0
        b1, b2 = st.columns(2)
        e_pan = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": kickoff, "Code": code_fd, "Moteur": "👤 Humain", "Match": match_lbl, "Pronostic": lbl_db, "Cote": round(float(cote_m), 2), "Cote_init": round(float(cote_m), 2), "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)], "Proba": round(float(pr_m), 1), "Edge": edge_m, "Mise (€)": round(float(m_val), 2), "Statut": "🛒 Panier"}
        e_val = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": kickoff, "Code": code_fd, "Moteur": "👤 Humain", "Match": match_lbl, "Pronostic": lbl_db, "Cote": round(float(cote_m), 2), "Mise (€)": round(float(m_val), 2), "Statut": "⏳ En cours"}
        b1.button("🛒 Panier" if fr else "🛒 Bet Slip", key=f"m_br_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_pan, f"🛒 Ajouté au panier : {disp} @ {cote_m:.2f}" if fr else f"🛒 Added to slip: {disp} @ {cote_m:.2f}"))
        b2.button(f"📥 {'Valider' if fr else 'Bet'} ({m_val:.2f} €)", key=f"m_ok_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_val, f"✅ Pari humain validé : {disp} @ {cote_m:.2f}" if fr else f"✅ Manual bet placed: {disp} @ {cote_m:.2f}"))

def render_ana_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, code_fd, res):
    fr = (get_lang() == "fr")
    eq1, eq2 = res["eq1"], res["eq2"]
    kickoff = str(res.get("kickoff") or "").strip()
    match_lbl = f"{eq1} vs {eq2} ({kickoff})" if kickoff else f"{eq1} vs {eq2}"
    t1, tn, t2, c1_b, cn_b, c2_b, dnb = res["t1"], res["tn"], res["t2"], res["c1"], res["cn"], res["c2"], res["dnb"]
    l1, l2 = _sync_lambdas(t1, t2, res["l1"], res["l2"])
    if kickoff:
        st.caption(f"🕒 **{'Coup d\'envoi' if fr else 'Kickoff'} :** {kickoff}")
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
        edge = ((c_re / c_th) - 1.0) * 100.0
        if edge >= 5.0 and c_re >= 1.40:
            found = True
            ref_mult, ref_tag = get_refine_factor(res, dnb, target_lbl=lbl_db) if is_pro else (1.0, "")
            is_contra = ("Contradiction" in ref_tag)
            mise_raw = min(cap, ((cap * r_pct / 100.0) * (c_re / 2.0)) / max(0.1, c_re - 1.0)) * dd_m

            if is_contra:
                mise = 0.0
                st.error(
                    f"🚨 **CONTRADICTION : {disp}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Mise : **0.00 €** *(bloqué : {ref_tag})*"
                    if fr else
                    f"🚨 **CONTRADICTION: {disp}** • Odds **{c_re:.2f}** (fair **{c_th:.2f}**, **+{edge:.1f}%**) • Stake: **0.00 €** *(blocked: {ref_tag})*"
                )
            else:
                prudent_reasons = []
                eff_mult = 1.0 if ref_mult >= 0.75 else 0.5
                if ref_mult <= 0.0:
                    prudent_reasons.append(ref_tag or ("prudence Top 3 IA" if fr else "Top 3 AI caution"))
                elif ref_mult < 0.75 and ref_tag:
                    prudent_reasons.append(ref_tag)
                if edge < 8.0:
                    eff_mult = 0.5
                    prudent_reasons.append("edge modéré" if fr else "moderate edge")
                elif edge > 35.0:
                    eff_mult = 0.5
                    prudent_reasons.append("écart élevé • vérifier absents" if fr else "high gap • check lineups")

                is_prudent = (eff_mult < 1.0)
                mise = round(max(0.50, mise_raw * eff_mult), 2) if cap >= 0.50 else 0.0
                if is_prudent:
                    warn_note = f" • *({'Mise prudente 50% : ' + ', '.join(prudent_reasons) if fr else 'Cautious 50% stake: ' + ', '.join(prudent_reasons)})*"
                    st.warning(
                        f"⚠️ **VALUE BET : {disp}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Mise : **{mise:.2f} €**{warn_note}"
                        if fr else
                        f"⚠️ **VALUE BET: {disp}** • Odds **{c_re:.2f}** (fair **{c_th:.2f}**, **+{edge:.1f}%**) • Stake: **{mise:.2f} €**{warn_note}"
                    )
                else:
                    ok_note = f" • *({ref_tag})*" if ref_tag else ""
                    st.success(
                        f"💎 **VALUE BET : {disp}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Mise : **{mise:.2f} €**{ok_note}"
                        if fr else
                        f"💎 **VALUE BET: {disp}** • Odds **{c_re:.2f}** (fair **{c_th:.2f}**, **+{edge:.1f}%**) • Stake: **{mise:.2f} €**{ok_note}"
                    )

            ab1, ab2 = st.columns(2)
            e_pan = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": kickoff, "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": match_lbl, "Pronostic": lbl_db, "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)], "Proba": pr_c, "Edge": round(edge, 1), "Mise (€)": mise, "Statut": "🛒 Panier"}
            e_val = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": kickoff, "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": match_lbl, "Pronostic": lbl_db, "Cote": round(c_re, 2), "Mise (€)": mise, "Statut": "⏳ En cours"}
            ab1.button("🛒 Panier" if fr else "🛒 Bet Slip", key=f"br_{eq1}_{eq2}_{idx}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_pan, f"🛒 Ajouté au panier : {disp} @ {c_re:.2f}" if fr else f"🛒 Added to slip: {disp} @ {c_re:.2f}"))
            if is_contra or mise <= 0:
                ab2.button("🛑 Bloqué (0 €)" if fr else "🛑 Blocked (0 €)", key=f"sv_blk_{eq1}_{eq2}_{idx}", disabled=True, use_container_width=True)
            else:
                b_ico = "⚠️" if is_prudent else "📥"
                ab2.button(f"{b_ico} {'Valider' if fr else 'Bet'} ({mise:.2f} €)", key=f"sv_{eq1}_{eq2}_{idx}", type="primary", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_val, f"✅ Pari validé : {disp} @ {c_re:.2f} ({mise:.2f} €)" if fr else f"✅ Bet placed: {disp} @ {c_re:.2f} ({mise:.2f} €)"))
    if not found:
        st.info(
            "🛡️ **Aucun Value Bet IA (< +5 %)** — cote trop serrée pour l'algorithme. Tu peux l'ajouter au **🛒 Panier** pour surveiller la cote ou utiliser le **👤 Pari humain simple** juste ci-dessous."
            if fr else
            "🛡️ **No AI Value Bet (< +5%)** — odds are too tight for the algorithm. You can add it to the **🛒 Bet Slip** to track odds or place a **👤 Manual single bet** right below."
        )
        best_db, best_en, best_th, best_re, best_pr = max(cands, key=lambda x: x[3] / x[2])
        best_disp = best_db if fr else best_en
                          

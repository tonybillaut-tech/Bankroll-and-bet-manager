import streamlit as st
from datetime import datetime
from ana_refine import render_refine, get_refine_factor
from ana_view import _sync_lambdas, calc_weighted_kelly
from ana_blocks import _do_add_bet, manual_box, score_exact_box
from i18n import get_lang


def render_cup_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, res):
    fr = (get_lang() == "fr")
    eq1, eq2, ko = res["eq1"], res["eq2"], str(res.get("kickoff") or "").strip()
    m_lbl = f"{eq1} vs {eq2} ({ko})" if ko else f"{eq1} vs {eq2}"
    t1, tn, t2, c1_b, cn_b, c2_b, dnb = (
        res["t1"],
        res["tn"],
        res["t2"],
        res["c1"],
        res["cn"],
        res["c2"],
        res["dnb"],
    )
    l1, l2 = _sync_lambdas(t1, t2, res["l1"], res["l2"])

    cfg = res.get("cup_cfg") if isinstance(res.get("cup_cfg"), dict) else {}
    cross_league = bool(cfg.get("l1") and cfg.get("l2") and cfg.get("l1") != cfg.get("l2"))

    fw = "Juste" if fr else "Fair"
    m1, mn, m2 = st.columns(3)
    m1.metric(f"🏠 {eq1}", f"{t1:.1f}%", f"{fw} {100/max(1.0, t1):.2f}")
    mn.metric("🤝 Nul" if fr else "🤝 Draw", f"{tn:.1f}%", f"{fw} {100/max(1.0, tn):.2f}")
    m2.metric(f"✈️ {eq2}", f"{t2:.1f}%", f"{fw} {100/max(1.0, t2):.2f}")

    if cross_league:
        st.info(
            "🧭 **Championnats différents : mode manuel recommandé** — le moteur n'est pas calibré entre ces ligues."
            if fr
            else "🧭 **Different leagues: manual mode recommended** — the engine isn't calibrated across these leagues."
        )
        inv = (1.0 / c1_b, 1.0 / cn_b, 1.0 / c2_b)
        inv_s = sum(inv)
        mkt_probs = tuple(round(100.0 * x / inv_s, 1) for x in inv)
        manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, "CUP", ko, probs=mkt_probs)
        return

    tot = max(1.0, t1 + tn + t2)
    cands = (
        [
            (f"1 DNB ({eq1})", f"1 DNB ({eq1})", 1.0 + t2 / max(1.0, t1), c1_b * (cn_b - 1) / cn_b, round(t1 * 100 / max(1.0, t1 + t2), 1)),
            (f"2 DNB ({eq2})", f"2 DNB ({eq2})", 1.0 + t1 / max(1.0, t2), c2_b * (cn_b - 1) / cn_b, round(t2 * 100 / max(1.0, t1 + t2), 1)),
        ]
        if dnb
        else [
            (f"Victoire {eq1} (1)", f"{eq1} Win (1)", tot / max(1.0, t1), c1_b, round(t1, 1)),
            ("Match Nul (N)", "Draw (X)", tot / max(1.0, tn), cn_b, round(tn, 1)),
            (f"Victoire {eq2} (2)", f"{eq2} Win (2)", tot / max(1.0, t2), c2_b, round(t2, 1)),
        ]
    )
    cands.sort(key=lambda x: x[4], reverse=True)

    found = False
    for idx, (lbl_db, lbl_en, c_th, c_re, pr_c) in enumerate(cands):
        disp, edge = (lbl_db if fr else lbl_en), ((c_re / c_th) - 1.0) * 100.0
        if edge >= 5.0:
            found = True
            _, ref_tag = get_refine_factor(res, dnb, target_lbl=lbl_db) if is_pro else (1.0, "")
            is_c = ("Contradiction" in ref_tag)
            mise, mkt_ratio, eff = calc_weighted_kelly(cap, r_pct, dd_m, pr_c, c_th, c_re, edge, is_c)
            (st.error if is_c else (st.warning if eff < 1.0 else st.success))(
                f"{'🚨' if is_c else ('⚠️' if eff < 1.0 else '💎')} **VALUE BET : {disp}** ({pr_c:.1f}%) • "
                f"Cote **{c_re:.2f}** ({fw.lower()} **{c_th:.2f}**, **+{edge:.1f}%**) • "
                f"Align. **{mkt_ratio*100:.0f}%** • Mise : **{mise:.2f} €**"
            )
            ab1, ab2 = st.columns(2)
            ep = {
                "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "Kickoff": ko,
                "Code": "CUP",
                "Moteur": res.get("moteur", "—"),
                "Match": m_lbl,
                "Pronostic": lbl_db,
                "Cote": round(c_re, 2),
                "Cote_init": round(c_re, 2),
                "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)],
                "Proba": pr_c,
                "Edge": round(edge, 1),
                "Mise (€)": mise,
                "Statut": "🛒 Panier",
                "CupCfg": res.get("cup_cfg"),
            }
            ev = {
                "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "Kickoff": ko,
                "Code": "CUP",
                "Moteur": res.get("moteur", "—"),
                "Match": m_lbl,
                "Pronostic": lbl_db,
                "Cote": round(c_re, 2),
                "Mise (€)": mise,
                "Statut": "⏳ En cours",
            }
            ab1.button(
                "🛒 Panier" if fr else "🛒 Bet Slip",
                key=f"brc_{eq1}_{eq2}_{idx}",
                use_container_width=True,
                on_click=_do_add_bet,
                args=(db, user, u, ep, f"🛒 Panier Coupe : {disp}"),
            )
            if is_c or mise <= 0:
                ab2.button(
                    "🛑 Bloqué (0 €)" if fr else "🛑 Blocked",
                    key=f"svc_{eq1}_{eq2}_{idx}",
                    disabled=True,
                    use_container_width=True,
                )
            else:
                ab2.button(
                    f"{'⚠️' if eff < 1.0 else '📥'} {'Valider' if fr else 'Bet'} ({mise:.2f} €)",
                    key=f"svc_{eq1}_{eq2}_{idx}",
                    type="primary",
                    use_container_width=True,
                    on_click=_do_add_bet,
                    args=(db, user, u, ev, f"✅ Pari Coupe : {disp}"),
                )

    if not found:
        st.info(
            "🛡️ **Aucun Value Bet détecté (< +5 %)** — cote trop serrée."
            if fr
            else "🛡️ **No AI Value Bet (< +5%)** — odds too tight."
        )
        bdb, ben, bth, bre, bpr = max(cands, key=lambda x: x[3] / x[2])
        ew = {
            "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "Kickoff": ko,
            "Code": "CUP",
            "Moteur": res.get("moteur", "🤖 IA"),
            "Match": m_lbl,
            "Pronostic": bdb,
            "Cote": round(float(bre), 2),
            "Cote_init": round(float(bre), 2),
            "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)],
            "Proba": bpr,
            "Edge": round(((bre / bth) - 1.0) * 100.0, 1),
            "Mise (€)": 0.0,
            "Statut": "🛒 Panier",
            "CupCfg": res.get("cup_cfg"),
        }
        st.button(
            f"🛒 {'Ajouter au panier IA' if fr else 'Add to AI slip'} ({bdb if fr else ben} @{bre:.2f})",
            key=f"bwc_{eq1}_{eq2}",
            use_container_width=True,
            on_click=_do_add_bet,
            args=(db, user, u, ew, f"🛒 Panier IA Coupe : {bdb}"),
        )

    manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, "CUP", ko, probs=(round(t1, 1), round(tn, 1), round(t2, 1)))
    if is_pro:
        render_refine(df, eq1, eq2, c1_b, cn_b, c2_b, dnb, v4c, res)
    score_exact_box(l1, l2, cap, r_pct, dd_m, fr)
        

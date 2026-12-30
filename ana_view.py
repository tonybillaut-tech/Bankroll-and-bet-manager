import streamlit as st
import pandas as pd
from ana_alerts import maybe_notify_sniper_pick
from ana_refine import render_refine, get_refine_factor
from ana_blocks import _do_add_bet, manual_box, score_exact_box
from ana_fwd import auto_log_forward
from ana_ui import render_match_banner
from ana_view_helpers import (
    sync_lambdas as _sync_lambdas,
    format_data_freshness,
    apply_post_match_calib,
    render_panier_shortcut,
)
from onglets.panier.calculs import now_paris
from tony_view import render_tony_v1_box
from sizing import calc_weighted_kelly, check_signal_rules
from i18n import get_lang

def render_ana_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, code_fd, res):
    fr = (get_lang() == "fr")
    if (flash := st.session_state.pop("flash_msg", None)):
        st.toast(flash, icon="✅")
        st.success(flash)

    eq1, eq2, ko = res["eq1"], res["eq2"], str(res.get("kickoff") or "").strip()
    lig_lbl = str(res.get("ligue") or st.session_state.get("_ana_last_lig") or code_fd or "").strip()
    mot_lbl = str(res.get("moteur") or st.session_state.get("ana_moteur") or "").strip()
    m_lbl = f"{eq1} vs {eq2} ({ko})" if ko else f"{eq1} vs {eq2}"
    code_val = res.get("code") or code_fd
    cup_cfg = res.get("cup_cfg") if isinstance(res.get("cup_cfg"), dict) else None
    cross_league = bool(cup_cfg and cup_cfg.get("l1") and cup_cfg.get("l2") and cup_cfg.get("l1") != cup_cfg.get("l2"))
    c3 = [round(float(res["c1"]), 2), round(float(res["cn"]), 2), round(float(res["c2"]), 2)]
    t1, tn, t2, c1_b, cn_b, c2_b, dnb = res["t1"], res["tn"], res["t2"], res["c1"], res["cn"], res["c2"], res["dnb"]
    l1, l2 = _sync_lambdas(t1, t2, res["l1"], res["l2"])

    render_match_banner(lig_lbl, eq1, eq2, cotes=c3, kickoff=ko, moteur=mot_lbl)

    fwd_ok = False
    if not cross_league:
        try:
            fwd_ok = auto_log_forward(db, code_val, eq1, eq2, ko, mot_lbl or "IA", t1, tn, t2, c1_b, cn_b, c2_b, dnb)
        except Exception:
            fwd_ok = False

    if fwd_ok:
        st.caption("⏱️ **Forward-Test verrouillé**" if fr else "⏱️ **Forward-Test locked**")
    if (fresh_txt := format_data_freshness(df, fr)):
        st.caption(fresh_txt)
    if res.get("q_info"):
        st.caption(res["q_info"])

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

    lbl_db, lbl_fr, lbl_en, c_th, c_re, pr_c = max(cands, key=lambda x: x[5])
    pr_c, c_th = apply_post_match_calib(mot_lbl, code_val, pr_c, c_th, fr)

    disp = lbl_fr if fr else lbl_en
    edge = ((c_re / c_th) - 1.0) * 100.0
    dt_now = now_paris().strftime("%d/%m/%Y %H:%M")
    extra = {"CupCfg": cup_cfg} if cup_cfg else {}

    _, ref_tag = get_refine_factor(res, dnb, target_lbl=lbl_db) if is_pro else (1.0, "")
    is_c = ("Contradiction" in ref_tag)
    ok_sig, reason_sig = check_signal_rules(pr_c, c_th, c_re, edge_pct=edge, is_c=is_c)

    probs3 = [round(float(t1), 1), round(float(tn), 1), round(float(t2), 1)]
    base_panier = {"Date": dt_now, "Kickoff": ko, "Code": code_val, "Ligue": lig_lbl, "Moteur": mot_lbl or "🤖 IA", "Match": m_lbl, "Pronostic": "", "Cote": 0.0, "Cote_init": 0.0, "Cotes3": c3, "Probs3": probs3, "DNB": bool(dnb), "Proba": 0.0, "Edge": 0.0, "Mise (€)": 0.0, "Statut": "🛒 Panier", **extra}

    if ok_sig:
        mise, mkt_ratio, eff = calc_weighted_kelly(cap, r_pct, dd_m, pr_c, c_th, c_re, edge, is_c)
        if mise > 0 and not is_c:
            maybe_notify_sniper_pick(lig_lbl or code_val, eq1, eq2, lbl_db, c_re, edge, mot_lbl or "🤖 IA")

        banner_txt = f"{'⚠️' if eff < 1.0 else '💎'} **COTE AVANTAGEUSE : {disp}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Align. **{mkt_ratio*100:.0f}%** • Mise : **{mise:.2f} €**" if fr else f"{'⚠️' if eff < 1.0 else '💎'} **VALUE BET : {disp}** • Odds **{c_re:.2f}** (fair **{c_th:.2f}**, **+{edge:.1f}%**) • Align. **{mkt_ratio*100:.0f}%** • Stake: **{mise:.2f} €**"
        (st.warning if eff < 1.0 else st.success)(banner_txt)
        if is_pro:
            render_refine(df, eq1, eq2, c1_b, cn_b, c2_b, dnb, v4c, res)
        ab1, ab2 = st.columns(2)
        ev = {**base_panier, "Moteur": mot_lbl or "—", "Pronostic": lbl_db, "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Proba": pr_c, "Edge": round(edge, 1), "Mise (€)": mise, "Statut": "⏳ En cours"}
        ab1.button("🛒 Panier (sans issue)" if fr else "🛒 Bet Slip (open)", key=f"br_{code_val}_{eq1}_{eq2}_0", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, base_panier, f"🛒 Match ajouté au panier (issue ouverte) : {m_lbl}" if fr else f"🛒 Match added to slip (open outcome): {m_lbl}"))
        if mise <= 0:
            ab2.button("🛑 Bloqué (0 €)" if fr else "🛑 Blocked", key=f"sb_{code_val}_{eq1}_{eq2}_0", disabled=True, use_container_width=True)
        else:
            ab2.button(f"{'⚠️' if eff < 1.0 else '📥'} {'Valider' if fr else 'Bet'} ({mise:.2f} €)", key=f"sb_{code_val}_{eq1}_{eq2}_0", type="primary", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, ev, f"✅ Pari validé : {disp} ({mise:.2f} €)" if fr else f"✅ Bet placed: {disp} (€{mise:.2f})"))
    else:
        st.info(f"🛡️ **Signal bloqué ({disp})** — {reason_sig}." if fr else f"🛡️ **Signal filtered ({disp})** — {reason_sig}.")
        if is_pro:
            render_refine(df, eq1, eq2, c1_b, cn_b, c2_b, dnb, v4c, res)
        st.button(f"🛒 {'Ajouter au panier (sans issue)' if fr else 'Add to slip (open outcome)'}", key=f"bw_{code_val}_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, base_panier, f"🛒 Match ajouté au panier (issue ouverte) : {m_lbl}" if fr else f"🛒 Match added to slip (open outcome): {m_lbl}"))

    manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, code_val, ko, probs=(round(t1, 1), round(tn, 1), round(t2, 1)), cup_cfg=cup_cfg)

    if not any(k in mot_lbl.lower() for k in ("tony (v2)", "tony 2", "tv2")) and not cross_league and isinstance(df, pd.DataFrame) and len(df) >= 10:
        try:
            render_tony_v1_box(db, user, u, cap, dd_m, df, eq1, eq2, c1_b, cn_b, c2_b, code_val, m_lbl, ko, c3, dt_now, extra, lbl_db, fr)
        except Exception:
            pass

    try:
        score_exact_box(l1, l2, cap, r_pct, dd_m, fr)
    except Exception:
        pass
    render_panier_shortcut(u, fr)

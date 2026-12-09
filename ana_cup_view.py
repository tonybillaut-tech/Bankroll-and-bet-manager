import streamlit as st
from datetime import datetime
from database import save_db
from ana_core import add_combo
from ana_refine import render_refine, get_refine_factor
from ana_view import _sync_lambdas, calc_weighted_kelly
from ana_blocks import manual_box, score_exact_box
from i18n import get_lang

def render_cup_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, res):
    fr = (get_lang() == "fr")
    eq1, eq2, ko = res["eq1"], res["eq2"], str(res.get("kickoff") or "").strip()
    t1, tn, t2, c1_b, cn_b, c2_b, dnb = res["t1"], res["tn"], res["t2"], res["c1"], res["cn"], res["c2"], res["dnb"]
    l1, l2 = _sync_lambdas(t1, t2, res["l1"], res["l2"])
    m1, mn, m2 = st.columns(3)
    m1.metric(f"🏠 {eq1}", f"{t1:.1f}%", f"Juste {100/max(1.0, t1):.2f}")
    mn.metric("🤝 Nul", f"{tn:.1f}%", f"Juste {100/max(1.0, tn):.2f}")
    m2.metric(f"✈️ {eq2}", f"{t2:.1f}%", f"Juste {100/max(1.0, t2):.2f}")
    tot = max(1.0, t1 + tn + t2)
    cands = [(t1*100.0/max(1.0, t1+t2), f"1 DNB ({eq1})", 1.0+t2/max(1.0, t1), c1_b*(cn_b-1)/cn_b), (t2*100.0/max(1.0, t1+t2), f"2 DNB ({eq2})", 1.0+t1/max(1.0, t2), c2_b*(cn_b-1)/cn_b)] if dnb else [(t1, f"Victoire {eq1} (1)", tot/max(1.0, t1), c1_b), (tn, "Match Nul (N)", tot/max(1.0, tn), cn_b), (t2, f"Victoire {eq2} (2)", tot/max(1.0, t2), c2_b)]
    cands.sort(key=lambda x: x[0], reverse=True)
    found = False
    for prob_pct, lbl, c_th, c_re in cands:
        edge = ((c_re / c_th) - 1.0) * 100.0
        if edge >= 5.0:
            found = True
            _, ref_tag = get_refine_factor(res, dnb, target_lbl=lbl) if is_pro else (1.0, "")
            is_c = ("Contradiction" in ref_tag)
            mise, mkt_ratio, eff = calc_weighted_kelly(cap, r_pct, dd_m, prob_pct, c_th, c_re, edge, is_c)
            (st.error if is_c else (st.warning if eff < 1.0 else st.success))(f"{'🚨' if is_c else ('⚠️' if eff < 1.0 else '💎')} **VALUE BET : {lbl}** ({prob_pct:.1f}%) • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Align. **{mkt_ratio*100:.0f}%** • Mise : **{mise:.2f} €**")
            ab1, ab2, ab3 = st.columns(3)
            if ab1.button("➕ Combiné", key=f"cbc_{lbl}", use_container_width=True): add_combo(f"{eq1} vs {eq2}", lbl, c_re, 1.0 / max(1.01, c_th), "CUP", "🤖 IA"); st.rerun()
            if ab2.button("📝 Brouillon", key=f"brc_{lbl}", use_container_width=True):
                u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": ko, "Code": "CUP", "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Mise (€)": mise, "Statut": "📝 Brouillon"})
                db[user] = u; save_db(db); st.session_state["flash_msg"] = f"📝 Brouillon Coupe : {lbl} @ {c_re:.2f}"; st.rerun()
            if is_c or mise <= 0: ab3.button("🛑 Bloqué (0 €)", key=f"svc_{lbl}", disabled=True, use_container_width=True)
            elif ab3.button(f"{'⚠️' if eff < 1.0 else '📥'} ({mise:.2f} €)", key=f"svc_{lbl}", type="primary", use_container_width=True):
                u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Kickoff": ko, "Code": "CUP", "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Mise (€)": mise, "Statut": "⏳ En cours"})
                db[user] = u; save_db(db); st.session_state["flash_msg"] = f"✅ Pari Coupe : {lbl} @ {c_re:.2f} ({mise:.2f} €)"; st.rerun()
    if not found: st.warning("🛡️ **Aucun Value Bet détecté.**")
    manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, "CUP", ko, probs=(round(t1, 1), round(tn, 1), round(t2, 1)))
    if is_pro: render_refine(df, eq1, eq2, c1_b, cn_b, c2_b, dnb, v4c, res)
    score_exact_box(l1, l2, cap, r_pct, dd_m, fr)

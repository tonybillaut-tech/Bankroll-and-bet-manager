import streamlit as st
import math
from datetime import datetime
from database import save_db
from ana_core import add_combo
from ana_refine import render_refine, get_refine_factor

def render_cup_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, res):
    eq1, eq2 = res["eq1"], res["eq2"]
    t1, tn, t2, l1, l2, c1_b, cn_b, c2_b, dnb = res["t1"], res["tn"], res["t2"], res["l1"], res["l2"], res["c1"], res["cn"], res["c2"], res["dnb"]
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
        if edge >= 5.0 and c_re >= 1.40:
            found = True
            _, ref_tag = get_refine_factor(res, dnb, target_lbl=lbl) if is_pro else (1.0, "")
            is_c = ("Contradiction" in ref_tag)
            kelly_base = min(cap, ((cap * r_pct / 100.0) * (c_re / 2.0)) / max(0.1, c_re - 1.0)) * dd_m
            mkt_ratio = min(1.0, float(c_th) / max(1.01, float(c_re)))
            eff = 0.0 if is_c else (0.5 if edge < 8.0 else 1.0)
            mise = 0.0 if (is_c or cap <= 0) else round(kelly_base * mkt_ratio * eff, 2)
            (st.error if is_c else (st.warning if eff < 1.0 else st.success))(f"{'🚨' if is_c else ('⚠️' if eff < 1.0 else '💎')} **VALUE BET : {lbl}** ({prob_pct:.1f}%) • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Align. **{mkt_ratio*100:.0f}%** • Mise : **{mise:.2f} €**")
            ab1, ab2, ab3 = st.columns(3)
            if ab1.button("➕ Combiné", key=f"cbc_{lbl}", use_container_width=True): add_combo(f"{eq1} vs {eq2}", lbl, c_re, 1.0 / max(1.01, c_th), "CUP", "🤖 IA"); st.rerun()
            if ab2.button("📝 Brouillon", key=f"brc_{lbl}", use_container_width=True):
                u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": "CUP", "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Mise (€)": mise, "Statut": "📝 Brouillon"})
                db[user] = u; save_db(db); st.session_state["flash_msg"] = f"📝 Brouillon Coupe : {lbl} @ {c_re:.2f}"; st.rerun()
            if is_c or mise <= 0: ab3.button("🛑 Bloqué (0 €)", key=f"svc_{lbl}", disabled=True, use_container_width=True)
            elif ab3.button(f"{'⚠️' if eff < 1.0 else '📥'} ({mise:.2f} €)", key=f"svc_{lbl}", type="primary", use_container_width=True):
                u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": "CUP", "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Mise (€)": mise, "Statut": "⏳ En cours"})
                db[user] = u; save_db(db); st.session_state["flash_msg"] = f"✅ Pari Coupe : {lbl} @ {c_re:.2f} ({mise:.2f} €)"; st.rerun()
    if not found: st.warning("🛡️ **Aucun Value Bet détecté.**")
    with st.expander("👤 Pari humain simple (miser ou brouillon)", expanded=False):
        opts = {f"1 • {eq1} @{c1_b:.2f}": (f"Victoire {eq1} (1)", c1_b), f"N • Nul @{cn_b:.2f}": ("Match Nul (N)", cn_b), f"2 • {eq2} @{c2_b:.2f}": (f"Victoire {eq2} (2)", c2_b)}
        ch = st.selectbox("Choix", list(opts.keys()), key=f"mc_ch_{eq1}_{eq2}")
        m_val = st.number_input("Mise (€)", 0.50, max(1.0, float(cap)), min(max(0.50, round(cap * 0.02, 2)), max(0.50, float(cap))), step=0.50, key=f"mc_v_{eq1}_{eq2}")
        lbl_m, cote_m = opts[ch]
        b1, b2 = st.columns(2)
        if b1.button("📝 Brouillon", key=f"mc_br_{eq1}_{eq2}", use_container_width=True):
            u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": "CUP", "Moteur": "👤 Humain", "Match": f"{eq1} vs {eq2}", "Pronostic": lbl_m, "Cote": round(float(cote_m), 2), "Cote_init": round(float(cote_m), 2), "Mise (€)": round(float(m_val), 2), "Statut": "📝 Brouillon"})
            db[user] = u; save_db(db); st.session_state["flash_msg"] = f"📝 Brouillon Coupe : {lbl_m} @ {cote_m:.2f}"; st.rerun()
        if b2.button(f"📥 Valider ({m_val:.2f} €)", key=f"mc_ok_{eq1}_{eq2}", use_container_width=True):
            u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": "CUP", "Moteur": "👤 Humain", "Match": f"{eq1} vs {eq2}", "Pronostic": lbl_m, "Cote": round(float(cote_m), 2), "Mise (€)": round(float(m_val), 2), "Statut": "⏳ En cours"})
            db[user] = u; save_db(db); st.session_state["flash_msg"] = f"✅ Pari humain Coupe : {lbl_m} @ {cote_m:.2f}"; st.rerun()
    if is_pro: render_refine(df, eq1, eq2, c1_b, cn_b, c2_b, dnb, v4c, res)
    gs = sorted([((math.exp(-l1)*(l1**g1)/math.factorial(g1))*(math.exp(-l2)*(l2**g2)/math.factorial(g2))*100.0, f"{g1}-{g2}") for g1 in range(5) for g2 in range(5)], reverse=True)
    top_p, top_s = next(iter(gs))
    with st.expander(f"🎯 Score Exact : {top_s} ({top_p:.1f}%) • Buts : {l1:.2f} - {l2:.2f}", expanded=True):
        for prob, sc in gs[:3]: st.write(f"• **{sc}** : **{prob:.1f}%** *(Mise : {round(min(cap*0.025, cap*r_pct/250.0)*dd_m, 2):.2f} €)*")
        st.caption(f"🛡️ Risque max : **{r_pct:.1f} %** *(réglable dans 📜 Bankroll)*")
                                                  

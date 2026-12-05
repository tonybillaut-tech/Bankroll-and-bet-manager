import streamlit as st
import math
from datetime import datetime
from database import save_db
from ana_refine import render_refine, get_refine_factor

def _sync_lambdas(t1, t2, l1, l2):
    tot_l = max(1.2, float(l1) + float(l2))
    r = max(0.25, min(4.0, (float(t1) / max(1.0, float(t2))) ** 0.55))
    return round(tot_l * r / (1.0 + r), 2), round(tot_l / (1.0 + r), 2)

def _do_add_bet(db, user, u, entry, msg):
    u.setdefault("paris", []).append(entry)
    db[user] = u
    save_db(db)
    st.session_state["flash_msg"] = msg

def manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, code_fd):
    with st.expander("👤 Pari humain simple (panier ou validation)", expanded=False):
        opts = {f"1 • {eq1} @{c1_b:.2f}": (f"Victoire {eq1} (1)", c1_b), f"N • Nul @{cn_b:.2f}": ("Match Nul (N)", cn_b), f"2 • {eq2} @{c2_b:.2f}": (f"Victoire {eq2} (2)", c2_b)}
        ch = st.selectbox("Choix", list(opts.keys()), key=f"m_ch_{eq1}_{eq2}")
        m_val = st.number_input("Mise (€)", 0.50, max(1.0, float(cap)), min(max(0.50, round(cap * 0.02, 2)), max(0.50, float(cap))), step=0.50, key=f"m_v_{eq1}_{eq2}")
        lbl_m, cote_m = opts[ch]
        b1, b2 = st.columns(2)
        e_pan = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": code_fd, "Moteur": "👤 Humain", "Match": f"{eq1} vs {eq2}", "Pronostic": lbl_m, "Cote": round(float(cote_m), 2), "Cote_init": round(float(cote_m), 2), "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)], "Mise (€)": round(float(m_val), 2), "Statut": "🛒 Panier"}
        e_val = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": code_fd, "Moteur": "👤 Humain", "Match": f"{eq1} vs {eq2}", "Pronostic": lbl_m, "Cote": round(float(cote_m), 2), "Mise (€)": round(float(m_val), 2), "Statut": "⏳ En cours"}
        b1.button("🛒 Panier", key=f"m_br_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_pan, f"🛒 Ajouté au panier : {lbl_m} @ {cote_m:.2f}"))
        b2.button(f"📥 Valider ({m_val:.2f} €)", key=f"m_ok_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_val, f"✅ Pari humain validé : {lbl_m} @ {cote_m:.2f}"))

def render_ana_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, code_fd, res):
    eq1, eq2 = res["eq1"], res["eq2"]
    t1, tn, t2, c1_b, cn_b, c2_b, dnb = res["t1"], res["tn"], res["t2"], res["c1"], res["cn"], res["c2"], res["dnb"]
    l1, l2 = _sync_lambdas(t1, t2, res["l1"], res["l2"])
    ref_mult, ref_tag = get_refine_factor(res, dnb) if is_pro else (1.0, "")
    if res.get("q_info"): st.caption(res["q_info"])
    m1, mn, m2 = st.columns(3)
    m1.metric(f"🏠 {eq1}", f"{t1:.1f}%", f"Juste {100/max(1.0, t1):.2f}")
    mn.metric("🤝 Nul", f"{tn:.1f}%", f"Juste {100/max(1.0, tn):.2f}")
    m2.metric(f"✈️ {eq2}", f"{t2:.1f}%", f"Juste {100/max(1.0, t2):.2f}")
    tot = max(1.0, t1 + tn + t2)
    cands = [(f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1_b*(cn_b-1)/cn_b), (f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2_b*(cn_b-1)/cn_b)] if dnb else [(f"Victoire {eq1} (1)", tot/max(1.0, t1), c1_b), ("Match Nul (N)", tot/max(1.0, tn), cn_b), (f"Victoire {eq2} (2)", tot/max(1.0, t2), c2_b)]
    found = False
    for idx, (lbl, c_th, c_re) in enumerate(cands):
        edge = ((c_re / c_th) - 1.0) * 100.0
        if edge >= 8.0 and c_re >= 1.50:
            found = True
            mise_raw = min(cap, ((cap * r_pct / 100.0) * (c_re / 2.0)) / max(0.1, c_re - 1.0)) * dd_m
            mise = round(mise_raw * ref_mult, 2)
            tag_str = f" • *({ref_tag})*" if ref_tag and ref_mult < 1.0 else ""
            st.success(f"💎 **VALUE BET : {lbl}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Mise : **{mise:.2f} €**{tag_str}")
            ab1, ab2 = st.columns(2)
            e_pan = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)], "Mise (€)": mise, "Statut": "🛒 Panier"}
            e_val = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Mise (€)": mise, "Statut": "⏳ En cours"}
            ab1.button("🛒 Ajouter au panier", key=f"br_{eq1}_{eq2}_{idx}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_pan, f"🛒 Ajouté au panier : {lbl} @ {c_re:.2f}"))
            if mise > 0:
                ab2.button(f"📥 Valider ({mise:.2f} €)", key=f"sv_{eq1}_{eq2}_{idx}", type="primary", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_val, f"✅ Pari validé : {lbl} @ {c_re:.2f} ({mise:.2f} €)"))
            else:
                ab2.button("🛑 Abstention (0 €)", key=f"sv_blk_{eq1}_{eq2}_{idx}", disabled=True, use_container_width=True)
    if not found:
        st.warning("🛡️ **Aucun Value Bet détecté** *(validation directe IA bloquée — ajout au panier autorisé pour suivre les cotes ou combiner)*.")
        best_l, _, best_re = max(cands, key=lambda x: x[2] / x[1])
        e_wait = {"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": res.get("code", code_fd), "Moteur": res.get("moteur", "🤖 IA"), "Match": f"{eq1} vs {eq2}", "Pronostic": best_l, "Cote": round(float(best_re), 2), "Cote_init": round(float(best_re), 2), "Cotes3": [round(float(c1_b), 2), round(float(cn_b), 2), round(float(c2_b), 2)], "Mise (€)": 0.0, "Statut": "🛒 Panier"}
        st.button(f"🛒 Ajouter au panier IA ({best_l} @{best_re:.2f})", key=f"br_ia_w_{eq1}_{eq2}", use_container_width=True, on_click=_do_add_bet, args=(db, user, u, e_wait, f"🛒 Ajouté au panier IA : {best_l} @ {best_re:.2f}"))
    manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, res.get("code", code_fd))
    if is_pro: render_refine(df, eq1, eq2, c1_b, cn_b, c2_b, dnb, v4c, res)
    gs = sorted([((math.exp(-l1)*(l1**g1)/math.factorial(g1))*(math.exp(-l2)*(l2**g2)/math.factorial(g2))*100.0, f"{g1}-{g2}") for g1 in range(5) for g2 in range(5)], reverse=True)
    top_p, top_s = next(iter(gs))
    with st.expander(f"🎯 Score Exact : {top_s} ({top_p:.1f}%) • Buts : {l1:.2f} - {l2:.2f}", expanded=True):
        for prob, sc in gs[:3]: st.write(f"• **{sc}** : **{prob:.1f}%** *(Mise : {round(min(cap*0.025, cap*r_pct/250.0)*dd_m, 2):.2f} €)*")
        st.caption(f"🛡️ Risque max : **{r_pct:.1f} %** *(réglable dans 📜 Bankroll)*")
    

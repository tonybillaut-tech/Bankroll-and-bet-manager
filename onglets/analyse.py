import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import math
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, fetch_matches, get_cap, get_v4_params
from ana_core import pick_opt, eval_match, add_combo, refine_top3

def render_analyse(*args):
    db = load_db()
    user, is_pro_f, cap_arg = "", False, None
    if isinstance(db, dict):
        vu = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in vu: user = vu[v.strip().lower()]; break
    for a in args:
        if a is True or (isinstance(a, dict) and a.get("is_pro")): is_pro_f = True
        elif isinstance(a, (int, float)) and not isinstance(a, bool): cap_arg = float(a)
    u = db.get(user, {}) if user else {}
    cap, is_pro, essai = (cap_arg if cap_arg is not None else get_cap(u)), bool(is_pro_f or u.get("is_pro", False)), int(u.get("essai", 0))

    st.subheader("⚽ Analyse Prédictive & Value Bets")
    cdf = st.session_state.get("custom_df")
    ligue = pick_opt("🏟️ Compétition", (["📂 Ligue Perso (CSV)"] if isinstance(cdf, pd.DataFrame) and len(cdf) >= 10 else []) + list(CHAMPIONNATS.keys()), "a_lig")
    if ligue.startswith("📂"): df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), ""
    else:
        fd = CHAMPIONNATS.get(ligue)
        code_fd = next(iter(fd)) if isinstance(fd, (tuple, list)) else str(fd)
        v4c = get_v4_params(db, fd)
        with st.spinner("Chargement des matchs..."): df, err = fetch_matches(fd)
        if df.empty: st.error(f"⚠️ Flux indisponible ({err})."); return
        st.caption(f"✅ **{len(df)} matchs**{' • 🦖 Darwin' if v4c.get('darwin_genes') else ''}{' • ⚛️ Quant' if v4c.get('quant_params') else ''}{' • 👑 Apex' if v4c.get('apex_params') else ''}")

    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))
    lv7, lv6 = ("👑 V7 Apex" if is_pro else "🔒 👑 V7 Apex (VIP)"), ("⚛️ V6 Quant" if is_pro else "🔒 ⚛️ V6 Quant (VIP)")
    moteurs = [lv7, lv6, "🦖 V5 Darwin", "🤖 V4 Méta-IA", "🧬 V3 Dixon-Coles", "⚡ V2 Classique"]
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"), (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4 Méta-IA")]
    if is_pro: cb.extend([(float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, lv6), (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, lv7)])
    _, best_m = max(cb)
    if st.session_state.get("_ana_last_lig") != ligue or st.session_state.get("ana_moteur") not in moteurs:
        st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = ligue, best_m
    algo = st.radio(f"Moteur (🏆 Leader sur cette ligue : {best_m})", moteurs, key="ana_moteur", horizontal=True)

    legs = st.session_state.get("combo_legs", [])
    if legs:
        with st.expander(f"🎫 Ticket Combiné IA ({len(legs)}/4 sélections)", expanded=True):
            c_tot, p_tot = 1.0, 1.0
            for lg in legs: c_tot *= lg["cote"]; p_tot *= lg["prob"]; st.write(f"• **{lg['match']}** — `{lg['lbl']}` @ **{lg['cote']:.2f}**")
            c_tot, p_pct = round(c_tot, 2), round(p_tot * 100.0, 1)
            ed_c = round(((c_tot * p_tot) - 1.0) * 100.0, 1)
            m_cb = round(min(cap * 0.015, ((cap * 0.02) * (c_tot / 3.0)) / max(0.2, c_tot - 1.0)), 2)
            st.caption(f"Cote totale : **{c_tot:.2f}** • Proba IA : **{p_pct}%** • Edge : **{ed_c:+.1f}%** • Micro-mise Kelly : **{m_cb:.2f} €**")
            cb1, cb2 = st.columns(2)
            if cb1.button("🗑️ Vider", key="cb_clr", use_container_width=True): st.session_state["combo_legs"] = []; st.rerun()
            if len(legs) >= 2 and cb2.button(f"📥 Enregistrer ({m_cb:.2f} €)", key="cb_save", type="primary", use_container_width=True):
                u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": next(iter(legs)).get("code", code_fd), "Moteur": "🎫 Combiné", "Match": " + ".join(x["match"] for x in legs), "Pronostic": " | ".join(x["lbl"] for x in legs), "Cote": c_tot, "Mise (€)": m_cb, "Statut": "⏳ En cours"})
                db[user] = u; save_db(db); st.session_state["combo_legs"] = []; st.toast("✅ Ticket Combiné enregistré !"); st.rerun()

    eq1 = pick_opt("🏠 Domicile", eqs, "a_eq1", 0)
    eq2 = pick_opt("✈️ Extérieur", eqs, "a_eq2", 1)
    if eq1 == eq2: st.warning("Choisis deux équipes différentes."); return
    k1, kn, k2 = st.columns(3)
    c1_b = k1.number_input("Cote 1", 1.01, 50.0, value=None, placeholder="Ex: 2.10", step=0.05)
    cn_b = kn.number_input("Cote N", 1.01, 50.0, value=None, placeholder="Ex: 3.30", step=0.05)
    c2_b = k2.number_input("Cote 2", 1.01, 50.0, value=None, placeholder="Ex: 3.40", step=0.05)
    dnb, r_pct = st.toggle("🔄 Remboursé si Nul (DNB)", False), st.slider("🛡️ Risque max (%)", 1.0, 10.0, 5.0, step=0.5)

    if st.button("🚀 Lancer l'analyse & détecter les Value Bets", type="primary", use_container_width=True):
        if c1_b is None or cn_b is None or c2_b is None: st.warning("⚠️ Saisis les **3 cotes (1, N et 2)** avant de lancer l'analyse."); return
        if ("V6" in algo or "V7" in algo) and not is_pro: st.warning("🔒 Réservé aux abonnés **VIP Pro** !"); return
        if not is_pro and essai >= 10: st.error("🔒 **Tes 10 analyses gratuites sont épuisées.** Passe en **VIP Pro** !"); return
        if not is_pro and user: u["essai"] = essai + 1; db[user] = u; save_db(db)
        t1, tn, t2, l1, l2, q_info = eval_match(algo, df, eq1, eq2, c1_b, cn_b, c2_b, dg, qc, ac, v4c)
        st.session_state["last_ana"] = {"eq1": eq1, "eq2": eq2, "code": code_fd, "moteur": " ".join(algo.split()[:2]), "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2, "c1": c1_b, "cn": cn_b, "c2": c2_b, "dnb": dnb, "r": r_pct, "q_info": q_info, "sc": True, "ref": None}

    res = st.session_state.get("last_ana")
    if isinstance(res, dict) and res.get("eq1") == eq1 and res.get("eq2") == eq2:
        t1, tn, t2, l1, l2, c1_b, cn_b, c2_b, dnb, r_pct = res["t1"], res["tn"], res["t2"], res["l1"], res["l2"], res["c1"], res["cn"], res["c2"], res["dnb"], res["r"]
        st.markdown('<div id="res-a"></div>', unsafe_allow_html=True)
        if res.get("q_info"): st.caption(res["q_info"])
        m1, mn, m2 = st.columns(3)
        m1.metric(f"🏠 {eq1}", f"{t1:.1f}%", f"Juste : {100/max(1.0, t1):.2f}")
        mn.metric("🤝 Nul", f"{tn:.1f}%", f"Juste : {100/max(1.0, tn):.2f}")
        m2.metric(f"✈️ {eq2}", f"{t2:.1f}%", f"Juste : {100/max(1.0, t2):.2f}")
        tot = max(1.0, t1 + tn + t2)
        cands = [(f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1_b*(cn_b-1)/cn_b), (f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2_b*(cn_b-1)/cn_b)] if dnb else [(f"Victoire {eq1} (1)", tot/max(1.0, t1), c1_b), (f"Match Nul (N)", tot/max(1.0, tn), cn_b), (f"Victoire {eq2} (2)", tot/max(1.0, t2), c2_b)]
        found = False
        for lbl, c_th, c_re in cands:
            edge = ((c_re / c_th) - 1.0) * 100.0
            if edge >= 8.0 and c_re >= 1.50:
                found = True
                mise = round(min(cap, ((cap * r_pct / 100.0) * (c_re / 2.0)) / max(0.1, c_re - 1.0)), 2)
                st.success(f"💎 **VALUE BET : {lbl}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Mise : **{mise:.2f} €**")
                ab1, ab2 = st.columns(2)
                if ab1.button("➕ Combiné", key=f"cb_m_{eq1}_{eq2}_{lbl}", use_container_width=True): add_combo(f"{eq1} vs {eq2}", lbl, c_re, 1.0 / max(1.01, c_th), res.get("code", "")); st.rerun()
                if ab2.button(f"📥 Enregistrer ({mise:.2f} €)", key=f"sv_{eq1}_{eq2}_{lbl}", use_container_width=True):
                    u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Mise (€)": mise, "Statut": "⏳ En cours"})
                    db[user] = u; save_db(db); st.toast("✅ Pari ajouté !"); st.rerun()
        if not found: st.warning("🛡️ **Aucun Value Bet détecté sur ces cotes.**")

        if is_pro and st.button("🔬 Affiner l'analyse (Top 3 IA de la ligue)", key="btn_ref_t3", use_container_width=True):
            res["ref"] = refine_top3(df, eq1, eq2, c1_b, cn_b, c2_b, dnb, v4c)
            st.rerun()
        if res.get("ref"):
            with st.expander("🔬 Consensus du Top 3 IA sur cette ligue", expanded=True):
                votes = {}
                for it in res["ref"]:
                    v_txt = f"💎 **{it['vb']}** *(+{it['vb']}%)*" if it["vb"] else "🛡️ Abstention"
                    st.write(f"• **{it['mot']}** *(ROI ligue {it['roi']:+.1f}%)* : {it['p1']}% / {it['pn']}% / {it['p2']}% → {v_txt}")
                    if it["vb"]: votes[it["vb"]] = votes.get(it["vb"], 0) + 1
                if votes:
                    top_lbl, nb_v = max(votes.items(), key=lambda x: x)
                    coef = 1.0 if nb_v == 3 else (0.75 if nb_v == 2 else 0.5)
                    badge = "🔥 Convergence Totale (3/3)" if nb_v == 3 else ("✅ Majorité IA (2/3)" if nb_v == 2 else "⚠️ Signal Isolé (1/3)")
                    st.info(f"**{badge}** sur **{top_lbl}** → Coefficient de confiance Kelly conseillé : **{int(coef*100)}%**")
                else: st.warning("🛡️ **Les 3 meilleures IA s'abstiennent toutes sur ce match.**")

        gs = sorted([((math.exp(-l1)*(l1**g1)/math.factorial(g1))*(math.exp(-l2)*(l2**g2)/math.factorial(g2))*100.0, f"{g1}-{g2}") for g1 in range(5) for g2 in range(5)], reverse=True)
        top_p, top_s = next(iter(gs))
        with st.expander(f"🎯 Score Exact : {top_s} ({top_p:.1f}%) • Buts : {l1:.2f} - {l2:.2f}", expanded=True):
    

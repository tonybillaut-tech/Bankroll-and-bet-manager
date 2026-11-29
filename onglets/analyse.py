import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import math
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, fetch_matches, get_cap, calc_v2, calc_v3_dixon_coles, calc_v4_meta, calc_v5_darwin, get_v4_params
from quant import predict_v6_quant
from apex import predict_v7_apex

def _pick(titre, opts, key, idx=0):
    if key not in st.session_state or st.session_state[key] not in opts:
        st.session_state[key] = opts[min(idx, len(opts) - 1)]
    st.caption(titre)
    with st.popover(f"{st.session_state[key]} ▾", use_container_width=True):
        for i, op in enumerate(opts):
            if st.button(op, key=f"b_{key}_{i}", type="primary" if st.session_state[key] == op else "secondary", use_container_width=True):
                st.session_state[key] = op
                st.rerun()
    return st.session_state[key]

def _eval(algo, df, eq1, eq2, c1, cn, c2, dg, qc, ac, v4c):
    if "V7" in algo:
        ax = predict_v7_apex(df, eq1, eq2, darwin_genes=dg, quant_params=qc, apex_params=ac)
        if ax:
            wd = int(round(ax["w_d"] * 100))
            cs = int(round(ax["consensus"] * 100))
            return ax["p1"]*100.0, ax["pn"]*100.0, ax["p2"]*100.0, ax["lam_h"], ax["lam_a"], f"👑 Apex • Fusion : {wd}% 🦖 / {100-wd}% ⚛️ • Consensus : {cs}%"
    elif "V6" in algo:
        qr = predict_v6_quant(df, eq1, eq2, c1=c1, cn=cn, c2=c2, cloud_params=qc)
        if qr:
            rd = qr.get("rest_days")
            inf = f"⚛️ Quant • Repos : {eq1} ({rd}j) vs {eq2} ({rd}j)" if rd and all(rd) else ""
            return qr["p1"]*100.0, qr["pn"]*100.0, qr["p2"]*100.0, qr["lam_h"], qr["lam_a"], inf
    if "V4" in algo:
        return (*calc_v4_meta(df, eq1, eq2, C_val=v4c.get("C", 0.5), alpha=v4c.get("alpha", 0.8)), "")
    if "V3" in algo:
        return (*calc_v3_dixon_coles(df, eq1, eq2), "")
    if "V2" in algo:
        return (*calc_v2(df, eq1, eq2), "")
    return (*calc_v5_darwin(df, eq1, eq2, cloud_genome=dg), "")

def _add_combo(match_s, lbl_s, cote_s, prob_s, code_s):
    legs = st.session_state.setdefault("combo_legs", [])
    legs[:] = [x for x in legs if x["match"] != match_s]
    if len(legs) < 4:
        legs.append({"match": match_s, "lbl": lbl_s, "cote": round(float(cote_s), 2), "prob": float(prob_s), "code": code_s})
        st.toast(f"🎫 Ajouté au Combiné ({len(legs)}/4)")
            def render_analyse(*args):
    db = load_db()
    user, is_pro_f, cap_arg = "", False, None
    if isinstance(db, dict):
        vu = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in vu:
                user = vu[v.strip().lower()]
                break
    for a in args:
        if a is True or (isinstance(a, dict) and a.get("is_pro")):
            is_pro_f = True
        elif isinstance(a, (int, float)) and not isinstance(a, bool):
            cap_arg = float(a)
    u = db.get(user, {}) if user else {}
    cap = cap_arg if cap_arg is not None else get_cap(u)
    is_pro = bool(is_pro_f or u.get("is_pro", False))
    essai = int(u.get("essai", 0))

    st.subheader("⚽ Analyse Prédictive & Value Bets")
    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 10
    ligue = _pick("🏟️ Compétition", (["📂 Ligue Perso (CSV)"] if has_c else []) + list(CHAMPIONNATS.keys()), "a_lig")
    if ligue.startswith("📂"):
        df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), ""
    else:
        fd = CHAMPIONNATS.get(ligue)
        code_fd = next(iter(fd)) if isinstance(fd, (tuple, list)) else str(fd)
        v4c = get_v4_params(db, fd)
        with st.spinner("Chargement des matchs..."):
            df, err = fetch_matches(fd)
        if df.empty:
            st.error(f"⚠️ Flux indisponible ({err}).")
            return
        st.caption(f"✅ **{len(df)} matchs**{' • 🦖 Darwin' if v4c.get('darwin_genes') else ''}{' • ⚛️ Quant' if v4c.get('quant_params') else ''}{' • 👑 Apex' if v4c.get('apex_params') else ''}")

    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))
    lv7 = "👑 V7 Apex" if is_pro else "🔒 👑 V7 Apex (VIP)"
    lv6 = "⚛️ V6 Quant" if is_pro else "🔒 ⚛️ V6 Quant (VIP)"
    moteurs = [lv7, lv6, "🦖 V5 Darwin", "🤖 V4 Méta-IA", "🧬 V3 Dixon-Coles", "⚡ V2 Classique"]
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"), (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4 Méta-IA")]
    if is_pro:
        cb.extend([(float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, lv6), (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, lv7)])
    _, best_m = max(cb)
    if st.session_state.get("_ana_last_lig") != ligue or st.session_state.get("ana_moteur") not in moteurs:
        st.session_state["_ana_last_lig"] = ligue
        st.session_state["ana_moteur"] = best_m
    algo = st.radio(f"Moteur (🏆 Leader sur cette ligue : {best_m})", moteurs, key="ana_moteur", horizontal=True)

    legs = st.session_state.get("combo_legs", [])
    if legs:
        with st.expander(f"🎫 Ticket Combiné IA ({len(legs)}/4 sélections)", expanded=True):
            c_tot, p_tot = 1.0, 1.0
            for lg in legs:
                c_tot *= lg["cote"]
                p_tot *= lg["prob"]
                st.write(f"• **{lg['match']}** — `{lg['lbl']}` @ **{lg['cote']:.2f}**")
            c_tot = round(c_tot, 2)
            p_pct = round(p_tot * 100.0, 1)
            ed_c = round(((c_tot * p_tot) - 1.0) * 100.0, 1)
            m_cb = round(min(cap * 0.015, ((cap * 0.02) * (c_tot / 3.0)) / max(0.2, c_tot - 1.0)), 2)
            st.caption(f"Cote totale : **{c_tot:.2f}** • Proba IA : **{p_pct}%** • Edge : **{ed_c:+.1f}%** • Micro-mise Kelly : **{m_cb:.2f} €**")
            cb1, cb2 = st.columns(2)
            if cb1.button("🗑️ Vider le ticket", key="cb_clr", use_container_width=True):
                st.session_state["combo_legs"] = []
                st.rerun()
            if len(legs) >= 2 and cb2.button(f"📥 Enregistrer ({m_cb:.2f} €)", key="cb_save", type="primary", use_container_width=True):
                m_str = " + ".join(x["match"] for x in legs)
                p_str = " | ".join(x["lbl"] for x in legs)
                c_f = next(iter(legs)).get("code", code_fd)
                u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": c_f, "Moteur": "🎫 Combiné", "Match": m_str, "Pronostic": p_str, "Cote": c_tot, "Mise (€)": m_cb, "Statut": "⏳ En cours"})
                db[user] = u
                save_db(db)
                st.session_state["combo_legs"] = []
                st.toast("✅ Ticket Combiné enregistré !")
                st.rerun()

    eq1 = _pick("🏠 Domicile", eqs, "a_eq1", 0)
    eq2 = _pick("✈️ Extérieur", eqs, "a_eq2", 1)
    if eq1 == eq2:
        st.warning("Choisis deux équipes différentes.")
        return
    k1, kn, k2 = st.columns(3)
    c1_b = k1.number_input("Cote 1", 1.01, 50.0, value=None, placeholder="Ex: 2.10", step=0.05)
    cn_b = kn.number_input("Cote N", 1.01, 50.0, value=None, placeholder="Ex: 3.30", step=0.05)
    c2_b = k2.number_input("Cote 2", 1.01, 50.0, value=None, placeholder="Ex: 3.40", step=0.05)
    dnb = st.toggle("🔄 Remboursé si Nul (DNB)", False)
    r_pct = st.slider("🛡️ Risque max (%)", 1.0, 10.0, 5.0, step=0.5)

    if st.button("🚀 Lancer l'analyse & détecter les Value Bets", type="primary", use_container_width=True):
        if c1_b is None or cn_b is None or c2_b is None:
            st.warning("⚠️ Saisis les **3 cotes (1, N et 2)** avant de lancer l'analyse.")
            return
        if ("V6" in algo or "V7" in algo) and not is_pro:
            st.warning("🔒 Réservé aux abonnés **VIP Pro** !")
            return
        if not is_pro and essai >= 10:
            st.error("🔒 **Tes 10 analyses gratuites sont épuisées.** Passe en **VIP Pro** !")
            return
        if not is_pro and user:
            u["essai"] = essai + 1
            db[user] = u
            save_db(db)
        t1, tn, t2, l1, l2, q_info = _eval(algo, df, eq1, eq2, c1_b, cn_b, c2_b, dg, qc, ac, v4c)
        st.session_state["last_ana"] = {"eq1": eq1, "eq2": eq2, "code": code_fd, "moteur": " ".join(algo.split()[:2]), "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2, "c1": c1_b, "cn": cn_b, "c2": c2_b, "dnb": dnb, "r": r_pct, "q_info": q_info, "sc": True}

    res = st.session_state.get("last_ana")
    if isinstance(res, dict) and res.get("eq1") == eq1 and res.get("eq2") == eq2:
        t1, tn, t2, l1, l2, c1_b, cn_b, c2_b, dnb, r_pct = res["t1"], res["tn"], res["t2"], res["l1"], res["l2"], res["c1"], res["cn"], res["c2"], res["dnb"], res["r"]
        st.markdown('<div id="res-a"></div>', unsafe_allow_html=True)
        if res.get("q_info"):
            st.caption(res["q_info"])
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
                if ab1.button("➕ Ajouter au Combiné", key=f"cb_m_{eq1}_{eq2}_{lbl}", use_container_width=True):
                    _add_combo(f"{eq1} vs {eq2}", lbl, c_re, 1.0 / max(1.01, c_th), res.get("code", ""))
                    st.rerun()
                if ab2.button(f"📥 Enregistrer ({mise:.2f} €)", key=f"sv_{eq1}_{eq2}_{lbl}", use_container_width=True):
                    u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Mise (€)": mise, "Statut": "⏳ En cours"})
                    db[user] = u
                    save_db(db)
                    st.toast("✅ Pari ajouté !")
                    st.rerun()
        if not found:
            st.warning("🛡️ **Aucun Value Bet détecté sur ces cotes.**")
        gs = sorted([((math.exp(-l1)*(l1**g1)/math.factorial(g1))*(math.exp(-l2)*(l2**g2)/math.factorial(g2))*100.0, f"{g1}-{g2}") for g1 in range(5) for g2 in range(5)], reverse=True)
        top_p, top_s = next(iter(gs))
        with st.expander(f"🎯 Score Exact : {top_s} ({top_p:.1f}%) • Buts : {l1:.2f} - {l2:.2f}", expanded=True):
            for prob, sc in gs[:3]:
                st.write(f"• **{sc}** : **{prob:.1f}%** *(Mise max : {round(min(cap*0.025, cap*r_pct/250.0), 2):.2f} €)*")
        if res.get("sc"):
            res["sc"] = False
            components.html("<script>const e=window.parent.document.getElementById('res-a');if(e)e.scrollIntoView({behavior:'smooth'});</script>", height=0)
        

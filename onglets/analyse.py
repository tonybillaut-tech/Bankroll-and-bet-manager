import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import math
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, fetch_matches, get_cap, get_v4_params
from ana_core import pick_opt, eval_match, add_combo
from ana_refine import render_refine

_TIER = {"FL1": 1, "PL": 1, "PD": 1, "SA": 1, "BL1": 1, "PPL": 1, "DED": 1, "BJL": 1, "TSL": 1, "SPL": 1, "GSL": 1, "BSA": 1, "CL": 1, "FL2": 2, "ELC": 2, "SD": 2, "SB": 2, "BL2": 2, "EL1": 3}

def _dd_factor(u: dict) -> tuple[float, int]:
    dd_on = bool(st.session_state.get("anti_drawdown", u.get("anti_drawdown", False)))
    streak = 0
    for p in reversed(u.get("paris") or []):
        if not isinstance(p, dict): continue
        st_p = str(p.get("Statut", ""))
        if "❌" in st_p or "Perdu" in st_p: streak += 1
        elif "✅" in st_p or "Gagné" in st_p: break
    return (0.5 if (dd_on and streak >= 3) else 1.0), streak

def _cup_adjust(t1, tn, t2, l1, l2, gap):
    if gap == 0: return t1, tn, t2, l1, l2
    f = 1.20 ** abs(gap)
    l1, l2 = (l1 / f, l2 * f) if gap > 0 else (l1 * f, l2 / f)
    p1 = sum((math.exp(-l1)*(l1**i)/math.factorial(i))*(math.exp(-l2)*(l2**j)/math.factorial(j)) for i in range(6) for j in range(i))
    pn = sum((math.exp(-l1)*(l1**i)/math.factorial(i))*(math.exp(-l2)*(l2**i)/math.factorial(i)) for i in range(6))
    p2 = max(0.01, 1.0 - p1 - pn)
    t1, tn, t2 = round((t1*0.45 + p1*55.0), 1), round((tn*0.45 + pn*55.0), 1), round((t2*0.45 + p2*55.0), 1)
    s = max(1.0, t1 + tn + t2)
    return round(t1*100/s, 1), round(tn*100/s, 1), round(t2*100/s, 1), round(l1, 2), round(l2, 2)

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
    dd_mult, dd_streak = _dd_factor(u)

    st.subheader("⚽ Analyse Prédictive & Value Bets")
    if dd_mult < 1.0: st.warning(f"🛡️ **Bouclier Anti-Drawdown actif ({dd_streak} pertes)** : mises à **50 %**.")

    cup_mode = st.toggle("🏆 Mode Coupe (2 championnats)", False, key="tgl_cup")
    cdf, all_l, gap = st.session_state.get("custom_df"), list(CHAMPIONNATS.keys()), 0
    if cup_mode:
        lig1, lig2 = pick_opt("🏠 Ligue Domicile", all_l, "a_cup_l1", 0), pick_opt("✈️ Ligue Extérieur", all_l, "a_cup_l2", 0)
        fd1, fd2 = CHAMPIONNATS.get(lig1), CHAMPIONNATS.get(lig2)
        c_fd1, c_fd2 = next(iter(fd1)), next(iter(fd2))
        gap = _TIER.get(c_fd1, 1) - _TIER.get(c_fd2, 1)
        code_fd, v4c = c_fd1, get_v4_params(db, fd1 if gap <= 0 else fd2)
        with st.spinner("Chargement..."):
            df1, e1 = fetch_matches(fd1)
            df2, e2 = (df1, e1) if fd1 == fd2 else fetch_matches(fd2)
        if df1.empty or df2.empty: st.error(f"⚠️ Flux indisponible ({e1 or e2})."); return
        cols_b = ["HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"]
        df = pd.concat([df1[cols_b], df2[cols_b]], ignore_index=True).drop_duplicates()
        eqs1, eqs2 = sorted(set(df1["HomeTeam"]).union(df1["AwayTeam"])), sorted(set(df2["HomeTeam"]).union(df2["AwayTeam"]))
    else:
        ligue = pick_opt("🏟️ Compétition", (["📂 Ligue Perso (CSV)"] if isinstance(cdf, pd.DataFrame) and len(cdf) >= 10 else []) + all_l, "a_lig")
        if ligue.startswith("📂"): df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), ""
        else:
            fd = CHAMPIONNATS.get(ligue)
            code_fd, v4c = next(iter(fd)), get_v4_params(db, fd)
            with st.spinner("Chargement..."): df, err = fetch_matches(fd)
            if df.empty: st.error(f"⚠️ Flux indisponible ({err})."); return
        eqs1 = eqs2 = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))

    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    lv7, lv6 = ("👑 V7 Apex" if is_pro else "🔒 👑 V7 Apex (VIP)"), ("⚛️ V6 Quant" if is_pro else "🔒 ⚛️ V6 Quant (VIP)")
    moteurs = [lv7, lv6, "🦖 V5 Darwin", "🤖 V4 Méta-IA", "🧬 V3 Dixon-Coles", "⚡ V2 Classique"]
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"), (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4 Méta-IA")]
    if is_pro: cb.extend([(float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, lv6), (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, lv7)])
    _, best_m = max(cb)
    cur_sig = f"{cup_mode}:{code_fd}:{gap}"
    if st.session_state.get("_ana_last_lig") != cur_sig or st.session_state.get("ana_moteur") not in moteurs: st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = cur_sig, best_m
    algo = st.radio(f"Moteur (🏆 Leader : {best_m})", moteurs, key="ana_moteur", horizontal=True)

    legs = st.session_state.get("combo_legs", [])
    if legs:
        with st.expander(f"🎫 Ticket Combiné IA ({len(legs)}/4)", expanded=True):
            c_tot, p_tot = 1.0, 1.0
            for lg in legs: c_tot *= lg["cote"]; p_tot *= lg["prob"]; st.write(f"• **{lg['match']}** — `{lg['lbl']}` @ **{lg['cote']:.2f}**")
            c_tot, m_cb = round(c_tot, 2), round(min(cap * 0.015, ((cap * 0.02) * (c_tot / 3.0)) / max(0.2, c_tot - 1.0)) * dd_mult, 2)
            cb1, cb2 = st.columns(2)
            if cb1.button("🗑️ Vider", key="cb_clr", use_container_width=True): st.session_state["combo_legs"] = []; st.rerun()
            if len(legs) >= 2 and cb2.button(f"📥 Enregistrer ({m_cb:.2f} €)", key="cb_save", type="primary", use_container_width=True):
                u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": next(iter(legs)).get("code", code_fd), "Moteur": "🎫 Combiné", "Match": " + ".join(x["match"] for x in legs), "Pronostic": " | ".join(x["lbl"] for x in legs), "Cote": c_tot, "Mise (€)": m_cb, "Statut": "⏳ En cours"})
                db[user] = u; save_db(db); st.session_state["combo_legs"] = []; st.rerun()

    eq1, eq2 = pick_opt("🏠 Domicile", eqs1, "a_eq1", 0), pick_opt("✈️ Extérieur", eqs2, "a_eq2", 1 if eqs1 == eqs2 else 0)
    if eq1 == eq2: st.warning("Choisis deux équipes différentes."); return
    k1, kn, k2 = st.columns(3)
    c1_b, cn_b, c2_b = k1.number_input("Cote 1", 1.01, 50.0, value=None, placeholder="2.10", step=0.05), kn.number_input("Cote N", 1.01, 50.0, value=None, placeholder="3.30", step=0.05), k2.number_input("Cote 2", 1.01, 50.0, value=None, placeholder="3.40", step=0.05)
    dnb, r_pct = st.toggle("🔄 Remboursé si Nul (DNB)", False), st.slider("🛡️ Risque max (%)", 1.0, 10.0, 5.0, step=0.5)

    if st.button("🚀 Lancer l'analyse & détecter les Value Bets", type="primary", use_container_width=True):
        if not (c1_b and cn_b and c2_b): st.warning("⚠️ Saisis les 3 cotes."); return
        if ("V6" in algo or "V7" in algo) and not is_pro: st.warning("🔒 Réservé aux VIP Pro !"); return
        if not is_pro and essai >= 10: st.error("🔒 10 analyses gratuites épuisées."); return
        if not is_pro and user: u["essai"] = essai + 1; db[user] = u; save_db(db)
        t1, tn, t2, l1, l2, q_info = eval_match(algo, df, eq1, eq2, c1_b, cn_b, c2_b, dg, qc, ac, v4c)
        if cup_mode and gap != 0: t1, tn, t2, l1, l2 = _cup_adjust(t1, tn, t2, l1, l2, gap); q_info = f"🏆 Ajustement Coupe (écart D{_TIER.get(c_fd1,1)}/D{_TIER.get(c_fd2,1)})"
        st.session_state["last_ana"] = {"eq1": eq1, "eq2": eq2, "code": "CUP" if cup_mode else code_fd, "moteur": " ".join(algo.split()[:2]), "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2, "c1": c1_b, "cn": cn_b, "c2": c2_b, "dnb": dnb, "r": r_pct, "q_info": q_info}

    res = st.session_state.get("last_ana")
    if isinstance(res, dict) and res.get("eq1") == eq1 and res.get("eq2") == eq2:
        t1, tn, t2, l1, l2, c1_b, cn_b, c2_b, dnb, r_pct = res["t1"], res["tn"], res["t2"], res["l1"], res["l2"], res["c1"], res["cn"], res["c2"], res["dnb"], res["r"]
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
                mise = round(min(cap, ((cap * r_pct / 100.0) * (c_re / 2.0)) / max(0.1, c_re - 1.0)) * dd_mult, 2)
                st.success(f"💎 **VALUE BET : {lbl}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Mise : **{mise:.2f} €**")
                ab1, ab2 = st.columns(2)
                if ab1.button("➕ Combiné", key=f"cb_m_{eq1}_{eq2}_{lbl}", use_container_width=True): add_combo(f"{eq1} vs {eq2}", lbl, c_re, 1.0 / max(1.01, c_th), res.get("code", "")); st.rerun()
    

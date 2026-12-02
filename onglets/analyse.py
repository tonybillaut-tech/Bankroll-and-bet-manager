import streamlit as st
import pandas as pd
import math
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, fetch_matches, get_cap, get_v4_params
from ana_core import pick_opt, eval_match, add_combo, render_combo_box
from ana_refine import render_refine
from ana_cup import render_cup
from ana_combo_man import render_combo_manual
from ana_combo_ia import render_combo_ia

def _dd_factor(u: dict):
    dd_on = bool(st.session_state.get("anti_drawdown", u.get("anti_drawdown", False)))
    st_k = 0
    for p in reversed(u.get("paris") or []):
        if not isinstance(p, dict): continue
        s = str(p.get("Statut", ""))
        if "❌" in s or "Perdu" in s: st_k += 1
        elif "✅" in s or "Gagné" in s: break
    return (0.5 if (dd_on and st_k >= 3) else 1.0), st_k

def _manual_box(db, user, u, cap, eq1, eq2, c1_b, cn_b, c2_b, code_fd):
    with st.expander("👤 Pari humain simple (miser ou brouillon)", expanded=False):
        opts = {f"1 • {eq1} @{c1_b:.2f}": (f"Victoire {eq1} (1)", c1_b), f"N • Nul @{cn_b:.2f}": ("Match Nul (N)", cn_b), f"2 • {eq2} @{c2_b:.2f}": (f"Victoire {eq2} (2)", c2_b)}
        ch = st.selectbox("Choix", list(opts.keys()), key=f"m_ch_{eq1}_{eq2}")
        m_val = st.number_input("Mise (€)", 0.50, max(1.0, float(cap)), min(max(0.50, round(cap * 0.02, 2)), max(0.50, float(cap))), step=0.50, key=f"m_v_{eq1}_{eq2}")
        lbl_m, cote_m = opts[ch]
        b1, b2 = st.columns(2)
        if b1.button("📝 Brouillon", key=f"m_br_{eq1}_{eq2}", use_container_width=True):
            u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": code_fd, "Moteur": "👤 Humain", "Match": f"{eq1} vs {eq2}", "Pronostic": lbl_m, "Cote": round(float(cote_m), 2), "Cote_init": round(float(cote_m), 2), "Mise (€)": round(float(m_val), 2), "Statut": "📝 Brouillon"})
            db[user] = u; save_db(db); st.session_state["flash_msg"] = f"📝 Brouillon : {lbl_m} @ {cote_m:.2f}"; st.rerun()
        if b2.button(f"📥 Valider ({m_val:.2f} €)", key=f"m_ok_{eq1}_{eq2}", use_container_width=True):
            u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": code_fd, "Moteur": "👤 Humain", "Match": f"{eq1} vs {eq2}", "Pronostic": lbl_m, "Cote": round(float(cote_m), 2), "Mise (€)": round(float(m_val), 2), "Statut": "⏳ En cours"})
            db[user] = u; save_db(db); st.session_state["flash_msg"] = f"✅ Pari humain : {lbl_m} @ {cote_m:.2f}"; st.rerun()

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
    r_pct = float(st.session_state.get("risque_max", u.get("risque_max") or 5.0))
    dd_m, dd_s = _dd_factor(u)

    st.subheader("⚽ Analyse Prédictive & Value Bets")
    if dd_m < 1.0: st.warning(f"🛡️ **Bouclier Anti-Drawdown ({dd_s} pertes)** : mises à **50 %**.")

    t_ia, t_man = st.columns(2)
    if t_ia.toggle("🤖 Combiné IA", False, key="tgl_iacombo"): render_combo_ia(db, user, u, cap, dd_m); return
    if t_man.toggle("👤 Combiné Manuel", False, key="tgl_mcombo"): render_combo_manual(db, user, u, cap); return

    render_combo_box(db, user, u, cap, dd_m)
    if st.toggle("🏆 Mode Coupe (2 championnats / divisions)", False, key="tgl_cup"): render_cup(db, user, u, cap, is_pro, essai, dd_m); return

    cdf = st.session_state.get("custom_df")
    ligue = pick_opt("🏟️ Compétition", (["📂 Ligue Perso (CSV)"] if isinstance(cdf, pd.DataFrame) and len(cdf) >= 10 else []) + list(CHAMPIONNATS.keys()), "a_lig")
    if ligue.startswith("📂"): df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), ""
    else:
        fd = CHAMPIONNATS.get(ligue)
        code_fd, v4c = next(iter(fd)), get_v4_params(db, fd)
        with st.spinner("Chargement..."): df, err = fetch_matches(fd)
        if df.empty: st.error(f"⚠️ Flux indisponible ({err})."); return
        st.caption(f"✅ **{len(df)} matchs**{' • 🦖 Darwin' if v4c.get('darwin_genes') else ''}{' • ⚛️ Quant' if v4c.get('quant_params') else ''}{' • 👑 Apex' if v4c.get('apex_params') else ''}")

    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))
    lv7, lv6 = ("👑 V7 Apex" if is_pro else "🔒 👑 V7 Apex (VIP)"), ("⚛️ V6 Quant" if is_pro else "🔒 ⚛️ V6 Quant (VIP)")
    moteurs = [lv7, lv6, "🦖 V5 Darwin", "🤖 V4 Méta-IA", "🧬 V3 Dixon-Coles", "⚡ V2 Classique"]
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"), (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4 Méta-IA")]
    if is_pro: cb.extend([(float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, lv6), (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, lv7)])
    _, best_m = max(cb)
    if st.session_state.get("_ana_last_lig") != ligue or st.session_state.get("ana_moteur") not in moteurs: st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = ligue, best_m
    algo = st.radio(f"Moteur (🏆 Leader : {best_m})", moteurs, key="ana_moteur", horizontal=True)

    eq1, eq2 = pick_opt("🏠 Domicile", eqs, "a_eq1", 0), pick_opt("✈️ Extérieur", eqs, "a_eq2", 1)
    if eq1 == eq2: st.warning("Choisis deux équipes différentes."); return
    k1, kn, k2 = st.columns(3)
    c1_b, cn_b, c2_b = k1.number_input("Cote 1", 1.01, 50.0, value=None, placeholder="2.10", step=0.05), kn.number_input("Cote N", 1.01, 50.0, value=None, placeholder="3.30", step=0.05), k2.number_input("Cote 2", 1.01, 50.0, value=None, placeholder="3.40", step=0.05)
    dnb = st.toggle("🔄 Remboursé si Nul (DNB)", False)

    if st.button("🚀 Lancer l'analyse & détecter les Value Bets", type="primary", use_container_width=True):
        if not (c1_b and cn_b and c2_b): st.warning("⚠️ Saisis les 3 cotes."); return
        if ("V6" in algo or "V7" in algo) and not is_pro: st.warning("🔒 Réservé aux VIP Pro !"); return
        if not is_pro and essai >= 10: st.error("🔒 10 analyses gratuites épuisées."); return
        if not is_pro and user: u["essai"] = essai + 1; db[user] = u; save_db(db)
        t1, tn, t2, l1, l2, q_info = eval_match(algo, df, eq1, eq2, c1_b, cn_b, c2_b, dg, qc, ac, v4c)
        st.session_state["last_ana"] = {"eq1": eq1, "eq2": eq2, "code": code_fd, "moteur": " ".join(algo.split()[:2]), "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2, "c1": c1_b, "cn": cn_b, "c2": c2_b, "dnb": dnb, "q_info": q_info}

    res = st.session_state.get("last_ana")
    if isinstance(res, dict) and res.get("eq1") == eq1 and res.get("eq2") == eq2:
        t1, tn, t2, l1, l2, c1_b, cn_b, c2_b, dnb = res["t1"], res["tn"], res["t2"], res["l1"], res["l2"], res["c1"], res["cn"], res["c2"], res["dnb"]
        if res.get("q_info"): st.caption(res["q_info"])
        m1, mn, m2 = st.columns(3)
        m1.metric(f"🏠 {eq1}", f"{t1:.1f}%", f"Juste {100/max(1.0, t1):.2f}")
        mn.metric("🤝 Nul", f"{tn:.1f}%", f"Juste {100/max(1.0, tn):.2f}")
        m2.metric(f"✈️ {eq2}", f"{t2:.1f}%", f"Juste {100/max(1.0, t2):.2f}")
        tot = max(1.0, t1 + tn + t2)
        cands = [(f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1_b*(cn_b-1)/cn_b), (f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2_b*(cn_b-1)/cn_b)] if dnb else [(f"Victoire {eq1} (1)", tot/max(1.0, t1), c1_b), ("Match Nul (N)", tot/max(1.0, tn), cn_b), (f"Victoire {eq2} (2)", tot/max(1.0, t2), c2_b)]
        found = False
        for lbl, c_th, c_re in cands:
            edge = ((c_re / c_th) - 1.0) * 100.0
            if edge >= 8.0 and c_re >= 1.50:
                found = True
                mise = round(min(cap, ((cap * r_pct / 100.0) * (c_re / 2.0)) / max(0.1, c_re - 1.0)) * dd_m, 2)
                st.success(f"💎 **VALUE BET : {lbl}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Mise : **{mise:.2f} €**")
                ab1, ab2, ab3 = st.columns(3)
                if ab1.button("➕ Combiné", key=f"cb_{lbl}", use_container_width=True): add_combo(f"{eq1} vs {eq2}", lbl, c_re, 1.0 / max(1.01, c_th), res.get("code", ""), "🤖 IA"); st.rerun()
                if ab2.button("📝 Brouillon", key=f"br_{lbl}", use_container_width=True):
                    u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Mise (€)": mise, "Statut": "📝 Brouillon"})
                    db[user] = u; save_db(db); st.session_state["flash_msg"] = f"📝 Brouillon : {lbl} @ {c_re:.2f}"; st.rerun()
                if ab3.button(f"📥 ({mise:.2f} €)", key=f"sv_{lbl}", type="primary", use_container_width=True):
                    u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": res.get("code", ""), "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Mise (€)": mise, "Statut": "⏳ En cours"})
                    db[user] = u; save_db(db); st.session_state["flash_msg"] = f"✅ Pari : {lbl} @ {c_re:.2f} ({mise:.2f} €)"; st.rerun()
              

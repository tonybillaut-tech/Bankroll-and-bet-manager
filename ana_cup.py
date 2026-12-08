import streamlit as st
import pandas as pd
import math
from datetime import datetime
from database import save_db
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params
from ana_core import pick_opt, eval_match, add_combo
from ana_refine import render_refine
from ocr_cotes import match_teams_in_league

_TIER = {"FL1": 1, "PL": 1, "PD": 1, "SA": 1, "BL1": 1, "PPL": 1, "DED": 1, "BJL": 1, "TSL": 1, "SPL": 1, "GSL": 1, "BSA": 1, "CL": 1, "FL2": 2, "ELC": 2, "SD": 2, "SB": 2, "BL2": 2, "EL1": 3}

def _cup_adj(t1, tn, t2, l1, l2, gap):
    if gap == 0: return t1, tn, t2, l1, l2
    f = 1.20 ** abs(gap)
    l1, l2 = (l1 / f, l2 * f) if gap > 0 else (l1 * f, l2 / f)
    p1 = sum((math.exp(-l1)*(l1**i)/math.factorial(i))*(math.exp(-l2)*(l2**j)/math.factorial(j)) for i in range(6) for j in range(i))
    pn = sum((math.exp(-l1)*(l1**i)/math.factorial(i))*(math.exp(-l2)*(l2**i)/math.factorial(i)) for i in range(6))
    p2 = max(0.01, 1.0 - p1 - pn)
    t1, tn, t2 = t1*0.45 + p1*55.0, tn*0.45 + pn*55.0, t2*0.45 + p2*55.0
    s = max(1.0, t1 + tn + t2)
    return round(t1*100/s, 1), round(tn*100/s, 1), round(t2*100/s, 1), round(l1, 2), round(l2, 2)

def render_cup(db, user, u, cap, is_pro, essai, dd_m):
    r_pct = float(st.session_state.get("risque_max", u.get("risque_max") or 5.0))
    all_l = list(CHAMPIONNATS.keys())
    l1_n, l2_n = pick_opt("🏠 Ligue Domicile", all_l, "a_cup_l1", 0), pick_opt("✈️ Ligue Extérieur", all_l, "a_cup_l2", 0)
    fd1, fd2 = CHAMPIONNATS.get(l1_n), CHAMPIONNATS.get(l2_n)
    c1_f, c2_f = next(iter(fd1)), next(iter(fd2))
    gap = _TIER.get(c1_f, 1) - _TIER.get(c2_f, 1)
    v4c = get_v4_params(db, fd1 if gap <= 0 else fd2)
    with st.spinner("Chargement des deux ligues..."):
        df1, e1 = fetch_matches(fd1)
        df2, e2 = (df1, e1) if fd1 == fd2 else fetch_matches(fd2)
    if df1.empty or df2.empty: st.error(f"⚠️ Flux indisponible ({e1 or e2})."); return
    cb_c = ["HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"]
    df = pd.concat([df1[cb_c], df2[cb_c]], ignore_index=True).drop_duplicates()
    eqs1, eqs2 = sorted(set(df1["HomeTeam"]).union(df1["AwayTeam"])), sorted(set(df2["HomeTeam"]).union(df2["AwayTeam"]))

    # --- INJECTION AUTO OCR DES ÉQUIPES EN MODE COUPE ---
    ocr_t = st.session_state.pop("_ocr_teams_cup", None) or st.session_state.get("_ocr_teams")
    if ocr_t:
        h_raw, a_raw, _ = ocr_t
        m1, _ = match_teams_in_league(h_raw, "", eqs1)
        _, m2 = match_teams_in_league("", a_raw, eqs2)
        if m1: st.session_state["a_cup_e1"] = m1
        if m2: st.session_state["a_cup_e2"] = m2
        st.session_state.pop("_ocr_teams", None)

    if gap != 0: st.info(f"⚖️ **Écart hiérarchique (D{_TIER.get(c1_f,1)} vs D{_TIER.get(c2_f,1)})** : ajustement de niveau actif.")

    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    lv7, lv6 = ("👑 V7 Apex" if is_pro else "🔒 👑 V7 Apex (VIP)"), ("⚛️ V6 Quant" if is_pro else "🔒 ⚛️ V6 Quant (VIP)")
    moteurs = [lv7, lv6, "🦖 V5 Darwin", "🤖 V4 Méta-IA", "🧬 V3 Dixon-Coles", "⚡ V2 Classique"]
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"), (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4 Méta-IA")]
    if is_pro: cb.extend([(float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, lv6), (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, lv7)])
    _, best_m = max(cb)
    sig = f"cup:{c1_f}:{c2_f}"
    if st.session_state.get("_ana_last_lig") != sig or st.session_state.get("ana_moteur") not in moteurs: st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = sig, best_m
    algo = st.radio(f"Moteur (🏆 Leader : {best_m})", moteurs, key="ana_moteur", horizontal=True)

    eq1, eq2 = pick_opt("🏠 Domicile", eqs1, "a_cup_e1", 0), pick_opt("✈️ Extérieur", eqs2, "a_cup_e2", 1 if eqs1 == eqs2 else 0)
    if eq1 == eq2: st.warning("Choisis deux équipes différentes."); return

    # --- INJECTION AUTO OCR DES COTES EN MODE COUPE ---
    keep_c = st.session_state.pop("_keep_cotes", None)
    def_c1 = float(keep_c[0]) if keep_c else None
    def_cn = float(keep_c[1]) if keep_c else None
    def_c2 = float(keep_c[2]) if keep_c else None

    k1, kn, k2 = st.columns(3)
    c1_b = k1.number_input("Cote 1", 1.01, 50.0, value=def_c1, placeholder="2.10", step=0.05)
    cn_b = kn.number_input("Cote N", 1.01, 50.0, value=def_cn, placeholder="3.30", step=0.05)
    c2_b = k2.number_input("Cote 2", 1.01, 50.0, value=def_c2, placeholder="3.40", step=0.05)
    dnb = st.toggle("🔄 Remboursé si Nul (DNB)", False)

    if st.button("🚀 Analyser le match de Coupe", type="primary", use_container_width=True):
        if not (c1_b and cn_b and c2_b): st.warning("⚠️ Saisis les 3 cotes."); return
        if ("V6" in algo or "V7" in algo) and not is_pro: st.warning("🔒 Réservé aux VIP Pro !"); return
        if not is_pro and essai >= 10: st.error("🔒 10 analyses gratuites épuisées."); return
        if not is_pro and user: u["essai"] = essai + 1; db[user] = u; save_db(db)
        t1, tn, t2, l1, l2, _ = eval_match(algo, df, eq1, eq2, c1_b, cn_b, c2_b, dg, qc, ac, v4c)
        t1, tn, t2, l1, l2 = _cup_adj(t1, tn, t2, l1, l2, gap)
        st.session_state["last_cup"] = {"eq1": eq1, "eq2": eq2, "moteur": " ".join(algo.split()[:2]), "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2, "c1": c1_b, "cn": cn_b, "c2": c2_b, "dnb": dnb}

    res = st.session_state.get("last_cup")
    if isinstance(res, dict) and res.get("eq1") == eq1 and res.get("eq2") == eq2:
        t1, tn, t2, l1, l2, c1_b, cn_b, c2_b, dnb = res["t1"], res["tn"], res["t2"], res["l1"], res["l2"], res["c1"], res["cn"], res["c2"], res["dnb"]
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
                kelly_base = min(cap, ((cap * r_pct / 100.0) * (c_re / 2.0)) / max(0.1, c_re - 1.0)) * dd_m
                mkt_ratio = min(1.0, float(c_th) / max(1.01, float(c_re)))
                mise = round(max(0.50, kelly_base * mkt_ratio), 2) if cap >= 0.50 else 0.0
                st.success(f"💎 **VALUE BET : {lbl}** • Cote **{c_re:.2f}** (juste **{c_th:.2f}**, **+{edge:.1f}%**) • Align. **{mkt_ratio*100:.0f}%** • Mise : **{mise:.2f} €**")
                ab1, ab2, ab3 = st.columns(3)
                if ab1.button("➕ Combiné", key=f"cbc_{lbl}", use_container_width=True): add_combo(f"{eq1} vs {eq2}", lbl, c_re, 1.0 / max(1.01, c_th), "CUP", "🤖 IA"); st.rerun()
                if ab2.button("📝 Brouillon", key=f"brc_{lbl}", use_container_width=True):
                    u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": "CUP", "Moteur": res.get("moteur", "—"), "Match": f"{eq1} vs {eq2}", "Pronostic": lbl, "Cote": round(c_re, 2), "Cote_init": round(c_re, 2), "Mise (€)": mise, "Statut": "📝 Brouillon"})
                    db[user] = u; save_db(db); st.session_state["flash_msg"] = f"📝 Brouillon Coupe : {lbl} @ {c_re:.2f}"; st.rerun()
                if ab3.button(f"📥 ({mise:.2f} €)", key=f"svc_{lbl}", type="primary", use_container_width=True):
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
    

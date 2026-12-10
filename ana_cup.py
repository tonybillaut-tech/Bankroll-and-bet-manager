import streamlit as st
import pandas as pd
import math
from database import save_db
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params
from ana_core import pick_opt, eval_match
from ocr_cotes import match_teams_in_league
from ana_cup_view import render_cup_result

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

def _scan_cup_teams(h_raw, a_raw, all_l):
    ordered = []
    euro = [l for l in all_l if any(w in l.lower() for w in ("champions", "europa", "conference"))]
    for cand in [st.session_state.get("a_cup_l1"), st.session_state.get("a_cup_l2"), st.session_state.get("a_lig")] + euro:
        if cand in all_l and cand not in ordered: ordered.append(cand)
    ordered.extend([l for l in all_l if l not in ordered])

    lig1 = m1 = lig2 = m2 = None
    bar = st.progress(0, text="🔍 Initialisation de la recherche dans les ligues...")
    total = max(1, len(ordered))
    for idx, lig in enumerate(ordered, 1):
        bar.progress(int(idx * 100 / total), text=f"🔍 Scan ({idx}/{total}) : {lig}...")
        df_l, _ = fetch_matches(CHAMPIONNATS[lig])
        if not df_l.empty:
            eqs = sorted(set(df_l["HomeTeam"]).union(df_l["AwayTeam"]))
            if h_raw and not m1:
                cand1, _ = match_teams_in_league(h_raw, "", eqs)
                if cand1: lig1, m1 = lig, cand1
            if a_raw and not m2:
                _, cand2 = match_teams_in_league("", a_raw, eqs)
                if cand2: lig2, m2 = lig, cand2
        if (not h_raw or m1) and (not a_raw or m2):
            break
    bar.empty()
    return lig1, m1, lig2, m2

def _exact_in_league(name, eqs):
    if not name: return None
    low = name.strip().lower()
    return next((e for e in eqs if e.lower() == low), None)

def _find_cup_exact_then_fuzzy(h_raw, a_raw, all_l):
    lig1 = m1 = lig2 = m2 = None
    for lig in all_l:
        df_l, _ = fetch_matches(CHAMPIONNATS[lig])
        if df_l.empty: continue
        eqs = sorted(set(df_l["HomeTeam"]).union(df_l["AwayTeam"]))
        if h_raw and not m1:
            ex1 = _exact_in_league(h_raw, eqs)
            if ex1: lig1, m1 = lig, ex1
        if a_raw and not m2:
            ex2 = _exact_in_league(a_raw, eqs)
            if ex2: lig2, m2 = lig, ex2
        if (not h_raw or m1) and (not a_raw or m2):
            return lig1, m1, lig2, m2
    fl1, fm1, fl2, fm2 = _scan_cup_teams(h_raw if not m1 else "", a_raw if not m2 else "", all_l)
    return (lig1 or fl1), (m1 or fm1), (lig2 or fl2), (m2 or fm2)

def render_cup(db, user, u, cap, is_pro, essai, dd_m):
    r_pct = float(st.session_state.get("risque_max", u.get("risque_max") or 5.0))
    all_l = list(CHAMPIONNATS.keys())

    reopen = st.session_state.pop("_reopen_draft", None)
    if isinstance(reopen, dict):
        st.session_state.pop("last_cup", None)
        st.session_state.pop("_cup_ocr_missing", None)
        cfg = reopen.get("cup_cfg") if isinstance(reopen.get("cup_cfg"), dict) else {}
        l1_d, l2_d = cfg.get("l1"), cfg.get("l2")
        eq1_d = str(cfg.get("eq1") or reopen.get("eq1") or "").strip()
        eq2_d = str(cfg.get("eq2") or reopen.get("eq2") or "").strip()
        if l1_d in all_l and l2_d in all_l and eq1_d and eq2_d:
            st.session_state["a_cup_l1"], st.session_state["a_cup_e1"] = l1_d, eq1_d
            st.session_state["a_cup_l2"], st.session_state["a_cup_e2"] = l2_d, eq2_d
        elif eq1_d or eq2_d:
            lig1, m1, lig2, m2 = _find_cup_exact_then_fuzzy(eq1_d, eq2_d, all_l)
            if lig1 and m1: st.session_state["a_cup_l1"], st.session_state["a_cup_e1"] = lig1, m1
            if lig2 and m2: st.session_state["a_cup_l2"], st.session_state["a_cup_e2"] = lig2, m2
        if "dnb" in cfg:
            st.session_state["cup_dnb"] = bool(cfg["dnb"])
        c3 = cfg.get("c3") or reopen.get("c3") or [None, None, None]
        st.session_state["_keep_cotes"] = (c3[0], c3[1], c3[2])
        for k_c, val_c in zip(("cup_c1", "cup_cn", "cup_c2"), c3):
            if val_c: st.session_state[k_c] = float(val_c)
            else: st.session_state.pop(k_c, None)

    ocr_t = st.session_state.pop("_ocr_teams_cup", None) or st.session_state.pop("_ocr_teams", None)
    if isinstance(ocr_t, tuple) and len(ocr_t) >= 2:
        h_raw, a_raw = ocr_t[0], ocr_t[1]
        if len(ocr_t) >= 3 and ocr_t[2]:
            st.session_state["_keep_kickoff"] = ocr_t[2]
        lig1, m1, lig2, m2 = _scan_cup_teams(h_raw, a_raw, all_l)
        missing = []
        if lig1 and m1: st.session_state["a_cup_l1"], st.session_state["a_cup_e1"] = lig1, m1
        elif h_raw: missing.append(h_raw)
        if lig2 and m2: st.session_state["a_cup_l2"], st.session_state["a_cup_e2"] = lig2, m2
        elif a_raw: missing.append(a_raw)
        if missing:
            st.session_state["_cup_ocr_missing"] = missing
        else:
            st.session_state.pop("_cup_ocr_missing", None)
            st.success(f"📸 **Match de Coupe reconnu :** {m1} ({lig1}) vs {m2} ({lig2})")

    if st.session_state.get("_cup_ocr_missing"):
        miss_str = ", ".join(st.session_state["_cup_ocr_missing"])
        st.error(f"⛔ **Club(s) absent(s) de la base de données :** **{miss_str}**.\n\nCe club évolue dans une division ou un pays non couvert par SmartStake. Choisis un autre match ou importe un CSV personnalisé.")
        if st.button("✍️ Ignorer et choisir manuellement", use_container_width=True):
            st.session_state.pop("_cup_ocr_missing", None)
            st.rerun()
        return

    l1_n, l2_n = pick_opt("🏠 Ligue Domicile", all_l, "a_cup_l1", 0), pick_opt("✈️ Ligue Extérieur", all_l, "a_cup_l2", 0)
    fd1, fd2 = CHAMPIONNATS.get(l1_n), CHAMPIONNATS.get(l2_n)
    c1_f, c2_f = next(iter(fd1)), next(iter(fd2))
    gap = _TIER.get(c1_f, 1) - _TIER.get(c2_f, 1)
    v4c = dict(get_v4_params(db, fd1 if gap <= 0 else fd2))
    if isinstance(db, dict) and isinstance(db.get("_v4_meta"), dict): v4c["_v9_migrants"] = db["_v4_meta"].get("_v9_migrants", [])
    with st.spinner("Chargement des deux ligues..."):
        df1, e1 = fetch_matches(fd1)
        df2, e2 = (df1, e1) if fd1 == fd2 else fetch_matches(fd2)
    if df1.empty or df2.empty: st.error(f"⚠️ Flux indisponible ({e1 or e2})."); return
    cb_c = ["HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"]
    df = pd.concat([df1[cb_c], df2[cb_c]], ignore_index=True).drop_duplicates()
    eqs1, eqs2 = sorted(set(df1["HomeTeam"]).union(df1["AwayTeam"])), sorted(set(df2["HomeTeam"]).union(df2["AwayTeam"]))

    if gap != 0: st.info(f"⚖️ **Écart hiérarchique (D{_TIER.get(c1_f,1)} vs D{_TIER.get(c2_f,1)})** : ajustement actif.")
    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    lv9, lv8, lv7, lv6 = "🧬 V9 Genesis", "🌌 V8 Oracle", "👑 V7 Apex", "⚛️ V6 Quant"
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"), (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4 Méta-IA")]
    if is_pro: cb.extend([(float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, lv6), (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, lv7), (float(v4c["oracle_roi"]) if v4c.get("oracle_roi") is not None else -999.0, lv8), (float(v4c["genesis_roi"]) if v4c.get("genesis_roi") is not None else -999.0, lv9)])
    _, algo = max(cb)
    st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = f"cup:{c1_f}:{c2_f}", algo

    eq1, eq2 = pick_opt("🏠 Domicile", eqs1, "a_cup_e1", 0), pick_opt("✈️ Extérieur", eqs2, "a_cup_e2", 1 if eqs1 == eqs2 else 0)
    if eq1 == eq2: st.warning("Choisis deux équipes différentes."); return
    ko_cur = str(st.session_state.get("_keep_kickoff", "") or "")
    if ko_cur: st.caption(f"🕒 **Coup d'envoi détecté :** {ko_cur}")
    kc1, kcn, kc2 = st.session_state.get("_keep_cotes", (None, None, None))
    k1, kn, k2 = st.columns(3)
    c1_b = k1.number_input("Cote 1", 1.01, 50.0, value=float(kc1) if kc1 else None, placeholder="2.10", step=0.05, key="cup_c1")
    cn_b = kn.number_input("Cote N", 1.01, 50.0, value=float(kcn) if kcn else None, placeholder="3.30", step=0.05, key="cup_cn")
    c2_b = k2.number_input("Cote 2", 1.01, 50.0, value=float(kc2) if kc2 else None, placeholder="3.40", step=0.05, key="cup_c2")
    st.session_state.setdefault("cup_dnb", False)
    dnb = st.toggle("🔄 Remboursé si Nul (DNB)", key="cup_dnb")
    if st.button("🚀 Analyser le match de Coupe", type="primary", use_container_width=True):
        if not (c1_b and cn_b and c2_b): st.warning("⚠️ Saisis les 3 cotes."); return
        st.session_state["_keep_cotes"] = (float(c1_b), float(cn_b), float(c2_b))
        if not is_pro and essai >= 10: st.error("🔒 10 analyses gratuites épuisées."); return
        if not is_pro and user: u["essai"] = essai + 1; db[user] = u; save_db(db)
        t1, tn, t2, l1, l2, q_info = eval_match(algo, df, eq1, eq2, float(c1_b), float(cn_b), float(c2_b), dg, qc, ac, v4c)
        t1, tn, t2, l1, l2 = _cup_adj(t1, tn, t2, l1, l2, gap)
        cup_cfg = {"l1": l1_n, "l2": l2_n, "eq1": eq1, "eq2": eq2, "algo": algo, "dnb": dnb, "c3": [float(c1_b), float(cn_b), float(c2_b)], "kickoff": ko_cur}
                                  

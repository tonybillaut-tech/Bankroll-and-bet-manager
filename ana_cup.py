import pandas as pd
import streamlit as st
from database import save_db
from moteur import CHAMPIONNATS, fetch_matches
from ana_core import pick_opt
from ana_cup_view import render_cup_result
from ana_cup_helpers import TIER, cup_adj, scan_cup_teams, find_cup_exact_then_fuzzy
from ana_cup_engine import compute_cup_consensus, load_v4_pair, pick_cup_algo, short_algo
from quotas import get_daily_quota_status, consume_daily_quota
from i18n import get_lang


def render_cup(db, user, u, cap, is_pro, essai, dd_m):
    fr = (get_lang() == "fr")
    tier, _, q_limit, _ = get_daily_quota_status(u)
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
            lig1, m1, lig2, m2 = find_cup_exact_then_fuzzy(eq1_d, eq2_d, all_l)
            if lig1 and m1:
                st.session_state["a_cup_l1"], st.session_state["a_cup_e1"] = lig1, m1
            if lig2 and m2:
                st.session_state["a_cup_l2"], st.session_state["a_cup_e2"] = lig2, m2
        if "dnb" in cfg:
            st.session_state["cup_dnb_in"] = bool(cfg["dnb"])
        c3 = cfg.get("c3") or reopen.get("c3") or [None, None, None]
        st.session_state["_keep_cotes"] = (c3[0], c3[1], c3[2])

    ocr_t = st.session_state.pop("_ocr_teams_cup", None) or st.session_state.pop("_ocr_teams", None)
    if isinstance(ocr_t, tuple) and len(ocr_t) >= 2:
        h_raw, a_raw = ocr_t[0], ocr_t[1]
        if len(ocr_t) >= 3 and ocr_t[2]:
            st.session_state["_keep_kickoff"] = ocr_t[2]
        lig1, m1, lig2, m2 = scan_cup_teams(h_raw, a_raw, all_l)
        missing = []
        if lig1 and m1:
            st.session_state["a_cup_l1"], st.session_state["a_cup_e1"] = lig1, m1
        elif h_raw:
            missing.append(h_raw)
        if lig2 and m2:
            st.session_state["a_cup_l2"], st.session_state["a_cup_e2"] = lig2, m2
        elif a_raw:
            missing.append(a_raw)
        if missing:
            st.session_state["_cup_ocr_missing"] = missing
        else:
            st.session_state.pop("_cup_ocr_missing", None)
            st.success(f"📸 **Match de Coupe reconnu :** {m1} ({lig1}) vs {m2} ({lig2})")

    if st.session_state.get("_cup_ocr_missing"):
        miss_str = ", ".join(st.session_state["_cup_ocr_missing"])
        st.error(f"⛔ **Club(s) absent(s) :** **{miss_str}**. Choisis un autre match ou importe un CSV.")
        if st.button("✍️ Ignorer et choisir manuellement", use_container_width=True):
            st.session_state.pop("_cup_ocr_missing", None)
            st.rerun()
        return

    l1_n = pick_opt("🏠 Ligue Domicile", all_l, "a_cup_l1", 0)
    l2_n = pick_opt("✈️ Ligue Extérieur", all_l, "a_cup_l2", 0)
    fd1, fd2 = CHAMPIONNATS.get(l1_n), CHAMPIONNATS.get(l2_n)
    c1_f, c2_f = next(iter(fd1)), next(iter(fd2))
    same_league = fd1 == fd2
    gap = TIER.get(c1_f, 1) - TIER.get(c2_f, 1)
    v4c_1, v4c_2 = load_v4_pair(db, fd1, fd2)
    v4c = v4c_1 if gap <= 0 else v4c_2

    with st.spinner("Chargement des deux ligues..."):
        df1, e1 = fetch_matches(fd1)
        df2, e2 = (df1, e1) if same_league else fetch_matches(fd2)
    if df1.empty or df2.empty:
        st.error(f"⚠️ Flux indisponible ({e1 or e2}).")
        return

    cb_c = ["HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"]
    df = df1[cb_c] if same_league else pd.concat([df1[cb_c], df2[cb_c]], ignore_index=True).drop_duplicates()
    eqs1 = sorted(set(df1["HomeTeam"]).union(df1["AwayTeam"]))
    eqs2 = eqs1 if same_league else sorted(set(df2["HomeTeam"]).union(df2["AwayTeam"]))
    if gap != 0:
        st.info(f"⚖️ **Écart hiérarchique (D{TIER.get(c1_f, 1)} vs D{TIER.get(c2_f, 1)})** : ajustement actif.")

    algo_home = pick_cup_algo(v4c_1, True)
    algo_away = algo_home if same_league else pick_cup_algo(v4c_2, True)
    moteur_label = short_algo(algo_home) if algo_home == algo_away else f"{short_algo(algo_home)} ↔ {short_algo(algo_away)}"
    st.session_state["_ana_last_lig"] = f"cup:{c1_f}:{c2_f}"
    st.session_state["ana_moteur"] = moteur_label

    eq1 = pick_opt("🏠 Domicile", eqs1, "a_cup_e1", 0)
    eq2 = pick_opt("✈️ Extérieur", eqs2, "a_cup_e2", 1 if eqs1 == eqs2 else 0)
    if eq1 == eq2:
        st.warning("Choisis deux équipes différentes.")
        return

    ko_cur = str(st.session_state.get("_keep_kickoff", "") or "")
    if ko_cur:
        st.caption(f"🕒 **Coup d'envoi détecté :** {ko_cur}")

    kc1, kcn, kc2 = st.session_state.get("_keep_cotes", (None, None, None))
    st.session_state.setdefault("cup_dnb_in", False)
    with st.form(f"cup_form_{c1_f}_{c2_f}_{eq1}_{eq2}", clear_on_submit=False):
        st.info(f"🧠 **{'Moteur actif' if fr else 'Active engine'} :** `{moteur_label}`")
        k1, kn, k2 = st.columns(3)
        c1_b = k1.number_input("Cote 1", 1.01, 50.0, value=float(kc1) if kc1 else None, placeholder="2.10", step=0.05)
        cn_b = kn.number_input("Cote N", 1.01, 50.0, value=float(kcn) if kcn else None, placeholder="3.30", step=0.05)
        c2_b = k2.number_input("Cote 2", 1.01, 50.0, value=float(kc2) if kc2 else None, placeholder="3.40", step=0.05)
        dnb = st.toggle("🔄 Remboursé si Nul (DNB)", key="cup_dnb_in")
        go_cup = st.form_submit_button(f"🚀 {'Analyser avec' if fr else 'Analyze with'} {moteur_label}", type="primary", use_container_width=True)

    if go_cup:
        if not (c1_b and cn_b and c2_b):
            st.warning("⚠️ Saisis les 3 cotes.")
            return
        if not consume_daily_quota(db, user, u):
            st.error(
                f"🔒 **Quota quotidien atteint ({q_limit}/{q_limit} analyses utilisées aujourd'hui en offre {tier}).** Reviens demain à minuit ou passe à l'offre supérieure dans l'onglet **👑 VIP** !"
                if fr else
                f"🔒 **Daily quota reached ({q_limit}/{q_limit} analyses used today on {tier} plan).** Come back tomorrow at midnight or upgrade in the **👑 VIP** tab!"
            )
            return
        c1_val, cn_val, c2_val = float(c1_b), float(cn_b), float(c2_b)
        st.session_state["_keep_cotes"] = (c1_val, cn_val, c2_val)

        p_home, p_away, t1, tn, t2, l1, l2, spread, ratio, q_info = compute_cup_consensus(
            algo_home, algo_away, v4c_1, v4c_2, same_league, df, eq1, eq2, c1_val, cn_val, c2_val, c1_f, c2_f, gap
        )
        t1, tn, t2, l1, l2 = cup_adj(t1, tn, t2, l1, l2, gap)
        cup_cfg = {
            "l1": l1_n, "l2": l2_n, "eq1": eq1, "eq2": eq2,
            "algo": f"{algo_home} | {algo_away}", "algo_home": algo_home, "algo_away": algo_away,
            "spread": round(spread, 1), "strength_ratio": round(ratio, 3),
            "dnb": dnb, "c3": [c1_val, cn_val, c2_val], "kickoff": ko_cur,
        }
        st.session_state["last_cup"] = {
            "eq1": eq1, "eq2": eq2, "kickoff": ko_cur, "moteur": moteur_label,
            "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2,
            "c1": c1_val, "cn": cn_val, "c2": c2_val, "dnb": dnb,
            "q_info": q_info, "cup_cfg": cup_cfg,
            "cup_consensus": {"home": p_home, "away": p_away, "spread": spread, "ratio": ratio},
        }

    res = st.session_state.get("last_cup")
    cfg_res = res.get("cup_cfg") if isinstance(res, dict) else None
    if isinstance(res, dict) and res.get("eq1") == eq1 and res.get("eq2") == eq2 and isinstance(cfg_res, dict) and cfg_res.get("l1") == l1_n and cfg_res.get("l2") == l2_n:
        cons = res.get("cup_consensus")
        if isinstance(cons, dict) and not same_league:
            spread_val = float(cons.get("spread", 0.0))
            st.caption(
                f"🤝 Compromis : {cons['home']['algo']} ({cons['home']['t1']:.1f}% / {cons['home']['tn']:.1f}% / {cons['home']['t2']:.1f}%) "
                f"↔ {cons['away']['algo']} ({cons['away']['t1']:.1f}% / {cons['away']['tn']:.1f}% / {cons['away']['t2']:.1f}%) "
                f"• Écart max : {spread_val:.1f} pts"
            )
            if spread_val >= 8.0:
                st.warning("⚠️ Désaccord fort entre les deux référentiels : à lire comme un indicateur, pas comme une mise.")
        render_cup_result(db, user, u, cap, True, r_pct, dd_m, df, v4c, res)
            

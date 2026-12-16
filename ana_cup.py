import pandas as pd
import streamlit as st
from moteur import CHAMPIONNATS, fetch_matches
from ana_core import pick_opt
from ana_cup_view import render_cup_result
from ana_cup_helpers import TIER, cup_adj
from ana_cup_engine import compute_cup_consensus, load_v4_pair, pick_cup_algo, short_algo
from ana_cup_prefill import handle_cup_prefill
from quotas import get_daily_quota_status, consume_daily_quota
from i18n import get_lang

_CUP_ALGOS = [
    "🤝 Compromis Auto (2 ligues)",
    "🧬 Tony (v2) • Évolutif",
    "📐 Tony (v1) • Heuristique 11m/6m",
    "🧪 V7 Symbolic • Programmation Génétique",
    "🧬 V3 • Dixon-Coles",
    "🤖 V4 • Méta-IA",
    "🧬 V9 • Genesis (Inter-Ligues)",
    "🌌 V8 • Oracle (Consensus)",
    "⚛️ V6 • Quant (Fatigue/Elo)",
    "🦖 V5 • Darwin (Génétique)",
    "⚡ V2 • Poisson",
]

def render_cup(db, user, u, cap, is_pro, essai, dd_m):
    fr = (get_lang() == "fr")
    tier, _, q_limit, _ = get_daily_quota_status(u)
    r_pct = float(st.session_state.get("risque_max", u.get("risque_max") or 5.0))
    all_l = list(CHAMPIONNATS.keys())

    if handle_cup_prefill(all_l):
        return

    l1_n = pick_opt("🏠 Ligue Domicile", all_l, "a_cup_l1", 0)
    l2_n = pick_opt("✈️ Ligue Extérieur", all_l, "a_cup_l2", 0)
    fd1, fd2 = CHAMPIONNATS.get(l1_n), CHAMPIONNATS.get(l2_n)
    c1_f, c2_f = next(iter(fd1)), next(iter(fd2))
    same_league = fd1 == fd2
    gap = TIER.get(c1_f, 1) - TIER.get(c2_f, 1)
    v4c_1, v4c_2 = load_v4_pair(db, fd1, fd2)
    v4c = v4c_1 if gap <= 0 else v4c_2

    custom_algos = dict(u.get("custom_algos") or {})
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        custom_algos.update(st.session_state["_local_custom_algos"])
    v4c_1, v4c_2 = dict(v4c_1), dict(v4c_2)
    v4c_1["_user_custom_algos"] = custom_algos
    v4c_2["_user_custom_algos"] = custom_algos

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

    cup_opts = _CUP_ALGOS + [f"🛠️ {k}" for k in custom_algos.keys()]
    sel_cup_m = pick_opt("🧠 Moteur IA (Coupe)" if fr else "🧠 AI Engine (Cup)", cup_opts, "a_cup_moteur", 0)

    if sel_cup_m.startswith("🤝"):
        algo_home = pick_cup_algo(v4c_1, True)
        algo_away = algo_home if same_league else pick_cup_algo(v4c_2, True)
        pair_txt = short_algo(algo_home) if algo_home == algo_away else f"{short_algo(algo_home)} ↔ {short_algo(algo_away)}"
        moteur_label = f"🤝 Compromis Coupe ({pair_txt})"
    else:
        algo_home = algo_away = sel_cup_m
        moteur_label = short_algo(sel_cup_m)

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
            st.error(f"🔒 **Quota quotidien atteint ({q_limit}/{q_limit}).** Reviens demain ou passe en **👑 VIP** !" if fr else f"🔒 **Daily quota reached ({q_limit}/{q_limit}).** Come back tomorrow or upgrade to **👑 VIP**!")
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
        

import math
import pandas as pd
import streamlit as st
from database import save_db
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params
from ana_core import pick_opt, eval_match
from ana_cup_view import render_cup_result
from ana_cup_helpers import TIER, cup_adj, scan_cup_teams, find_cup_exact_then_fuzzy

LEAGUE_STRENGTH = {
    # À compléter avec tes clés exactes de CHAMPIONNATS (1.00 = référence neutre)
    # Exemple : "D1": 1.15, "B1": 0.92
}


def _pick_cup_algo(v4c, is_pro):
    cb = [
        (float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"),
        (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4 Méta-IA"),
    ]
    if is_pro:
        cb.extend([
            (float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, "⚛️ V6 Quant"),
            (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, "👑 V7 Apex"),
            (float(v4c["oracle_roi"]) if v4c.get("oracle_roi") is not None else -999.0, "🌌 V8 Oracle"),
            (float(v4c["genesis_roi"]) if v4c.get("genesis_roi") is not None else -999.0, "🧬 V9 Genesis"),
        ])
    return max(cb)[1]


def _poisson_1n2(l1: float, l2: float, max_goals: int = 10) -> tuple[float, float, float]:
    def pmf(lam: float, k: int) -> float:
        return math.exp(-lam) * (lam ** k) / math.factorial(k)

    p1 = [pmf(l1, i) for i in range(max_goals + 1)]
    p2 = [pmf(l2, j) for j in range(max_goals + 1)]
    hw = sum(p1[i] * p2[j] for i in range(max_goals + 1) for j in range(i))
    dr = sum(p1[i] * p2[i] for i in range(max_goals + 1))
    aw = sum(p1[i] * p2[j] for i in range(max_goals + 1) for j in range(i + 1, max_goals + 1))
    tot = hw + dr + aw
    return (hw / tot) * 100.0, (dr / tot) * 100.0, (aw / tot) * 100.0


def _eval_perspective(v4_params: dict, df_ctx, eq1, eq2, c1, cn, c2, is_pro):
    algo = _pick_cup_algo(v4_params, is_pro)
    dg = v4_params.get("darwin_genes")
    qc = v4_params.get("quant_params")
    ac = v4_params.get("apex_params")
    t1, tn, t2, l1, l2, q_info = eval_match(
        algo, df_ctx, eq1, eq2, c1, cn, c2, dg, qc, ac, v4_params
    )
    return {
        "algo": algo,
        "t1": float(t1),
        "tn": float(tn),
        "t2": float(t2),
        "l1": float(l1),
        "l2": float(l2),
        "q_info": q_info,
    }


def _short_algo(algo: str) -> str:
    return " ".join(algo.split()[:2])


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
            lig1, m1, lig2, m2 = find_cup_exact_then_fuzzy(eq1_d, eq2_d, all_l)
            if lig1 and m1:
                st.session_state["a_cup_l1"], st.session_state["a_cup_e1"] = lig1, m1
            if lig2 and m2:
                st.session_state["a_cup_l2"], st.session_state["a_cup_e2"] = lig2, m2
        if "dnb" in cfg:
            st.session_state["_cup_dnb_init"] = bool(cfg["dnb"])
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
    gap = TIER.get(c1_f, 1) - TIER.get(c2_f, 1)

    v4c_1 = dict(get_v4_params(db, fd1))
    v4c_2 = dict(v4c_1) if fd1 == fd2 else dict(get_v4_params(db, fd2))
    if isinstance(db, dict) and isinstance(db.get("_v4_meta"), dict):
        mig = db["_v4_meta"].get("_v9_migrants", [])
        v4c_1["_v9_migrants"] = mig
        v4c_2["_v9_migrants"] = mig

    v4c = v4c_1 if gap <= 0 else v4c_2

    with st.spinner("Chargement des deux ligues..."):
        df1, e1 = fetch_matches(fd1)
        df2, e2 = (df1, e1) if fd1 == fd2 else fetch_matches(fd2)
    if df1.empty or df2.empty:
        st.error(f"⚠️ Flux indisponible ({e1 or e2}).")
        return

    cb_c = ["HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR"]
    df = pd.concat([df1[cb_c], df2[cb_c]], ignore_index=True).drop_duplicates()
    eqs1 = sorted(set(df1["HomeTeam"]).union(df1["AwayTeam"]))
    eqs2 = sorted(set(df2["HomeTeam"]).union(df2["AwayTeam"]))
    if gap != 0:
        st.info(f"⚖️ **Écart hiérarchique (D{TIER.get(c1_f, 1)} vs D{TIER.get(c2_f, 1)})** : ajustement actif.")

    algo_home = _pick_cup_algo(v4c_1, is_pro)
    algo_away = algo_home if fd1 == fd2 else _pick_cup_algo(v4c_2, is_pro)
    moteur_label = (
        _short_algo(algo_home)
        if algo_home == algo_away
        else f"{_short_algo(algo_home)} ↔ {_short_algo(algo_away)}"
    )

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
    dnb_def = bool(st.session_state.pop("_cup_dnb_init", False))
    with st.form(f"cup_form_{c1_f}_{c2_f}_{eq1}_{eq2}", clear_on_submit=False):
        k1, kn, k2 = st.columns(3)
        c1_b = k1.number_input("Cote 1", 1.01, 50.0, value=float(kc1) if kc1 else None, placeholder="2.10", step=0.05)
        cn_b = kn.number_input("Cote N", 1.01, 50.0, value=float(kcn) if kcn else None, placeholder="3.30", step=0.05)
        c2_b = k2.number_input("Cote 2", 1.01, 50.0, value=float(kc2) if kc2 else None, placeholder="3.40", step=0.05)
        dnb = st.toggle("🔄 Remboursé si Nul (DNB)", value=dnb_def)
        go_cup = st.form_submit_button("🚀 Analyser le match de Coupe", type="primary", use_container_width=True)

    if go_cup:
        if not (c1_b and cn_b and c2_b):
            st.warning("⚠️ Saisis les 3 cotes.")
            return
        c1_f_val, cn_f_val, c2_f_val = float(c1_b), float(cn_b), float(c2_b)
        st.session_state["_keep_cotes"] = (c1_f_val, cn_f_val, c2_f_val)
        if not is_pro and essai >= 10:
            st.error("🔒 10 analyses gratuites épuisées.")
            return
        if not is_pro and user:
            u["essai"] = essai + 1
            db[user] = u
            save_db(db)

        p_home = _eval_perspective(v4c_1, df, eq1, eq2, c1_f_val, cn_f_val, c2_f_val, is_pro)
        p_away = (
            p_home
            if fd1 == fd2
            else _eval_perspective(v4c_2, df, eq1, eq2, c1_f_val, cn_f_val, c2_f_val, is_pro)
        )

        l1_raw = 0.5 * (p_home["l1"] + p_away["l1"])
        l2_raw = 0.5 * (p_home["l2"] + p_away["l2"])

        s1 = LEAGUE_STRENGTH.get(c1_f, 1.0)
        s2 = LEAGUE_STRENGTH.get(c2_f, 1.0)
        ratio = max(0.75, min(1.33, (s1 / s2) ** 0.5))

        l1 = max(0.15, l1_raw * ratio)
        l2 = max(0.15, l2_raw / ratio)
        t1, tn, t2 = _poisson_1n2(l1, l2)
        t1, tn, t2, l1, l2 = cup_adj(t1, tn, t2, l1, l2, gap)

        spread = max(
            abs(p_home["t1"] - p_away["t1"]),
            abs(p_home["tn"] - p_away["tn"]),
            abs(p_home["t2"] - p_away["t2"]),
        )
        q_info = p_home["q_info"] if gap <= 0 else p_away["q_info"]

        cup_cfg = {
            "l1": l1_n,
            "l2": l2_n,
            "eq1": eq1,
            "eq2": eq2,
            "algo": f"{p_home['algo']} | {p_away['algo']}",
            "algo_home": p_home["algo"],
            "algo_away": p_away["algo"],
            "spread": round(spread, 1),
            "strength_ratio": round(ratio, 3),
            "dnb": dnb,
            "c3": [c1_f_val, cn_f_val, c2_f_val],
            "kickoff": ko_cur,
        }
        

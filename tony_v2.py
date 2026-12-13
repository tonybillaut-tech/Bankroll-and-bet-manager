import re
import numpy as np
import pandas as pd
import streamlit as st
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

# 7 gènes : (N_gen, N_loc, w_terrain, w_nul, decay, opp_weight, bayes_smooth)
_DEF_TONY_V2 = (11, 6, 1.00, 1.00, 0.94, 0.25, 0.45)

def _norm_params(params) -> tuple:
    if not isinstance(params, (list, tuple)) or len(params) < 4:
        return _DEF_TONY_V2
    ng = int(round(max(8, min(16, params[0]))))
    nl = int(round(max(4, min(8, params[1]))))
    wt = float(max(0.50, min(1.30, params[2])))
    wn = float(max(0.80, min(1.25, params[3])))
    dc = float(max(0.85, min(1.00, params[4]))) if len(params) >= 5 else _DEF_TONY_V2[4]
    ow = float(max(0.00, min(0.50, params[5]))) if len(params) >= 6 else _DEF_TONY_V2[5]
    sm = float(max(0.10, min(1.20, params[6]))) if len(params) >= 7 else _DEF_TONY_V2[6]
    return (ng, nl, round(wt, 3), round(wn, 3), round(dc, 3), round(ow, 3), round(sm, 3))

def _count_vnd_smart(sub: pd.DataFrame, team: str, decay: float, opp_w: float) -> tuple[float, float, float]:
    v, n, d = 0.0, 0.0, 0.0
    m = len(sub)
    if m == 0:
        return 0.0, 0.0, 0.0
    for idx, (_, r) in enumerate(sub.iterrows()):
        res = r.get("FTR")
        if res not in ("H", "D", "A"):
            continue
        # Poids temporel : le match le plus récent (idx = m - 1) vaut 1.0
        w_time = decay ** (m - 1 - idx)
        # Qualité de l'adversaire via cotes du match (si disponibles)
        try:
            ch, cd, ca = float(r.get("B365H") or 0), float(r.get("B365D") or 0), float(r.get("B365A") or 0)
        except (ValueError, TypeError):
            ch = cd = ca = 0.0
        has_o = (ch > 1.01 and cd > 1.01 and ca > 1.01)

        if r.get("HomeTeam") == team:
            if has_o:
                inv = (1.0 / ch) + (1.0 / cd) + (1.0 / ca)
                p_opp = (1.0 / ca) / inv
                mult_opp = 1.0 + opp_w * (p_opp - 0.33) * 2.0
            else:
                mult_opp = 1.0
            w = w_time * max(0.65, min(1.45, mult_opp))
            if res == "H":
                v += w
            elif res == "D":
                n += w
            else:
                d += w
        elif r.get("AwayTeam") == team:
            if has_o:
                inv = (1.0 / ch) + (1.0 / cd) + (1.0 / ca)
                p_opp = (1.0 / ch) / inv
                mult_opp = 1.0 + opp_w * (p_opp - 0.33) * 2.0
            else:
                mult_opp = 1.0
            w = w_time * max(0.65, min(1.45, mult_opp))
            if res == "A":
                v += w
            elif res == "D":
                n += w
            else:
                d += w
    return v, n, d

def _league_priors(sub: pd.DataFrame) -> tuple[float, float, float]:
    valid = sub[sub["FTR"].isin(["H", "D", "A"])]
    if len(valid) < 15:
        return 0.44, 0.27, 0.29
    vc = valid["FTR"].value_counts(normalize=True)
    return float(vc.get("H", 0.44)), float(vc.get("D", 0.27)), float(vc.get("A", 0.29))

def _tony_v2_raw(sub: pd.DataFrame, eq1: str, eq2: str, params) -> tuple[float, float, float, dict]:
    n_gen, n_loc, w_ter, w_nul, decay, opp_w, smooth = _norm_params(params)

    g1_df = sub[(sub["HomeTeam"] == eq1) | (sub["AwayTeam"] == eq1)].tail(n_gen)
    g2_df = sub[(sub["HomeTeam"] == eq2) | (sub["AwayTeam"] == eq2)].tail(n_gen)
    v1, n1, d1 = _count_vnd_smart(g1_df, eq1, decay, opp_w)
    v2, n2, d2 = _count_vnd_smart(g2_df, eq2, decay, opp_w)

    dom1_df = sub[sub["HomeTeam"] == eq1].tail(n_loc)
    ext2_df = sub[sub["AwayTeam"] == eq2].tail(n_loc)
    vd1, nd1, dd1 = _count_vnd_smart(dom1_df, eq1, decay, opp_w)
    ve2, ne2, de2 = _count_vnd_smart(ext2_df, eq2, decay, opp_w)

    t1_v, t1_n, t1_d = v1 + d2, n1 + n2, v2 + d1
    t2_v, t2_n, t2_d = vd1 + de2, nd1 + ne2, ve2 + dd1

    # Soustraction pondérée + lissage bayésien anti-zéros
    ph_prior, pd_prior, pa_prior = _league_priors(sub.tail(120))
    t3_v = max(0.0, t1_v - w_ter * t2_v) + smooth * ph_prior * 3.0
    t3_n = max(0.0, (t1_n - w_ter * t2_n) * w_nul) + smooth * pd_prior * 3.0
    t3_d = max(0.0, t1_d - w_ter * t2_d) + smooth * pa_prior * 3.0

    tot3 = max(1e-6, t3_v + t3_n + t3_d)
    p1, pn, p2 = t3_v / tot3, t3_n / tot3, t3_d / tot3

    det = {
        "params": (n_gen, n_loc, w_ter, w_nul, decay, opp_w, smooth),
        "general_1": (round(v1, 1), round(n1, 1), round(d1, 1)),
        "general_2": (round(v2, 1), round(n2, 1), round(d2, 1)),
        "domicile_1": (round(vd1, 1), round(nd1, 1), round(dd1, 1)),
        "exterieur_2": (round(ve2, 1), round(ne2, 1), round(de2, 1)),
        "total_3": (round(t3_v, 2), round(t3_n, 2), round(t3_d, 2)),
    }
    return p1, pn, p2, det

def _eval_tony_candidate(df_sub: pd.DataFrame, start_idx: int, end_idx: int, params, has_odds: bool) -> tuple[float, float, int]:
    cap = 100.0
    mise_tot = 0.0
    paris = 0
    gagnes = 0

    for i in range(start_idx, end_idx):
        row = df_sub.iloc[i]
        h, aw, ftr = row["HomeTeam"], row["AwayTeam"], row["FTR"]
        if ftr not in ("H", "D", "A"):
            continue
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        p1, pn, p2, _ = _tony_v2_raw(df_sub.iloc[:i], h, aw, params)
        t1, tn, t2 = p1 * 100.0, pn * 100.0, p2 * 100.0

        cands = [("H", t1, 1.0 / max(0.01, p1), c1_o), ("D", tn, 1.0 / max(0.01, pn), cn_o), ("A", t2, 1.0 / max(0.01, p2), c2_o)]
        top_side, top_p, c_th, c_re = max(cands, key=lambda x: x[1])

        if top_p >= PROB_MIN_PCT and COTE_MIN <= c_re <= COTE_MAX and cap > 1.0:
            cr_safe = max(1.01, c_re)
            mkt_ratio = float(c_th) / cr_safe
            m = min(cap, ((cap / 20.0) / (cr_safe - 1.0)) * mkt_ratio)
            paris += 1
            mise_tot += m
            if ftr == top_side:
                gagnes += 1
                cap += m * (cr_safe - 1.0)
            else:
                cap -= m

    if paris < 3:
        return -15.0, 0.0, paris
    roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0
    wr = (gagnes / paris) * 100.0
    p_n = _norm_params(params)
    reg_pen = abs(p_n[2] - 1.0) * 6.0 + abs(p_n[3] - 1.0) * 5.0 + abs(p_n[5] - 0.25) * 4.0
    score = roi + (wr - 50.0) * 0.45 - reg_pen
    return score, round(roi, 1), paris

def _eval_user_real_bets(df_sub: pd.DataFrame, user_bets: list, params) -> float:
    if not user_bets:
        return 0.0
    teams_league = set(df_sub["HomeTeam"]).union(df_sub["AwayTeam"])
    cap, mise_tot, paris = 100.0, 0.0, 0
    for p in user_bets:
        if not isinstance(p, dict) or not isinstance(p.get("Cotes3"), (list, tuple)) or len(p["Cotes3"]) < 3:
            continue
        clean = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
        if " vs " not in clean:
            continue
        eq1, eq2 = [x.strip() for x in clean.split(" vs ", 1)]
        if eq1 not in teams_league or eq2 not in teams_league:
            continue
        m_hist = df_sub[(df_sub["HomeTeam"] == eq1) & (df_sub["AwayTeam"] == eq2)]
        if m_hist.empty:
            continue
        cut_idx = int(m_hist.index[-1])
        actual = str(m_hist.iloc[-1].get("FTR", ""))
        if actual not in ("H", "D", "A") or cut_idx < 15:
            continue
        c1_o, cn_o, c2_o = float(p["Cotes3"][0]), float(p["Cotes3"][1]), float(p["Cotes3"][2])
        p1, pn, p2, _ = _tony_v2_raw(df_sub.iloc[:cut_idx], eq1, eq2, params)
        cands = [("H", p1 * 100.0, 1.0 / max(0.01, p1), c1_o), ("D", pn * 100.0, 1.0 / max(0.01, pn), cn_o), ("A", p2 * 100.0, 1.0 / max(0.01, p2), c2_o)]
        top_side, top_p, c_th, c_re = max(cands, key=lambda x: x[1])
        if top_p >= PROB_MIN_PCT and COTE_MIN <= c_re <= COTE_MAX:
            cr_safe = max(1.01, c_re)
            m = min(cap, ((cap / 20.0) / (cr_safe - 1.0)) * (c_th / cr_safe))
            paris += 1
            mise_tot += m
            cap += m * (cr_safe - 1.0) if actual == top_side else -m
    if paris == 0 or mise_tot <= 0:
        return 0.0
    return ((cap - 100.0) / mise_tot) * 100.0

def evolve_tony_v2(df: pd.DataFrame, seed_params=None, n_iter: int = 26, n_gen_evo: int = 12, seed: int = 42, user_bets: list = None) -> tuple[tuple, float, int]:
    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(220).reset_index(drop=True)
    if len(sub) < 55:
        return _norm_params(seed_params), 0.0, 0

    has_odds = {"B365H", "B365D", "B365A"}.issubset(sub.columns)
    rng = np.random.default_rng(seed)

    pop = [list(_DEF_TONY_V2)]
    if seed_params:
        pop.append(list(_norm_params(seed_params)))

    pop_size = max(14, int(n_iter))
    while len(pop) < pop_size:
        pop.append([
            int(rng.integers(8, 17)),
            int(rng.integers(4, 9)),
            round(float(np.clip(rng.normal(1.0, 0.16), 0.50, 1.30)), 3),
            round(float(np.clip(rng.normal(1.0, 0.10), 0.80, 1.25)), 3),
            round(float(np.clip(rng.normal(0.94, 0.04), 0.85, 1.00)), 3),
            round(float(np.clip(rng.normal(0.25, 0.12), 0.00, 0.50)), 3),
            round(float(np.clip(rng.normal(0.45, 0.20), 0.10, 1.20)), 3),
        ])

    start_tr = 35
    split_idx = start_tr + int((len(sub) - start_tr) * 0.70)
    cache_scores = {}

    def _get_tr_score(ind):
        key = _norm_params(ind)
        if key not in cache_scores:
            cache_scores[key] = _eval_tony_candidate(sub, start_tr, split_idx, key, has_odds)[0]
        return cache_scores[key]

    for _ in range(max(1, int(n_gen_evo))):
        scored = sorted([(_get_tr_score(ind), ind) for ind in pop], key=lambda x: x[0], reverse=True)
        elites = [list(ind) for _, ind in scored[:4]]
        next_pop = [list(e) for e in elites]
        if list(_DEF_TONY_V2) not in next_pop:
            next_pop.append(list(_DEF_TONY_V2))

        while len(next_pop) < pop_size:
            p1_e = elites[int(rng.integers(0, len(elites)))]
            p2_e = elites[int(rng.integers(0, len(elites)))]
            child = [p1_e[j] if rng.random() < 0.5 else p2_e[j] for j in range(7)]
            if rng.random() < 0.45:
                child[0] = int(np.clip(child[0] + int(rng.choice([-2, -1, 1, 2])), 8, 16))
            if rng.random() < 0.45:
                child[1] = int(np.clip(child[1] + int(rng.choice([-1, 1])), 4, 8))
            if rng.random() < 0.60:
                child[2] = round(float(np.clip(child[2] + rng.normal(0.0, 0.06), 0.50, 1.30)), 3)
            if rng.random() < 0.60:
                child[3] = round(float(np.clip(child[3] + rng.normal(0.0, 0.05), 0.80, 1.25)), 3)
            if rng.random() < 0.55:
                child[4] = round(float(np.clip(child[4] + rng.normal(0.0, 0.025), 0.85, 1.00)), 3)
            if rng.random() < 0.55:
                child[5] = round(float(np.clip(child[5] + rng.normal(0.0, 0.06), 0.00, 0.50)), 3)
            if rng.random() < 0.55:
                child[6] = round(float(np.clip(child[6] + rng.normal(0.0, 0.10), 0.10, 1.20)), 3)
            next_pop.append(child)
        pop = next_pop

    scored_final = sorted([(_get_tr_score(ind), ind) for ind in pop], key=lambda x: x[0], reverse=True)
    top_pool = [ind for _, ind in scored_final[:6]]
    if list(_DEF_TONY_V2) not in top_pool:
        top_pool.append(list(_DEF_TONY_V2))

    best_c = list(_DEF_TONY_V2)
    best_val_score = -999.0
    best_roi = 0.0
    best_p = 0

    for c in top_pool:
        sc_val, roi_val, p_val = _eval_tony_candidate(sub, split_idx, len(sub), c, has_odds)
        real_bonus = _eval_user_real_bets(sub, user_bets, c) * 0.25 if user_bets else 0.0
        tot_val = sc_val + real_bonus
        if tot_val > best_val_score:
            best_val_score = tot_val
            best_c = c
            best_roi = roi_val
            best_p = p_val

    return _norm_params(best_c), best_roi, best_p

@st.cache_data(ttl=3600, show_spinner=False)
def _evolve_tony_cached(df_hash: str, sub: pd.DataFrame):
    g, _, _ = evolve_tony_v2(sub, n_iter=20, n_gen_evo=8)
    return g

def calc_tony_v2(df: pd.DataFrame, eq1: str, eq2: str, c1: float = 2.25, cn: float = 3.30, c2: float = 3.10, capital: float = 20.0, tony_params=None) -> dict:
    if df is None or len(df) < 10 or not eq1 or not eq2:
        return {
            "p1": 0.34, "pn": 0.33, "p2": 0.33,
            "ct1": 2.94, "ctn": 3.03, "ct2": 3.03,
            "obj_1": 0.0, "mise_1": 0.0, "obj_n": 0.0, "mise_n": 0.0, "obj_2": 0.0, "mise_2": 0.0,
            "detail": {"params": _DEF_TONY_V2}
        }

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(220).reset_index(drop=True)
    if tony_params and len(tony_params) >= 4:
        p_use = _norm_params(tony_params)
    else:
        dh = f"tv25_{len(sub)}_{sub.iloc[-1]['HomeTeam']}_{sub.iloc[-1]['AwayTeam']}"
        p_use = _evolve_tony_cached(dh, sub)

    p1, pn, p2, det = _tony_v2_raw(sub, eq1, eq2, p_use)
    ct1 = round(1.0 / max(0.01, p1), 2)
    ctn = round(1.0 / max(0.01, pn), 2)
    ct2 = round(1.0 / max(0.01, p2), 2)

    def _stake(prob: float, odd: float) -> tuple[float, float]:
        odd_f = float(odd or 0.0)
        if odd_f <= 1.01 or (prob * 100.0) < PROB_MIN_PCT:
            return 0.0, 0.0
        ct = 1.0 / max(0.01, prob)
        mkt_ratio = ct / odd_f
        obj = (float(capital) / 20.0) * (odd_f / 2.0)
        mise = min(float(capital), (obj / (odd_f - 1.0)) * mkt_ratio)
        return round(obj, 2), round(mise, 2)

    obj1, m1 = _stake(p1, c1)
    objn, mn = _stake(pn, cn)
    obj2, m2 = _stake(p2, c2)

    return {
        "p1": round(p1, 4), "pn": round(pn, 4), "p2": round(p2, 4),
        "ct1": ct1, "ctn": ctn, "ct2": ct2,
        "obj_1": obj1, "mise_1": m1, "obj_n": objn, "mise_n": mn, "obj_2": obj2, "mise_2": m2,
        "detail": det,
    }
    

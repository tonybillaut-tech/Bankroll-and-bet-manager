import numpy as np
import pandas as pd
import streamlit as st
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

_DEF_TONY_V2 = (11, 6, 1.00, 1.00)

def _count_vnd(sub: pd.DataFrame, team: str) -> tuple[int, int, int]:
    v, n, d = 0, 0, 0
    for _, r in sub.iterrows():
        res = r.get("FTR")
        if res not in ("H", "D", "A"):
            continue
        if r.get("HomeTeam") == team:
            if res == "H":
                v += 1
            elif res == "D":
                n += 1
            else:
                d += 1
        elif r.get("AwayTeam") == team:
            if res == "A":
                v += 1
            elif res == "D":
                n += 1
            else:
                d += 1
    return v, n, d

def _tony_v2_raw(sub: pd.DataFrame, eq1: str, eq2: str, params) -> tuple[float, float, float, dict]:
    n_gen = int(round(max(8, min(16, params[0]))))
    n_loc = int(round(max(4, min(8, params[1]))))
    w_ter = float(max(0.50, min(1.30, params[2])))
    w_nul = float(max(0.80, min(1.25, params[3])))

    g1_df = sub[(sub["HomeTeam"] == eq1) | (sub["AwayTeam"] == eq1)].tail(n_gen)
    g2_df = sub[(sub["HomeTeam"] == eq2) | (sub["AwayTeam"] == eq2)].tail(n_gen)
    v1, n1, d1 = _count_vnd(g1_df, eq1)
    v2, n2, d2 = _count_vnd(g2_df, eq2)

    dom1_df = sub[sub["HomeTeam"] == eq1].tail(n_loc)
    ext2_df = sub[sub["AwayTeam"] == eq2].tail(n_loc)
    vd1, nd1, dd1 = _count_vnd(dom1_df, eq1)
    ve2, ne2, de2 = _count_vnd(ext2_df, eq2)

    t1_v, t1_n, t1_d = float(v1 + d2), float(n1 + n2), float(v2 + d1)
    t2_v, t2_n, t2_d = float(vd1 + de2), float(nd1 + ne2), float(ve2 + dd1)

    t3_v = max(0.0, t1_v - w_ter * t2_v)
    t3_n = max(0.0, (t1_n - w_ter * t2_n) * w_nul)
    t3_d = max(0.0, t1_d - w_ter * t2_d)

    tot3 = t3_v + t3_n + t3_d
    if tot3 <= 1e-6:
        tot1 = max(1.0, t1_v + t1_n * w_nul + t1_d)
        p1, pn, p2 = t1_v / tot1, (t1_n * w_nul) / tot1, t1_d / tot1
    else:
        p1, pn, p2 = t3_v / tot3, t3_n / tot3, t3_d / tot3

    det = {
        "params": (n_gen, n_loc, round(w_ter, 2), round(w_nul, 2)),
        "general_1": (v1, n1, d1),
        "general_2": (v2, n2, d2),
        "domicile_1": (vd1, nd1, dd1),
        "exterieur_2": (ve2, ne2, de2),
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
    reg_pen = abs(params[2] - 1.0) * 8.0 + abs(params[3] - 1.0) * 6.0
    score = roi + (wr - 50.0) * 0.4 - reg_pen
    return score, round(roi, 1), paris

def evolve_tony_v2(df: pd.DataFrame, seed_params=None, n_iter: int = 24, n_gen_evo: int = 10, seed: int = 42) -> tuple[tuple, float, int]:
    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(220).reset_index(drop=True)
    if len(sub) < 55:
        fb = tuple(seed_params) if (seed_params and len(seed_params) == 4) else _DEF_TONY_V2
        return fb, 0.0, 0

    has_odds = {"B365H", "B365D", "B365A"}.issubset(sub.columns)
    rng = np.random.default_rng(seed)

    # Population initiale : base v1 + gènes sauvegardés Supabase + mutations
    pop = [list(_DEF_TONY_V2)]
    if seed_params and len(seed_params) == 4:
        pop.append([int(round(seed_params[0])), int(round(seed_params[1])), float(seed_params[2]), float(seed_params[3])])

    pop_size = max(12, int(n_iter))
    while len(pop) < pop_size:
        ng = int(rng.integers(8, 17))
        nl = int(rng.integers(4, 9))
        wt = float(np.clip(rng.normal(1.0, 0.16), 0.50, 1.30))
        wn = float(np.clip(rng.normal(1.0, 0.10), 0.80, 1.25))
        pop.append([ng, nl, round(wt, 3), round(wn, 3)])

    start_tr = 35
    split_idx = start_tr + int((len(sub) - start_tr) * 0.70)
    cache_scores = {}

    def _get_tr_score(ind):
        key = (int(ind[0]), int(ind[1]), round(float(ind[2]), 3), round(float(ind[3]), 3))
        if key not in cache_scores:
            cache_scores[key] = _eval_tony_candidate(sub, start_tr, split_idx, key, has_odds)[0]
        return cache_scores[key]

    # Évolution générationnelle (sélection des élites + croisement + mutation)
    for _ in range(max(1, int(n_gen_evo))):
        scored = sorted([( _get_tr_score(ind), ind) for ind in pop], key=lambda x: x[0], reverse=True)
        elites = [list(ind) for _, ind in scored[:4]]
        next_pop = [list(e) for e in elites]
        if list(_DEF_TONY_V2) not in next_pop:
            next_pop.append(list(_DEF_TONY_V2))

        while len(next_pop) < pop_size:
            p1_e = elites[int(rng.integers(0, len(elites)))]
            p2_e = elites[int(rng.integers(0, len(elites)))]
            child = [
                p1_e[0] if rng.random() < 0.5 else p2_e[0],
                p1_e[1] if rng.random() < 0.5 else p2_e[1],
                p1_e[2] if rng.random() < 0.5 else p2_e[2],
                p1_e[3] if rng.random() < 0.5 else p2_e[3],
            ]
            if rng.random() < 0.45:
                child[0] = int(np.clip(child[0] + int(rng.choice([-2, -1, 1, 2])), 8, 16))
            if rng.random() < 0.45:
                child[1] = int(np.clip(child[1] + int(rng.choice([-1, 1])), 4, 8))
            if rng.random() < 0.65:
                child[2] = round(float(np.clip(child[2] + rng.normal(0.0, 0.06), 0.50, 1.30)), 3)
            if rng.random() < 0.65:
                child[3] = round(float(np.clip(child[3] + rng.normal(0.0, 0.05), 0.80, 1.25)), 3)
            next_pop.append(child)
        pop = next_pop

    scored_final = sorted([(_get_tr_score(ind), ind) for ind in pop], key=lambda x: x[0], reverse=True)
    top_pool = [ind for _, ind in scored_final[:5]]
    if list(_DEF_TONY_V2) not in top_pool:
        top_pool.append(list(_DEF_TONY_V2))

    # Validation finale out-of-sample (30 % de matchs récents jamais vus)
    best_c = list(_DEF_TONY_V2)
    best_val_score = -999.0
    best_roi = 0.0
    best_p = 0

    for c in top_pool:
        sc_val, roi_val, p_val = _eval_tony_candidate(sub, split_idx, len(sub), c, has_odds)
        if sc_val > best_val_score:
            best_val_score = sc_val
            best_c = c
            best_roi = roi_val
            best_p = p_val

    res_tuple = (int(round(best_c[0])), int(round(best_c[1])), round(float(best_c[2]), 3), round(float(best_c[3]), 3))
    return res_tuple, best_roi, best_p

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

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(200).reset_index(drop=True)
    if tony_params and len(tony_params) == 4:
        p_use = tony_params
    else:
        dh = f"tv2_{len(sub)}_{sub.iloc[-1]['HomeTeam']}_{sub.iloc[-1]['AwayTeam']}"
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
    

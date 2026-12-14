import re
import numpy as np
import pandas as pd
import streamlit as st
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

_DEF_TONY_V2 = (11, 6, 1.00, 0.94, 0.25, 0.50)

def _team_strength_map(sub: pd.DataFrame) -> dict:
    pts, gms = {}, {}
    for _, r in sub.tail(150).iterrows():
        h, a, res = r.get("HomeTeam"), r.get("AwayTeam"), r.get("FTR")
        if not h or not a or res not in ("H", "D", "A"):
            continue
        gms[h] = gms.get(h, 0) + 1
        gms[a] = gms.get(a, 0) + 1
        if res == "H":
            pts[h] = pts.get(h, 0.0) + 3.0
        elif res == "A":
            pts[a] = pts.get(a, 0.0) + 3.0
        else:
            pts[h] = pts.get(h, 0.0) + 1.0
            pts[a] = pts.get(a, 0.0) + 1.0
    if not gms:
        return {}
    ppg = {t: pts.get(t, 0.0) / max(1, gms[t]) for t in gms}
    avg_ppg = max(0.5, float(np.mean(list(ppg.values()))))
    return {t: float(np.clip(ppg[t] / avg_ppg, 0.65, 1.45)) for t in ppg}

def _league_priors(sub: pd.DataFrame) -> tuple:
    valid = sub[sub["FTR"].isin(["H", "D", "A"])]
    if len(valid) < 10:
        return 0.45, 0.27, 0.28
    vc = valid["FTR"].value_counts(normalize=True)
    return float(vc.get("H", 0.45)), float(vc.get("D", 0.27)), float(vc.get("A", 0.28))

def _count_vnd_v2(sub: pd.DataFrame, team: str, decay: float, w_opp: float, str_map: dict) -> tuple:
    v, n, d = 0.0, 0.0, 0.0
    rows = list(sub.iterrows())
    k_tot = len(rows)
    for idx, (_, r) in enumerate(rows):
        res = r.get("FTR")
        if res not in ("H", "D", "A"):
            continue
        age = (k_tot - 1) - idx
        w_t = float(decay) ** age
        if r.get("HomeTeam") == team:
            opp = r.get("AwayTeam")
            opp_s = str_map.get(opp, 1.0)
            w_q = 1.0 + float(w_opp) * (opp_s - 1.0)
            w = w_t * max(0.5, w_q)
            if res == "H":
                v += w
            elif res == "D":
                n += w
            else:
                d += w / max(0.6, opp_s ** (0.5 * w_opp))
        elif r.get("AwayTeam") == team:
            opp = r.get("HomeTeam")
            opp_s = str_map.get(opp, 1.0)
            w_q = 1.0 + float(w_opp) * (opp_s - 1.0)
            w = w_t * max(0.5, w_q)
            if res == "A":
                v += w
            elif res == "D":
                n += w
            else:
                d += w / max(0.6, opp_s ** (0.5 * w_opp))
    return v, n, d

def _tony_v2_raw(sub: pd.DataFrame, eq1: str, eq2: str, params) -> tuple:
    p = list(params) if (params and len(params) >= 6) else list(_DEF_TONY_V2)
    n_gen = int(round(max(8, min(16, p[0]))))
    n_loc = int(round(max(4, min(8, p[1]))))
    w_ter = float(max(0.50, min(1.30, p[2])))
    decay = float(max(0.85, min(1.00, p[3])))
    w_opp = float(max(0.00, min(0.55, p[4])))
    alpha_p = float(max(0.00, min(1.50, p[5])))

    str_map = _team_strength_map(sub)
    ph_base, pd_base, pa_base = _league_priors(sub)

    g1_df = sub[(sub["HomeTeam"] == eq1) | (sub["AwayTeam"] == eq1)].tail(n_gen)
    g2_df = sub[(sub["HomeTeam"] == eq2) | (sub["AwayTeam"] == eq2)].tail(n_gen)
    v1, n1, d1 = _count_vnd_v2(g1_df, eq1, decay, w_opp, str_map)
    v2, n2, d2 = _count_vnd_v2(g2_df, eq2, decay, w_opp, str_map)

    dom1_df = sub[sub["HomeTeam"] == eq1].tail(n_loc)
    ext2_df = sub[sub["AwayTeam"] == eq2].tail(n_loc)
    vd1, nd1, dd1 = _count_vnd_v2(dom1_df, eq1, decay, w_opp, str_map)
    ve2, ne2, de2 = _count_vnd_v2(ext2_df, eq2, decay, w_opp, str_map)

    t1_v, t1_n, t1_d = v1 + d2, n1 + n2, v2 + d1
    t2_v, t2_n, t2_d = vd1 + de2, nd1 + ne2, ve2 + dd1

    t3_v = max(0.0, t1_v - w_ter * t2_v)
    t3_n = max(0.0, t1_n - w_ter * t2_n)
    t3_d = max(0.0, t1_d - w_ter * t2_d)

    b_v = t3_v + alpha_p * ph_base * 3.0
    b_n = t3_n + alpha_p * pd_base * 3.0
    b_d = t3_d + alpha_p * pa_base * 3.0

    tot_b = max(1e-6, b_v + b_n + b_d)
    p1, pn, p2 = b_v / tot_b, b_n / tot_b, b_d / tot_b

    det = {
        "params": (n_gen, n_loc, round(w_ter, 2), round(decay, 3), round(w_opp, 2), round(alpha_p, 2)),
        "general_1": (round(v1, 2), round(n1, 2), round(d1, 2)),
        "general_2": (round(v2, 2), round(n2, 2), round(d2, 2)),
        "domicile_1": (round(vd1, 2), round(nd1, 2), round(dd1, 2)),
        "exterieur_2": (round(ve2, 2), round(ne2, 2), round(de2, 2)),
        "total_3": (round(t3_v, 2), round(t3_n, 2), round(t3_d, 2)),
    }
    return p1, pn, p2, det

def _eval_v2_candidate(df_sub: pd.DataFrame, start_idx: int, end_idx: int, params, has_odds: bool, real_matches: list = None) -> tuple:
    cap, mise_tot, paris, gagnes = 100.0, 0.0, 0, 0
    for i in range(start_idx, end_idx):
        row = df_sub.iloc[i]
        h, aw, ftr = row["HomeTeam"], row["AwayTeam"], row["FTR"]
        if ftr not in ("H", "D", "A"):
            continue
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        p1, pn, p2, _ = _tony_v2_raw(df_sub.iloc[:i], h, aw, params)
        cands = [("H", p1 * 100.0, 1.0 / max(0.01, p1), c1_o), ("D", pn * 100.0, 1.0 / max(0.01, pn), cn_o), ("A", p2 * 100.0, 1.0 / max(0.01, p2), c2_o)]
        top_side, top_p, c_th, c_re = max(cands, key=lambda x: x[1])
        if top_p >= PROB_MIN_PCT and COTE_MIN <= c_re <= COTE_MAX and cap > 1.0:
            cr_safe = max(1.01, c_re)
            m = min(cap, ((cap / 20.0) / (cr_safe - 1.0)) * (float(c_th) / cr_safe))
            paris += 1
            mise_tot += m
            if ftr == top_side:
                gagnes += 1
                cap += m * (cr_safe - 1.0)
            else:
                cap -= m

    if real_matches:
        for rm in real_matches:
            eq1, eq2, ftr_r, c3_r = rm["eq1"], rm["eq2"], rm["ftr"], rm["c3"]
            m_hist = df_sub[(df_sub["HomeTeam"] == eq1) & (df_sub["AwayTeam"] == eq2)]
            cut = int(m_hist.index[-1]) if not m_hist.empty else len(df_sub)
            if cut < 15:
                continue
            p1, pn, p2, _ = _tony_v2_raw(df_sub.iloc[:cut], eq1, eq2, params)
            cands_r = [("H", p1 * 100.0, 1.0 / max(0.01, p1), c3_r[0]), ("D", pn * 100.0, 1.0 / max(0.01, pn), c3_r[1]), ("A", p2 * 100.0, 1.0 / max(0.01, p2), c3_r[2])]
            top_s, top_pr, c_th_r, c_re_r = max(cands_r, key=lambda x: x[1])
            if top_pr >= PROB_MIN_PCT and COTE_MIN <= c_re_r <= COTE_MAX and cap > 1.0:
                cr_s = max(1.01, c_re_r)
                m_r = min(cap, ((cap / 20.0) / (cr_s - 1.0)) * (float(c_th_r) / cr_s)) * 2.0
                paris += 1
                mise_tot += m_r
                if ftr_r == top_s:
                    gagnes += 1
                    cap += m_r * (cr_s - 1.0)
                else:
                    cap -= m_r

    if paris < 3:
        return -15.0, 0.0, paris
    roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0
    wr = (gagnes / paris) * 100.0
    reg_pen = abs(params[2] - 1.0) * 6.0 + abs(params[3] - 0.94) * 10.0 + abs(params[4] - 0.25) * 5.0
    score = roi + (wr - 50.0) * 0.45 - reg_pen
    return score, round(roi, 1), paris

def _extract_real_league_bets(db: dict, league_code: str, df_league: pd.DataFrame = None) -> list:
    if not isinstance(db, dict) or not league_code:
        return []
    out = []
    for k, u in db.items():
        if k == "_v4_meta" or not isinstance(u, dict):
            continue
        for p in (u.get("paris") or []):
            if not isinstance(p, dict) or str(p.get("Code", "")) != str(league_code):
                continue
            st_p = str(p.get("Statut", ""))
            if not any(x in st_p for x in ("✅", "Gagné", "❌", "Perdu")):
                continue
            c3 = p.get("Cotes3")
            if not (isinstance(c3, (list, tuple)) and len(c3) >= 3):
                continue
            clean = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
            if " vs " not in clean:
                continue
            eq1, eq2 = [x.strip() for x in clean.split(" vs ", 1)]
            ftr = ""
            if isinstance(df_league, pd.DataFrame) and not df_league.empty:
                m_row = df_league[(df_league["HomeTeam"] == eq1) & (df_league["AwayTeam"] == eq2)]
                if not m_row.empty:
                    cand_ftr = str(m_row.iloc[-1].get("FTR", "")).strip()
                    if cand_ftr in ("H", "D", "A"):
                        ftr = cand_ftr
            if ftr not in ("H", "D", "A") and ("✅" in st_p or "Gagné" in st_p):
                prono = str(p.get("Pronostic", ""))
                if "(1)" in prono or f"Victoire {eq1}" in prono:
                    ftr = "H"
                elif "(2)" in prono or f"Victoire {eq2}" in prono:
                    ftr = "A"
                elif "(N)" in prono or "Nul" in prono or "Draw" in prono:
                    ftr = "D"
            if ftr in ("H", "D", "A"):
                out.append({"eq1": eq1, "eq2": eq2, "ftr": ftr, "c3": [float(c3[0]), float(c3[1]), float(c3[2])]})
    return out

def evolve_tony_v2(df: pd.DataFrame, seed_params=None, n_iter: int = 28, n_gen_evo: int = 12, db: dict = None, league_code: str = "", seed: int = 42) -> tuple:
    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(220).reset_index(drop=True)
    if len(sub) < 55:
        fb = tuple(seed_params) if (seed_params and len(seed_params) == 6) else _DEF_TONY_V2
        return fb, 0.0, 0

    has_odds = {"B365H", "B365D", "B365A"}.issubset(sub.columns)
    real_bets = _extract_real_league_bets(db, league_code, sub)
    rng = np.random.default_rng(seed)

    pop = [list(_DEF_TONY_V2)]
    if seed_params and len(seed_params) == 6:
        pop.append([int(round(seed_params[0])), int(round(seed_params[1])), float(seed_params[2]), float(seed_params[3]), float(seed_params[4]), float(seed_params[5])])

    pop_size = max(14, int(n_iter))
    while len(pop) < pop_size:
        pop.append([
            int(rng.integers(8, 17)),
            int(rng.integers(4, 9)),
            round(float(np.clip(rng.normal(1.0, 0.15), 0.50, 1.30)), 3),
            round(float(np.clip(rng.normal(0.94, 0.04), 0.85, 1.00)), 3),
            round(float(np.clip(rng.normal(0.25, 0.12), 0.00, 0.55)), 3),
            round(float(np.clip(rng.normal(0.50, 0.25), 0.00, 1.50)), 3),
        ])

    start_tr = 35
    split_idx = start_tr + int((len(sub) - start_tr) * 0.70)
    cache_sc = {}

    def _tr_score(ind):
        k = (int(ind[0]), int(ind[1]), round(float(ind[2]), 3), round(float(ind[3]), 3), round(float(ind[4]), 3), round(float(ind[5]), 3))
        if k not in cache_sc:
            cache_sc[k] = _eval_v2_candidate(sub, start_tr, split_idx, k, has_odds, real_bets)[0]
        return cache_sc[k]

    for _ in range(max(1, int(n_gen_evo))):
        scored = sorted([(_tr_score(ind), ind) for ind in pop], key=lambda x: x[0], reverse=True)
        elites = [list(ind) for _, ind in scored[:4]]
        next_pop = [list(e) for e in elites]
        if list(_DEF_TONY_V2) not in next_pop:
            next_pop.append(list(_DEF_TONY_V2))

        while len(next_pop) < pop_size:
            p1_e = elites[int(rng.integers(0, len(elites)))]
            p2_e = elites[int(rng.integers(0, len(elites)))]
            ch = [p1_e[j] if rng.random() < 0.5 else p2_e[j] for j in range(6)]
            if rng.random() < 0.45:
                ch[0] = int(np.clip(ch[0] + int(rng.choice([-2, -1, 1, 2])), 8, 16))
            if rng.random() < 0.45:
                ch[1] = int(np.clip(ch[1] + int(rng.choice([-1, 1])), 4, 8))
            if rng.random() < 0.60:
                ch[2] = round(float(np.clip(ch[2] + rng.normal(0.0, 0.06), 0.50, 1.30)), 3)
            if rng.random() < 0.60:
                ch[3] = round(float(np.clip(ch[3] + rng.normal(0.0, 0.02), 0.85, 1.00)), 3)
            if rng.random() < 0.60:
                ch[4] = round(float(np.clip(ch[4] + rng.normal(0.0, 0.06), 0.00, 0.55)), 3)
            if rng.random() < 0.60:
                ch[5] = round(float(np.clip(ch[5] + rng.normal(0.0, 0.12), 0.00, 1.50)), 3)
            next_pop.append(ch)
        pop = next_pop

    scored_final = sorted([(_tr_score(ind), ind) for ind in pop], key=lambda x: x[0], reverse=True)
    top_pool = [ind for _, ind in scored_final[:5]]
    if list(_DEF_TONY_V2) not in top_pool:
        top_pool.append(list(_DEF_TONY_V2))

    best_c, best_val_sc, best_roi, best_p = list(_DEF_TONY_V2), -999.0, 0.0, 0
    for c in top_pool:
        sc_v, roi_v, p_v = _eval_v2_candidate(sub, split_idx, len(sub), c, has_odds, real_bets)
        if sc_v > best_val_sc:
            best_val_sc, best_c, best_roi, best_p = sc_v, c, roi_v, p_v

    res_t = (int(round(best_c[0])), int(round(best_c[1])), round(float(best_c[2]), 3), round(float(best_c[3]), 3), round(float(best_c[4]), 3), round(float(best_c[5]), 3))
    return res_t, best_roi, best_p

@st.cache_data(ttl=3600, show_spinner=False)
def _evolve_tony_cached(df_hash: str, sub: pd.DataFrame):
    g, _, _ = evolve_tony_v2(sub, n_iter=22, n_gen_evo=8)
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
    if tony_params and len(tony_params) >= 6:
        p_use = tony_params
    else:
        dh = f"tv2_{len(sub)}_{sub.iloc[-1]['HomeTeam']}_{sub.iloc[-1]['AwayTeam']}"
        p_use = _evolve_tony_cached(dh, sub)

    p1, pn, p2, det = _tony_v2_raw(sub, eq1, eq2, p_use)
    ct1 = round(1.0 / max(0.01, p1), 2)
    ctn = round(1.0 / max(0.01, pn), 2)
    ct2 = round(1.0 / max(0.01, p2), 2)

    def _stake(prob: float, odd: float) -> tuple:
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
    

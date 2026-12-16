import re
import numpy as np
import pandas as pd
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

DEF_TONY_V2 = (11, 6, 1.00, 1.00)

def count_vnd(sub: pd.DataFrame, team: str) -> tuple[int, int, int]:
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

def tony_v2_raw(sub: pd.DataFrame, eq1: str, eq2: str, params) -> tuple[float, float, float, dict]:
    n_gen = int(round(max(8, min(16, params[0]))))
    n_loc = int(round(max(4, min(8, params[1]))))
    w_ter = float(max(0.50, min(1.30, params[2])))
    w_nul = float(max(0.80, min(1.25, params[3])))

    g1_df = sub[(sub["HomeTeam"] == eq1) | (sub["AwayTeam"] == eq1)].tail(n_gen)
    g2_df = sub[(sub["HomeTeam"] == eq2) | (sub["AwayTeam"] == eq2)].tail(n_gen)
    v1, n1, d1 = count_vnd(g1_df, eq1)
    v2, n2, d2 = count_vnd(g2_df, eq2)

    dom1_df = sub[sub["HomeTeam"] == eq1].tail(n_loc)
    ext2_df = sub[sub["AwayTeam"] == eq2].tail(n_loc)
    vd1, nd1, dd1 = count_vnd(dom1_df, eq1)
    ve2, ne2, de2 = count_vnd(ext2_df, eq2)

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

def _extract_real_league_bets(db: dict, league_code: str) -> list:
    if not isinstance(db, dict) or not league_code:
        return []
    out = []
    for k, u_val in db.items():
        if str(k).startswith("_") or not isinstance(u_val, dict):
            continue
        for p in (u_val.get("paris") or []):
            if not isinstance(p, dict) or str(p.get("Code", "")) != str(league_code):
                continue
            st_p = str(p.get("Statut", ""))
            if not any(x in st_p for x in ("✅", "Gagné", "❌", "Perdu")):
                continue
            c3 = p.get("Cotes3")
            if not isinstance(c3, (list, tuple)) or len(c3) < 3:
                continue
            clean_m = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
            if " vs " not in clean_m:
                continue
            eq1, eq2 = [x.strip() for x in clean_m.split(" vs ", 1)]
            out.append((eq1, eq2, float(c3[0]), float(c3[1]), float(c3[2])))
    return out

def _eval_tony_candidate(df_sub: pd.DataFrame, start_idx: int, end_idx: int, params, has_odds: bool, real_bets: list = None) -> tuple[float, float, int]:
    cap, mise_tot, paris, gagnes = 100.0, 0.0, 0, 0
    for i in range(start_idx, end_idx):
        row = df_sub.iloc[i]
        h, aw, ftr = row["HomeTeam"], row["AwayTeam"], row["FTR"]
        if ftr not in ("H", "D", "A"):
            continue
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        p1, pn, p2, _ = tony_v2_raw(df_sub.iloc[:i], h, aw, params)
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

    real_bonus = 0.0
    if real_bets:
        for eq1, eq2, c1_r, cn_r, c2_r in real_bets:
            m_hist = df_sub[(df_sub["HomeTeam"] == eq1) & (df_sub["AwayTeam"] == eq2)]
            if m_hist.empty:
                continue
            cut = int(m_hist.index[-1])
            ftr_r = str(m_hist.iloc[-1].get("FTR", ""))
            if ftr_r in ("H", "D", "A") and cut >= 15:
                p1, pn, p2, _ = tony_v2_raw(df_sub.iloc[:cut], eq1, eq2, params)
                top_side, top_p, c_re = max([("H", p1 * 100.0, c1_r), ("D", pn * 100.0, cn_r), ("A", p2 * 100.0, c2_r)], key=lambda x: x[1])
                if top_p >= PROB_MIN_PCT and COTE_MIN <= c_re <= COTE_MAX:
                    real_bonus += 6.0 if ftr_r == top_side else -4.0

    if paris < 3:
        return -15.0 + real_bonus, 0.0, paris
    roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0
    wr = (gagnes / paris) * 100.0
    reg_pen = abs(params[2] - 1.0) * 8.0 + abs(params[3] - 1.0) * 6.0
    return roi + (wr - 50.0) * 0.4 - reg_pen + real_bonus, round(roi, 1), paris

def evolve_tony_v2(df: pd.DataFrame, seed_params=None, n_iter: int = 24, n_gen_evo: int = 10, seed: int = 42, db=None, league_code: str = None) -> tuple[tuple, float, int]:
    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(220).reset_index(drop=True)
    if len(sub) < 55:
        fb = tuple(seed_params) if (seed_params and len(seed_params) == 4) else DEF_TONY_V2
        return fb, 0.0, 0

    has_odds = {"B365H", "B365D", "B365A"}.issubset(sub.columns)
    real_bets = _extract_real_league_bets(db, league_code)
    rng = np.random.default_rng(seed)
    pop = [list(DEF_TONY_V2)]
    if seed_params and len(seed_params) == 4:
        pop.append([int(round(seed_params[0])), int(round(seed_params[1])), float(seed_params[2]), float(seed_params[3])])

    pop_size = max(12, int(n_iter))
    while len(pop) < pop_size:
        pop.append([int(rng.integers(8, 17)), int(rng.integers(4, 9)), round(float(np.clip(rng.normal(1.0, 0.16), 0.50, 1.30)), 3), round(float(np.clip(rng.normal(1.0, 0.10), 0.80, 1.25)), 3)])

    start_tr = 35
    split_idx = start_tr + int((len(sub) - start_tr) * 0.70)
    cache_scores = {}

    def _get_tr_score(ind):
        key = (int(ind[0]), int(ind[1]), round(float(ind[2]), 3), round(float(ind[3]), 3))
        if key not in cache_scores:
            cache_scores[key] = _eval_tony_candidate(sub, start_tr, split_idx, key, has_odds, real_bets)[0]
        return cache_scores[key]

    for _ in range(max(1, int(n_gen_evo))):
        scored = sorted([(_get_tr_score(ind), ind) for ind in pop], key=lambda x: x[0], reverse=True)
        elites = [list(ind) for _, ind in scored[:4]]
        next_pop = [list(e) for e in elites]
        if list(DEF_TONY_V2) not in next_pop:
            next_pop.append(list(DEF_TONY_V2))
        while len(next_pop) < pop_size:
            p1_e, p2_e = elites[int(rng.integers(0, len(elites)))], elites[int(rng.integers(0, len(elites)))]
            child = [p1_e[j] if rng.random() < 0.5 else p2_e[j] for j in range(4)]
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
    if list(DEF_TONY_V2) not in top_pool:
        top_pool.append(list(DEF_TONY_V2))

    best_c, best_val_score, best_roi, best_p = list(DEF_TONY_V2), -999.0, 0.0, 0
    for c in top_pool:
        sc_val, roi_val, p_val = _eval_tony_candidate(sub, split_idx, len(sub), c, has_odds, real_bets)
        if sc_val > best_val_score:
            best_val_score, best_c, best_roi, best_p = sc_val, c, roi_val, p_val

    return (int(round(best_c[0])), int(round(best_c[1])), round(float(best_c[2]), 3), round(float(best_c[3]), 3)), best_roi, best_p
      

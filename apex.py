import math
import numpy as np
from symbolic_gp import _rand_tree, tree_size, eval_tree, mutate_tree, crossover_tree, extract_match_features
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

DEFAULT_GP_CFG = {
    "mode": "symbolic_gp_sym",
    "tree_win": ["-", ["+", "v1", "d2"], "vd1"],
    "tree_d": ["*", ["+", "n1", "n2"], "0.5"],
    "home_bias": 0.25,
}

def _mirror_env(env: dict) -> dict:
    return {
        "v1": env["v2"], "n1": env["n2"], "d1": env["d2"],
        "v2": env["v1"], "n2": env["n1"], "d2": env["d1"],
        "vd1": env["ve2"], "ve2": env["vd1"],
        "gf1": env["gf2"], "ga1": env["ga2"],
        "gf2": env["gf1"], "ga2": env["ga1"],
    }

def _scores_to_probs(sh: float, sd: float, sa: float) -> tuple[float, float, float]:
    vals = [max(-8.0, min(8.0, float(x))) for x in (sh, sd, sa)]
    exps = [math.exp(v * 0.45) for v in vals]
    tot = max(1e-6, sum(exps))
    return exps[0] / tot, exps[1] / tot, exps[2] / tot

def _eval_pair(cfg: dict, env: dict, env_m: dict) -> tuple[float, float, float]:
    tw = cfg.get("tree_win", DEFAULT_GP_CFG["tree_win"])
    td = cfg.get("tree_d", DEFAULT_GP_CFG["tree_d"])
    hb = float(cfg.get("home_bias", 0.25))
    sh = eval_tree(tw, env) + hb
    sa = eval_tree(tw, env_m)
    sd = eval_tree(td, env)
    return _scores_to_probs(sh, sd, sa)

def predict_v7_apex(df, home_team, away_team, darwin_genes=None, quant_params=None, apex_params=None, pre_v5=None, pre_v6=None):
    if df is None or len(df) < 10 or not home_team or not away_team:
        return None
    cfg = apex_params if (isinstance(apex_params, dict) and apex_params.get("mode") == "symbolic_gp_sym") else DEFAULT_GP_CFG
    env = extract_match_features(df, home_team, away_team)
    p1, pn, p2 = _eval_pair(cfg, env, _mirror_env(env))
    lam_h = round(max(0.4, min(3.5, 1.35 + (p1 - p2) * 1.1)), 2)
    lam_a = round(max(0.4, min(3.5, 1.15 + (p2 - p1) * 1.1)), 2)
    return {
        "p1": round(p1, 4), "pn": round(pn, 4), "p2": round(p2, 4),
        "lam_h": lam_h, "lam_a": lam_a,
        "w_d": round(float(tree_size(cfg.get("tree_win", []))) / 20.0, 2),
        "consensus": round(max(p1, pn, p2), 2),
        "rest_days": (None, None),
    }

def _build_gp_cache(df) -> list:
    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(160).reset_index(drop=True)
    has_odds = {"B365H", "B365D", "B365A"}.issubset(sub.columns)
    cache = []
    for i in range(35, len(sub)):
        row = sub.iloc[i]
        if row["FTR"] not in ("H", "D", "A"):
            continue
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        env = extract_match_features(sub.iloc[:i], row["HomeTeam"], row["AwayTeam"])
        cache.append((row["FTR"], c1_o, cn_o, c2_o, env, _mirror_env(env)))
    return cache

def _score_gp_cache(ind: dict, cache: list) -> tuple[float, float, int]:
    cap, mise_tot, paris, gagnes = 100.0, 0.0, 0, 0
    for ftr, c1_o, cn_o, c2_o, env, env_m in cache:
        p1, pn, p2 = _eval_pair(ind, env, env_m)
        side, top_p, c_th, c_re = max([("H", p1 * 100.0, 1.0 / max(0.01, p1), c1_o), ("D", pn * 100.0, 1.0 / max(0.01, pn), cn_o), ("A", p2 * 100.0, 1.0 / max(0.01, p2), c2_o)], key=lambda x: x[1])
        if top_p >= PROB_MIN_PCT and COTE_MIN <= c_re <= COTE_MAX and cap > 1.0:
            cr_s = max(1.01, c_re)
            m = min(cap, ((cap / 20.0) / (cr_s - 1.0)) * (c_th / cr_s))
            paris += 1; mise_tot += m
            if ftr == side:
                gagnes += 1; cap += m * (cr_s - 1.0)
            else:
                cap -= m
    if paris < 3:
        return -25.0, 0.0, paris
    roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0
    wr = (gagnes / paris) * 100.0
    bloat_pen = 0.40 * (tree_size(ind["tree_win"]) + tree_size(ind["tree_d"]))
    return roi + (wr - 50.0) * 0.35 - bloat_pen, round(roi, 1), paris

def eval_apex_on_df(cfg: dict, df) -> tuple[float, int]:
    if df is None or len(df) < 55:
        return 0.0, 0
    _, roi, paris = _score_gp_cache(cfg, _build_gp_cache(df))
    return roi, paris

def evolve_apex(df, darwin_genes=None, quant_params=None, seed_apex=None, n_iter=45, migrant_pool=None):
    if df is None or len(df) < 55:
        fb = seed_apex if (isinstance(seed_apex, dict) and seed_apex.get("mode") == "symbolic_gp_sym") else dict(DEFAULT_GP_CFG)
        return fb, 0.0, 0

    cache = _build_gp_cache(df)
    rng = np.random.default_rng()
    is_eval_only = int(n_iter) <= 2

    if is_eval_only and isinstance(seed_apex, dict) and seed_apex.get("mode") == "symbolic_gp_sym":
        pop = [dict(seed_apex)]
    else:
        pop = [dict(DEFAULT_GP_CFG)]
        if isinstance(seed_apex, dict) and seed_apex.get("mode") == "symbolic_gp_sym":
            pop.append(dict(seed_apex))
        for m in (migrant_pool or [])[:4]:
            if isinstance(m, dict) and m.get("mode") == "symbolic_gp_sym":
                pop.append(dict(m))

    pop_sz = 1 if is_eval_only else max(16, min(32, int(n_iter)))
    while len(pop) < pop_sz:
        pop.append({
            "mode": "symbolic_gp_sym",
            "tree_win": _rand_tree(rng, 0, 3),
            "tree_d": _rand_tree(rng, 0, 2),
            "home_bias": round(float(np.clip(rng.normal(0.25, 0.25), -0.30, 0.90)), 3),
        })

    best_ind, best_sc, best_roi, best_p = dict(DEFAULT_GP_CFG), -999.0, 0.0, 0
    n_gens = 1 if is_eval_only else 8
    for _ in range(n_gens):
        scored = []
        for ind in pop:
            sc, r_i, p_i = _score_gp_cache(ind, cache)
            scored.append((sc, r_i, p_i, ind))
            if sc > best_sc:
                best_sc, best_roi, best_p, best_ind = sc, r_i, p_i, ind
        if is_eval_only:
            break
        scored.sort(key=lambda x: x[0], reverse=True)
        elites = [x[3] for x in scored[:4]]
        next_p = [dict(e) for e in elites]
        while len(next_p) < pop_sz:
            p1_e, p2_e = elites[int(rng.integers(0, len(elites)))], elites[int(rng.integers(0, len(elites)))]
            hb_c = 0.5 * (float(p1_e.get("home_bias", 0.25)) + float(p2_e.get("home_bias", 0.25))) + float(rng.normal(0.0, 0.08))
            next_p.append({
                "mode": "symbolic_gp_sym",
                "tree_win": mutate_tree(crossover_tree(p1_e["tree_win"], p2_e["tree_win"], rng), rng, 3),
                "tree_d": mutate_tree(crossover_tree(p1_e["tree_d"], p2_e["tree_d"], rng), rng, 2),
                "home_bias": round(float(np.clip(hb_c, -0.30, 0.90)), 3),
            })
        pop = next_p

    return best_ind, best_roi, best_p

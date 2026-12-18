import numpy as np
from genesis_v3_core import (
    _DEF_GENES_V3,
    _GENE_SCALES_V3,
    _pad_genes_v3,
    _extract_v3_features,
    _predict_v3_vectorized,
    _evaluate_v3_population,
)

def _build_v3_dataset(df_sub):
    feats, targets_idx, odds, elo_run = [], [], [], {}
    t_map = {'H': 0, 'D': 1, 'A': 2}
    start = max(15, len(df_sub) - 185)
    for i, r in df_sub.iterrows():
        c1o, cno, c2o = r.get('B365H', 2.25), r.get('B365D', 3.30), r.get('B365A', 3.10)
        if i >= start and r['FTR'] in t_map:
            feats.append(_extract_v3_features(df_sub.iloc[max(0, i - 40):i], r['HomeTeam'], r['AwayTeam'], elo_run, c1o, cno, c2o))
            targets_idx.append(t_map[r['FTR']])
            odds.append((c1o, cno, c2o))
        h, a = r['HomeTeam'], r['AwayTeam']
        eh, ea = elo_run.get(h, 1500.0), elo_run.get(a, 1500.0)
        exp_h = 1.0 / (1.0 + 10.0 ** ((ea - (eh + 65.0)) / 400.0))
        res_h = 1.0 if r['FTR'] == 'H' else (0.5 if r['FTR'] == 'D' else 0.0)
        elo_run[h] = eh + 24.0 * (res_h - exp_h)
        elo_run[a] = ea + 24.0 * ((1.0 - res_h) - (1.0 - exp_h))
    return feats, targets_idx, odds, elo_run

def evolve_genesis_v3(df, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=35, seed=42):
    df_sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(240).reset_index(drop=True)
    rng = np.random.default_rng(seed)
    pop = rng.normal(loc=list(_DEF_GENES_V3), scale=_GENE_SCALES_V3, size=(n_pop, 12))
    seeded = 0
    if seed_genes is not None and len(seed_genes) >= 11:
        pop[0] = _pad_genes_v3(seed_genes); seeded += 1
    if migrant_pool:
        for mg in migrant_pool:
            if len(mg) >= 11 and seeded < n_pop - 5:
                pop[seeded] = _pad_genes_v3(mg); seeded += 1

    feats, targets_idx, odds, _ = _build_v3_dataset(df_sub)
    if len(feats) < 35:
        return tuple(float(x) for x in _pad_genes_v3(seed_genes)), 0.0, 0

    feats_arr, targets_arr, odds_arr = np.array(feats, float), np.array(targets_idx, int), np.array(odds, float)
    split = int(len(feats_arr) * 0.75)
    f_tr, t_tr, o_tr = feats_arr[:split], targets_arr[:split], odds_arr[:split]
    f_val, t_val, o_val = feats_arr[split:], targets_arr[split:], odds_arr[split:]

    fitness, _ = _evaluate_v3_population(pop, f_tr, t_tr, o_tr)
    stagnation, prev_best = 0, float(np.max(fitness))

    for _ in range(n_gen):
        best_idx = int(np.argmax(fitness))
        best_ind, cur_best = pop[best_idx], float(fitness[best_idx])
        stagnation = stagnation + 1 if (cur_best - prev_best) < 1e-4 else 0
        prev_best = cur_best
        F = min(0.95, 0.55 + 0.04 * stagnation)

        trials = np.empty_like(pop)
        trials[0] = best_ind.copy()
        for i in range(1, n_pop):
            idxs = [x for x in range(n_pop) if x != i and x != best_idx]
            r1, r2 = rng.choice(idxs, size=2, replace=False)
            mutant = best_ind + F * (pop[r1] - pop[r2])
            cross = rng.random(12) < 0.75
            cross[rng.integers(0, 12)] = True
            trial = np.where(cross, mutant, pop[i])
            trial[0], trial[5] = np.clip(trial[0], 0.50, 2.50), np.clip(trial[5], 0.50, 2.50)
            trial[10], trial[11] = np.clip(trial[10], -0.02, 0.14), np.clip(trial[11], -0.18, 0.18)
            trials[i] = trial

        trial_fit, _ = _evaluate_v3_population(trials, f_tr, t_tr, o_tr)
        imp = trial_fit > fitness
        pop[imp], fitness[imp] = trials[imp], trial_fit[imp]

    candidates = pop[np.argsort(fitness)[-8:]]
    val_fit, _ = _evaluate_v3_population(candidates, f_val, t_val, o_val)
    champ = candidates[int(np.argmax(val_fit))]
    _, full_stats = _evaluate_v3_population(champ[None, :], feats_arr, targets_arr, odds_arr)
    return tuple(round(float(x), 4) for x in champ.tolist()), round(float(full_stats[0][0]), 1), int(full_stats[0][1])

def predict_v9_genesis_v3(df, eq1, eq2, c1=2.25, cn=3.30, c2=3.10, genesis_genes=None, migrant_pool=None):
    sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(240).reset_index(drop=True)
    if len(sub) < 35:
        return {"p1": 0.40, "pn": 0.30, "p2": 0.30, "lam_h": 1.3, "lam_a": 1.1, "edge_gate": 1.12}

    _, _, _, elo_dict = _build_v3_dataset(sub)
    if genesis_genes and len(genesis_genes) >= 11:
        g_use = _pad_genes_v3(genesis_genes)
    else:
        g_best, _, _ = evolve_genesis_v3(sub, migrant_pool=migrant_pool, n_pop=30, n_gen=20)
        g_use = _pad_genes_v3(g_best)

    feat = np.array([_extract_v3_features(sub, eq1, eq2, elo_dict, float(c1), float(cn), float(c2))], dtype=float)
    probs, l1, l2 = _predict_v3_vectorized(g_use[None, :], feat)
    pv, pn, pd_p = probs[0, 0]
    return {"p1": float(pv) / 100.0, "pn": float(pn) / 100.0, "p2": float(pd_p) / 100.0, "lam_h": float(l1[0, 0]), "lam_a": float(l2[0, 0]), "edge_gate": float(np.clip(1.08 + g_use[10], 1.05, 1.22))}


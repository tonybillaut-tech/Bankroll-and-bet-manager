import numpy as np
from genesis_v2 import _evolve_adaptive
from genesis_v3 import (
    _DEF_GENES_V3,
    _GENE_SCALES_V3,
    _pad_genes_v3,
    _extract_v3_features,
    _evaluate_v3_population,
    evolve_genesis_v3,
)

_DEF_GENES = (1.35, 0.35, 1.35, 0.35, 1.25, 0.25, 0.25, 1.00, 0.45, 0.45, 0.04)

def _evolve_v3_with_hist(df, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=35, seed=42, progress_cb=None):
    df_sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(240).reset_index(drop=True)
    rng = np.random.default_rng(seed)

    pop = rng.normal(loc=list(_DEF_GENES_V3), scale=_GENE_SCALES_V3, size=(n_pop, 12))
    seeded = 0
    if seed_genes is not None and len(seed_genes) in (11, 12):
        pop[0] = _pad_genes_v3(seed_genes)
        seeded += 1
    if migrant_pool:
        for mg in migrant_pool:
            if len(mg) in (11, 12) and seeded < n_pop - 5:
                pop[seeded] = _pad_genes_v3(mg)
                seeded += 1

    feats, targets_idx, odds = [], [], []
    elo_run = {}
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

    if len(feats) < 35:
        fb = tuple(float(x) for x in _pad_genes_v3(seed_genes))
        return fb, 0.0, 0, 0.0, [], []

    feats_arr = np.array(feats, dtype=float)
    targets_arr = np.array(targets_idx, dtype=int)
    odds_arr = np.array(odds, dtype=float)

    split = int(len(feats_arr) * 0.75)
    f_tr, t_tr, o_tr = feats_arr[:split], targets_arr[:split], odds_arr[:split]
    f_val, t_val, o_val = feats_arr[split:], targets_arr[split:], odds_arr[split:]

    fitness, stats_tr = _evaluate_v3_population(pop, f_tr, t_tr, o_tr)
    stagnation = 0
    prev_best = float(np.max(fitness))
    hist_fit, hist_roi = [], []

    for gen_i in range(n_gen):
        best_idx = int(np.argmax(fitness))
        best_ind = pop[best_idx]
        cur_best = float(fitness[best_idx])

        hist_fit.append(round(cur_best, 4))
        hist_roi.append(round(float(stats_tr[best_idx][0]), 1))

        if progress_cb is not None:
            try:
                progress_cb(gen_i + 1, n_gen)
            except Exception:
                pass

        stagnation = stagnation + 1 if (cur_best - prev_best) < 1e-4 else 0
        prev_best = cur_best

        F = min(0.95, 0.55 + 0.04 * stagnation)
        CR = 0.75

        trials = np.empty_like(pop)
        trials[0] = best_ind.copy()

        for i in range(1, n_pop):
            idxs = [x for x in range(n_pop) if x != i and x != best_idx]
            r1, r2 = rng.choice(idxs, size=2, replace=False)
            mutant = best_ind + F * (pop[r1] - pop[r2])
            cross = rng.random(12) < CR
            cross[rng.integers(0, 12)] = True
            trial = np.where(cross, mutant, pop[i])

            trial[0] = np.clip(trial[0], 0.50, 2.50)
            trial[5] = np.clip(trial[5], 0.50, 2.50)
            trial[10] = np.clip(trial[10], -0.02, 0.14)
            trial[11] = np.clip(trial[11], -0.18, 0.18)
            trials[i] = trial

        trial_fit, trial_stats = _evaluate_v3_population(trials, f_tr, t_tr, o_tr)
        improved = trial_fit > fitness
        pop[improved] = trials[improved]
        fitness[improved] = trial_fit[improved]
        for k in np.where(improved)[0]:
            stats_tr[k] = trial_stats[k]

    top_k_idx = np.argsort(fitness)[-8:]
    candidates = pop[top_k_idx]
    val_fit, _ = _evaluate_v3_population(candidates, f_val, t_val, o_val)
    champ = candidates[int(np.argmax(val_fit))]

    full_fit, full_stats = _evaluate_v3_population(champ[None, :], feats_arr, targets_arr, odds_arr)
    best_g = tuple(round(float(x), 4) for x in champ.tolist())
    best_roi, best_p, _ = full_stats[0]
    return best_g, round(float(best_roi), 1), int(best_p), float(full_fit[0]), hist_fit, hist_roi

def evolve_genesis(df, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=35, seed=42, mode=None):
    from genesis import EVOLUTION_MODE, _build_initial_pop_and_dataset, _evolve_classic
    active_mode = mode or EVOLUTION_MODE

    if active_mode == "v9_v3":
        return evolve_genesis_v3(df, seed_genes=seed_genes, migrant_pool=migrant_pool, n_pop=n_pop, n_gen=n_gen, seed=seed)

    df_sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(220).reset_index(drop=True)
    rng = np.random.default_rng(seed)
    pop_init, feats, targets, odds = _build_initial_pop_and_dataset(df_sub, seed_genes, migrant_pool, n_pop, rng)

    if len(feats) < 25:
        fb = tuple(float(x) for x in seed_genes) if (seed_genes and len(seed_genes) == 11) else _DEF_GENES
        return fb, 0.0, 0

    if active_mode == "v9_classic":
        g, roi, p, _ = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        return g, roi, p

    elif active_mode == "ab_test":
        g_c, roi_c, p_c, fit_c = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        g_a, roi_a, p_a, fit_a = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        winner = "V9.1 Adaptive" if fit_a >= fit_c else "V9.0 Classic"
        print(f"[GENESIS A/B] Classic: Fit={fit_c:.4f} (ROI {roi_c}%, {p_c}p) | Adaptive: Fit={fit_a:.4f} (ROI {roi_a}%, {p_a}p) -> Winner: {winner}")
        return (g_a, roi_a, p_a) if fit_a >= fit_c else (g_c, roi_c, p_c)

    elif active_mode == "abc_test":
        g_c, roi_c, p_c, fit_c = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        g_a, roi_a, p_a, fit_a = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        g_3, roi_3, p_3, fit_3, _, _ = _evolve_v3_with_hist(df, seed_genes=seed_genes, migrant_pool=migrant_pool, n_pop=n_pop, n_gen=n_gen, seed=seed)
        scores = [("V9.0 Classic", fit_c, (g_c[:11], roi_c, p_c)), ("V9.1 Adaptive", fit_a, (g_a[:11], roi_a, p_a)), ("Genesis V3", fit_3, (g_3[:11], roi_3, p_3))]
        best_name, _, best_res = max(scores, key=lambda x: x[1])
        print(f"[GENESIS A/B/C] Classic: {fit_c:.4f} | Adaptive: {fit_a:.4f} | V3: {fit_3:.4f} -> Winner: {best_name}")
        return best_res

    else:
        g, roi, p, _ = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        return g, roi, p

def run_ab_benchmark(df, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=35, seed=42, progress_cb=None):
    from genesis import _build_initial_pop_and_dataset, _evolve_classic
    df_sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(220).reset_index(drop=True)
    rng = np.random.default_rng(seed)

    # Normalise les migrants à 11 gènes pour V9.0 et V9.1, et garde 11/12 gènes pour V3
    migrants_11 = [tuple(m[:11]) for m in (migrant_pool or []) if len(m) >= 11]
    seed_11 = tuple(seed_genes[:11]) if (seed_genes and len(seed_genes) >= 11) else None

    pop_init, feats, targets, odds = _build_initial_pop_and_dataset(df_sub, seed_11, migrants_11, n_pop, rng)

    if len(feats) < 25:
        fb = seed_11 if seed_11 else _DEF_GENES
        fb3 = tuple(float(x) for x in _pad_genes_v3(seed_genes))
        return {
            "Classic (V9.0)": {"Fitness": 0.0, "ROI (%)": 0.0, "Paris": 0, "Genes": fb, "hist_fit": [], "hist_roi": []},
            "Adaptive (V9.1)": {"Fitness": 0.0, "ROI (%)": 0.0, "Paris": 0, "Genes": fb, "hist_fit": [], "hist_roi": []},
            "Genesis V3 (DE+DC)": {"Fitness": 0.0, "ROI (%)": 0.0, "Paris": 0, "Genes": fb3, "hist_fit": [], "hist_roi": []}
        }

    g_c, roi_c, p_c, fit_c, h_fc, h_rc = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=progress_cb, return_hist=True)
    g_a, roi_a, p_a, fit_a, h_fa, h_ra = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=progress_cb, return_hist=True)
    g_3, roi_3, p_3, fit_3, h_f3, h_r3 = _evolve_v3_with_hist(df, seed_genes=seed_genes, migrant_pool=migrant_pool, n_pop=n_pop, n_gen=n_gen, seed=seed, progress_cb=progress_cb)

    # Alimente dynamiquement la réserve de migrants si une liste mutable est fournie
    if isinstance(migrant_pool, list):
        best_overall = max(
            [(fit_c, g_c), (fit_a, g_a), (fit_3, g_3)],
            key=lambda x: x[0]
        )[1]
        if best_overall not in migrant_pool:
            migrant_pool.append(best_overall)
            if len(migrant_pool) > 12:
                migrant_pool.pop(0)

    return {
        "Classic (V9.0)": {"Fitness": round(fit_c, 4), "ROI (%)": roi_c, "Paris": p_c, "Genes": g_c, "hist_fit": h_fc, "hist_roi": h_rc},
        "Adaptive (V9.1)": {"Fitness": round(fit_a, 4), "ROI (%)": roi_a, "Paris": p_a, "Genes": g_a, "hist_fit": h_fa, "hist_roi": h_ra},
        "Genesis V3 (DE+DC)": {"Fitness": round(fit_3, 4), "ROI (%)": roi_3, "Paris": p_3, "Genes": g_3, "hist_fit": h_f3, "hist_roi": h_r3}
        }
                                                     

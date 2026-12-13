import math
import numpy as np
import streamlit as st

_DEF_GENES_V3 = (1.35, 0.35, 1.35, 0.35, 1.25, 0.25, 0.25, 1.00, 0.45, 0.45, 0.04, -0.05)
_GENE_SCALES_V3 = np.array([0.12, 0.06, 0.12, 0.06, 0.12, 0.06, 0.06, 0.12, 0.08, 0.08, 0.02, 0.04])
_FACTORIALS = np.array([math.factorial(i) for i in range(7)], dtype=float)

def _pad_genes_v3(g):
    if g is None:
        return np.array(_DEF_GENES_V3, dtype=float)
    arr = list(g)
    if len(arr) == 11:
        arr.append(-0.05)
    if len(arr) == 12:
        return np.array(arr, dtype=float)
    return np.array(_DEF_GENES_V3, dtype=float)

def _extract_v3_features(df_hist, eq1, eq2, elo_dict, c1=2.25, cn=3.30, c2=3.10):
    eh = elo_dict.get(eq1, 1500.0)
    ea = elo_dict.get(eq2, 1500.0)
    elo_diff = (eh - ea) / 400.0

    def _stats(sub, is_h):
        if len(sub) == 0:
            return 1.35, 1.35, 0.0
        pts, gf, ga = 0.0, 0.0, 0.0
        for _, r in sub.iterrows():
            hg, ag = r.get('FTHG', 0), r.get('FTAG', 0)
            if math.isnan(hg) or math.isnan(ag):
                continue
            g_for = hg if is_h else ag
            g_ag = ag if is_h else hg
            gf += g_for
            ga += g_ag
            pts += 3.0 if g_for > g_ag else (1.0 if g_for == g_ag else 0.0)
        n = max(1, len(sub))
        return pts / n, gf / n, ga / n

    g_h = df_hist[(df_hist['HomeTeam'] == eq1) | (df_hist['AwayTeam'] == eq1)].tail(6)
    g_a = df_hist[(df_hist['HomeTeam'] == eq2) | (df_hist['AwayTeam'] == eq2)].tail(6)
    f_h, gf_h, ga_h = _stats(g_h, True)
    f_a, gf_a, ga_a = _stats(g_a, False)

    h_h = df_hist[df_hist['HomeTeam'] == eq1].tail(5)
    a_a = df_hist[df_hist['AwayTeam'] == eq2].tail(5)
    _, h_gf, h_ga = _stats(h_h, True)
    _, a_gf, a_ga = _stats(a_a, False)

    p_imp_h = 1.0 / max(1.01, c1)
    p_imp_d = 1.0 / max(1.01, cn)
    p_imp_a = 1.0 / max(1.01, c2)
    s_imp = p_imp_h + p_imp_d + p_imp_a
    mkt_gap = (p_imp_h - p_imp_a) / s_imp

    return (elo_diff, f_h - f_a, (gf_h + h_gf) / 2.0, (ga_h + h_ga) / 2.0, (gf_a + a_gf) / 2.0, (ga_a + a_ga) / 2.0, mkt_gap)

def _predict_v3_vectorized(pop, feats_arr):
    elo_d = feats_arr[:, 0][None, :]
    f_d = feats_arr[:, 1][None, :]
    att_h = feats_arr[:, 2][None, :]
    def_h = feats_arr[:, 3][None, :]
    att_a = feats_arr[:, 4][None, :]
    def_a = feats_arr[:, 5][None, :]
    mkt = feats_arr[:, 6][None, :]

    g0, g1, g2, g3, g4 = pop[:, 0:1], pop[:, 1:2], pop[:, 2:3], pop[:, 3:4], pop[:, 4:5]
    g5, g6, g7, g8, g9 = pop[:, 5:6], pop[:, 6:7], pop[:, 7:8], pop[:, 8:9], pop[:, 9:10]
    g10, rho = pop[:, 10:11], np.clip(pop[:, 11:12], -0.18, 0.18)

    lam_h = np.clip(g0 + g1 * elo_d + g2 * (att_h - def_a) + g3 * f_d + g4 * mkt, 0.25, 4.5)
    lam_a = np.clip(g5 - g6 * elo_d + g7 * (att_a - def_h) - g8 * f_d - g9 * mkt, 0.25, 4.5)
    draw_boost = np.clip(1.0 + (g10 * 2.0) - np.abs(lam_h - lam_a) * 0.15, 0.6, 1.6)

    goals = np.arange(7)[None, None, :]
    ph = np.exp(-lam_h[:, :, None]) * (lam_h[:, :, None] ** goals) / _FACTORIALS[None, None, :]
    pa = np.exp(-lam_a[:, :, None]) * (lam_a[:, :, None] ** goals) / _FACTORIALS[None, None, :]

    grid = ph[:, :, :, None] * pa[:, :, None, :]

    grid[:, :, 0, 0] *= np.maximum(0.1, 1.0 - lam_h * lam_a * rho)
    grid[:, :, 1, 0] *= np.maximum(0.1, 1.0 + lam_a * rho)
    grid[:, :, 0, 1] *= np.maximum(0.1, 1.0 + lam_h * rho)
    grid[:, :, 1, 1] *= np.maximum(0.1, 1.0 - rho)

    iu_h = np.triu_indices(7, k=1)
    il_a = np.tril_indices(7, k=-1)
    diag = np.arange(7)

    p_h = np.sum(grid[:, :, iu_h[0], iu_h[1]], axis=-1)
    p_a = np.sum(grid[:, :, il_a[0], il_a[1]], axis=-1)
    p_d = np.sum(grid[:, :, diag, diag], axis=-1) * draw_boost

    tot = np.maximum(1e-6, p_h + p_d + p_a)
    probs = np.stack([(p_h / tot) * 100.0, (p_d / tot) * 100.0, (p_a / tot) * 100.0], axis=-1)
    return probs, lam_h, lam_a

def _evaluate_v3_population(pop, feats_arr, targets_idx, odds_arr):
    probs, _, _ = _predict_v3_vectorized(pop, feats_arr)
    n_pop, n_m, _ = probs.shape
    fitness = np.zeros(n_pop, dtype=float)
    stats_gen = []

    p_true = np.maximum(0.05, probs[np.arange(n_pop)[:, None], np.arange(n_m)[None, :], targets_idx[None, :]] / 100.0)
    log_loss_mean = np.mean(np.log(p_true), axis=1)

    for idx in range(n_pop):
        cap, peak, max_dd, mise_tot, bets = 100.0, 100.0, 0.0, 0.0, 0
        e_gate = float(np.clip(1.08 + pop[idx, 10], 1.05, 1.22))
        e_gate_d = float(np.clip(1.12 + pop[idx, 10], 1.08, 1.28))

        for m_i in range(n_m):
            if cap <= 1.0:
                break
            pv, pn, pa = probs[idx, m_i]
            ch, cd, ca = odds_arr[m_i]
            t = targets_idx[m_i]

            ct_h, ct_d, ct_a = 100.0 / max(1.0, pv), 100.0 / max(1.0, pn), 100.0 / max(1.0, pa)

            if pv > 32.0 and ch > ct_h * e_gate and 1.75 <= ch <= 3.80:
                m = min(cap, ((cap / 20.0) / (ch - 1.0)) * (ct_h / ch))
                bets += 1
                mise_tot += m
                cap += m * (ch - 1.0) if t == 0 else -m
            elif pa > 32.0 and ca > ct_a * e_gate and 1.75 <= ca <= 3.80:
                m = min(cap, ((cap / 20.0) / (ca - 1.0)) * (ct_a / ca))
                bets += 1
                mise_tot += m
                cap += m * (ca - 1.0) if t == 2 else -m
            elif pn > 28.0 and cd > ct_d * e_gate_d and 2.80 <= cd <= 4.20:
                m = min(cap, ((cap / 25.0) / (cd - 1.0)) * (ct_d / cd))
                bets += 1
                mise_tot += m
                cap += m * (cd - 1.0) if t == 1 else -m

            if cap > peak:
                peak = cap
            dd = (peak - cap) / max(1.0, peak)
            if dd > max_dd:
                max_dd = dd

        roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0 if bets >= 6 else -25.0
        dd_penalty = max_dd * 0.45
        fitness[idx] = log_loss_mean[idx] + (roi / 100.0) * 1.4 - dd_penalty
        stats_gen.append((roi, bets, round(max_dd * 100.0, 1)))

    return fitness, stats_gen

def evolve_genesis_v3(df, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=35, seed=42):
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
        return fb, 0.0, 0

    feats_arr = np.array(feats, dtype=float)
    targets_arr = np.array(targets_idx, dtype=int)
    odds_arr = np.array(odds, dtype=float)

    split = int(len(feats_arr) * 0.75)
    f_tr, t_tr, o_tr = feats_arr[:split], targets_arr[:split], odds_arr[:split]
    f_val, t_val, o_val = feats_arr[split:], targets_arr[split:], odds_arr[split:]

    fitness, _ = _evaluate_v3_population(pop, f_tr, t_tr, o_tr)
    stagnation = 0
    prev_best = float(np.max(fitness))

    for gen_i in range(n_gen):
        best_idx = int(np.argmax(fitness))
        best_ind = pop[best_idx]
        cur_best = float(fitness[best_idx])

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

        trial_fit, _ = _evaluate_v3_population(trials, f_tr, t_tr, o_tr)
        improved = trial_fit > fitness
        pop[improved] = trials[improved]
        fitness[improved] = trial_fit[improved]

    top_k_idx = np.argsort(fitness)[-8:]
    candidates = pop[top_k_idx]
    val_fit, _ = _evaluate_v3_population(candidates, f_val, t_val, o_val)
    champ = candidates[int(np.argmax(val_fit))]

    _, full_stats = _evaluate_v3_population(champ[None, :], feats_arr, targets_arr, odds_arr)
    best_g = tuple(round(float(x), 4) for x in champ.tolist())
    best_roi, best_p, _ = full_stats[0]
    return best_g, round(float(best_roi), 1), int(best_p)

  def predict_v9_genesis_v3(df, eq1, eq2, c1=2.25, cn=3.30, c2=3.10, genesis_genes=None, migrant_pool=None):
    sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(240).reset_index(drop=True)
    if len(sub) < 35:
        return {"p1": 0.40, "pn": 0.30, "p2": 0.30, "lam_h": 1.3, "lam_a": 1.1, "edge_gate": 1.12}

    elo_dict = {}
    for _, r in sub.iterrows():
        h, a = r['HomeTeam'], r['AwayTeam']
        eh, ea = elo_dict.get(h, 1500.0), elo_dict.get(a, 1500.0)
        exp_h = 1.0 / (1.0 + 10.0 ** ((ea - (eh + 65.0)) / 400.0))
        res_h = 1.0 if r['FTR'] == 'H' else (0.5 if r['FTR'] == 'D' else 0.0)
        elo_dict[h] = eh + 24.0 * (res_h - exp_h)
        elo_dict[a] = ea + 24.0 * ((1.0 - res_h) - (1.0 - exp_h))

    if genesis_genes and len(genesis_genes) in (11, 12):
        g_use = _pad_genes_v3(genesis_genes)
    else:
        g_best, _, _ = evolve_genesis_v3(sub, migrant_pool=migrant_pool, n_pop=30, n_gen=20)
        g_use = _pad_genes_v3(g_best)

    feat = np.array([_extract_v3_features(sub, eq1, eq2, elo_dict, float(c1), float(cn), float(c2))], dtype=float)
    probs, l1, l2 = _predict_v3_vectorized(g_use[None, :], feat)
    pv, pn, pd_p = probs[0, 0]
    e_gate = float(np.clip(1.08 + g_use[10], 1.05, 1.22))
    return {"p1": float(pv) / 100.0, "pn": float(pn) / 100.0, "p2": float(pd_p) / 100.0, "lam_h": float(l1[0, 0]), "lam_a": float(l2[0, 0]), "edge_gate": e_gate}
    

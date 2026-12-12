import math
import numpy as np
import streamlit as st

EVOLUTION_MODE = "v9_1_adaptive"

_DEF_GENES = (1.35, 0.75, 0.50, 0.22, -0.15, 1.15, 1.00, 0.40, 0.35, 0.45, 0.08)
_GENE_SCALES = np.array([0.75, 0.55, 0.40, 0.25, 0.25, 0.35, 0.18, 0.28, 0.45, 0.45, 0.05])

def _extract_v9_features(df_past, eq1, eq2, elo_dict, c1=2.25, cn=3.30, c2=3.10):
    e1, e2 = elo_dict.get(eq1, 1500.0), elo_dict.get(eq2, 1500.0)
    elo_diff = (e1 - e2) / 400.0

    def _stats(sub, t):
        if len(sub) == 0:
            return 0.0, 1.2, 1.2
        pts, bp, bc = 0.0, [], []
        for _, r in sub.iterrows():
            is_h = (r['HomeTeam'] == t)
            hg, ag = float(r.get('FTHG', 1)), float(r.get('FTAG', 1))
            gf, ga = (hg, ag) if is_h else (ag, hg)
            bp.append(gf); bc.append(ga)
            pts += 3.0 if gf > ga else (1.0 if gf == ga else 0.0)
        return pts / (3.0 * len(sub)), float(np.mean(bp)), float(np.mean(bc))

    g1_6 = df_past[(df_past['HomeTeam'] == eq1) | (df_past['AwayTeam'] == eq1)].tail(6)
    g2_6 = df_past[(df_past['HomeTeam'] == eq2) | (df_past['AwayTeam'] == eq2)].tail(6)
    f1_6, bp1, bc1 = _stats(g1_6, eq1)
    f2_6, bp2, bc2 = _stats(g2_6, eq2)

    f1_3, _, _ = _stats(g1_6.tail(3), eq1)
    f2_3, _, _ = _stats(g2_6.tail(3), eq2)
    momentum_diff = (f1_3 - f1_6) - (f2_3 - f2_6)

    fh, _, _ = _stats(df_past[df_past['HomeTeam'] == eq1].tail(4), eq1)
    fa, _, _ = _stats(df_past[df_past['AwayTeam'] == eq2].tail(4), eq2)

    inv_sum = (1.0 / max(1.01, c1)) + (1.0 / max(1.01, cn)) + (1.0 / max(1.01, c2))
    imp_h = (1.0 / max(1.01, c1)) / inv_sum
    imp_a = (1.0 / max(1.01, c2)) / inv_sum
    stat_h = 1.0 / (1.0 + math.exp(-2.8 * elo_diff + 0.35))
    mkt_gap = stat_h - imp_h

    return (elo_diff, f1_6 - f2_6, fh - fa, (bp1 + bc2) / 2.0, (bp2 + bc1) / 2.0, mkt_gap, momentum_diff, imp_h - imp_a)

def _predict_v9_raw(genes, feat):
    g = genes if len(genes) == 11 else _DEF_GENES
    w_elo, w_form, w_ha, bias_h, bias_d, temp, l_scale, draw_boost, w_mkt, w_mom, _ = g
    elo_diff, form_diff, ha_diff, exp_g1, exp_g2, mkt_gap, mom_diff, _ = feat

    score_h = w_elo * elo_diff + w_form * form_diff + w_ha * ha_diff + w_mkt * mkt_gap + w_mom * mom_diff + bias_h
    score_a = -score_h + bias_h
    score_d = bias_d - abs(score_h - score_a) * draw_boost

    logits = np.array([score_h, score_d, score_a], dtype=float) * max(0.35, float(temp))
    logits -= np.max(logits)
    probs = np.exp(logits)
    probs /= np.sum(probs)
    pv, pn, pd_p = probs.tolist()

    l1 = max(0.35, exp_g1 * float(l_scale) * (1.0 + 0.15 * elo_diff))
    l2 = max(0.35, exp_g2 * float(l_scale) * (1.0 - 0.15 * elo_diff))
    return pv * 100.0, pn * 100.0, pd_p * 100.0, l1, l2
    def _build_initial_pop_and_dataset(df_sub, seed_genes, migrant_pool, n_pop, rng):
    pop = rng.normal(loc=list(_DEF_GENES), scale=_GENE_SCALES, size=(n_pop, 11))

    seeded = []
    if seed_genes is not None and len(seed_genes) == 11:
        base = np.array([float(x) for x in seed_genes], dtype=float)
        seeded.append(base)
        for _ in range(max(4, n_pop // 3)):
            seeded.append(base + rng.normal(0.0, 0.09, size=11))

    if isinstance(migrant_pool, list):
        for mg in migrant_pool[:6]:
            if isinstance(mg, (list, tuple)) and len(mg) == 11:
                m_arr = np.array([float(x) for x in mg], dtype=float)
                seeded.append(m_arr)
                seeded.append(m_arr + rng.normal(0.0, 0.12, size=11))

    if seeded:
        if n_pop == 1:
            pop = np.array([seeded[0]], dtype=float)
        else:
            k_s = min(len(seeded), max(1, n_pop - 6))
            if k_s > 0:
                pop = np.vstack([np.array(seeded[:k_s]), pop[k_s:]])

    feats, targets, odds = [], [], []
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df_sub.columns)
    elo_run = {}
    start = max(30, len(df_sub) - 165)

    for i in range(len(df_sub)):
        r = df_sub.iloc[i]
        c1o, cno, c2o = (float(r['B365H']), float(r['B365D']), float(r['B365A'])) if has_odds else (2.25, 3.30, 3.10)
        if i >= start and r['FTR'] in ('H', 'D', 'A'):
            feats.append(_extract_v9_features(df_sub.iloc[max(0, i - 40):i], r['HomeTeam'], r['AwayTeam'], elo_run, c1o, cno, c2o))
            targets.append(r['FTR'])
            odds.append((c1o, cno, c2o))

        h, a = r['HomeTeam'], r['AwayTeam']
        eh, ea = elo_run.get(h, 1500.0), elo_run.get(a, 1500.0)
        exp_h = 1.0 / (1.0 + 10.0 ** ((ea - (eh + 65.0)) / 400.0))
        res_h = 1.0 if r['FTR'] == 'H' else (0.5 if r['FTR'] == 'D' else 0.0)
        elo_run[h] = eh + 24.0 * (res_h - exp_h)
        elo_run[a] = ea + 24.0 * ((1.0 - res_h) - (1.0 - exp_h))

    return pop, feats, targets, odds

def _evaluate_population(pop, feats, targets, odds):
    fitness, stats_gen = [], []
    for ind in pop:
        cap, mise_tot, bets, log_loss = 100.0, 0.0, 0, 0.0
        e_gate = max(1.05, min(1.22, 1.08 + float(ind[10])))
        for f, t, (ch, cd, ca) in zip(feats, targets, odds):
            pv, pn, pd_p, _, _ = _predict_v9_raw(ind, f)
            p_map = {'H': pv / 100.0, 'D': pn / 100.0, 'A': pd_p / 100.0}
            log_loss += math.log(max(0.05, p_map[t]))
            ct_h, ct_a = 100.0 / max(1.0, pv), 100.0 / max(1.0, pd_p)
            if pv > 32.0 and ch > ct_h * e_gate and 1.75 <= ch <= 3.80 and cap > 1.0:
                ch_safe = max(1.01, ch)
                m = min(cap, ((cap / 20.0) / (ch_safe - 1.0)) * (ct_h / ch_safe))
                bets += 1; mise_tot += m
                cap += m * (ch - 1.0) if t == 'H' else (-m if t == 'A' else 0.0)
            elif pd_p > 32.0 and ca > ct_a * e_gate and 1.75 <= ca <= 3.80 and cap > 1.0:
                ca_safe = max(1.01, ca)
                m = min(cap, ((cap / 20.0) / (ca_safe - 1.0)) * (ct_a / ca_safe))
                bets += 1; mise_tot += m
                cap += m * (ca - 1.0) if t == 'A' else (-m if t == 'H' else 0.0)
        roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0 if bets >= 6 else -25.0
        fitness.append((log_loss / len(feats)) + (roi / 100.0) * 1.4)
        stats_gen.append((roi, bets))
    return np.array(fitness), stats_gen

def _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng):
    pop = pop_init.copy()
    best_g, best_roi, best_p, best_fit = _DEF_GENES, 0.0, 0, -999.0
    for gen_i in range(n_gen):
        fitness, stats_gen = _evaluate_population(pop, feats, targets, odds)
        order = np.argsort(fitness)
        elites = pop[order[-8:]]
        if gen_i == n_gen - 1:
            idx_top = order[-1]
            best_g = tuple(round(float(x), 4) for x in elites[-1].tolist())
            best_roi, best_p = round(float(stats_gen[idx_top][0]), 1), int(stats_gen[idx_top][1])
            best_fit = float(fitness[idx_top])
            break
        next_pop = [elites[-1], elites[-2]]
        while len(next_pop) < n_pop:
            i1, i2 = rng.choice(8, size=2, replace=False).tolist()
            child = np.where(rng.random(11) < 0.5, elites[i1], elites[i2])
            if rng.random() < 0.38:
                child += rng.normal(0.0, 0.14, size=11)
            next_pop.append(child)
        pop = np.array(next_pop)
    return best_g, best_roi, best_p, best_fit
    def _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng):
    pop = pop_init.copy()
    best_g, best_roi, best_p, best_fit = _DEF_GENES, 0.0, 0, -999.0
    alpha = 0.20

    def _tournament_select(fit_arr, k=3):
        cand = rng.choice(len(fit_arr), size=min(k, len(fit_arr)), replace=False)
        return pop[cand[np.argmax(fit_arr[cand])]]

    for gen_i in range(n_gen):
        fitness, stats_gen = _evaluate_population(pop, feats, targets, odds)
        order = np.argsort(fitness)

        if gen_i == n_gen - 1:
            idx_top = order[-1]
            best_g = tuple(round(float(x), 4) for x in pop[idx_top].tolist())
            best_roi, best_p = round(float(stats_gen[idx_top][0]), 1), int(stats_gen[idx_top][1])
            best_fit = float(fitness[idx_top])
            break

        next_pop = [pop[order[-1]].copy(), pop[order[-2]].copy()]

        progress = gen_i / max(1, n_gen - 1)
        mut_prob = 0.50 - 0.38 * progress
        mut_strength = 0.45 * (1.0 - 0.70 * progress)

        while len(next_pop) < n_pop:
            p1 = _tournament_select(fitness, k=3)
            p2 = _tournament_select(fitness, k=3)

            lo = np.minimum(p1, p2)
            hi = np.maximum(p1, p2)
            span = hi - lo
            child = rng.uniform(lo - alpha * span, hi + alpha * span)

            if rng.random() < mut_prob:
                mask = rng.random(11) < 0.45
                child += mask * rng.normal(0.0, mut_strength * _GENE_SCALES, size=11)

            child[5] = np.clip(child[5], 0.40, 2.80)
            child[6] = np.clip(child[6], 0.55, 1.65)
            child[10] = np.clip(child[10], -0.04, 0.16)

            next_pop.append(child)
        pop = np.array(next_pop)

    return best_g, best_roi, best_p, best_fit

def evolve_genesis(df_sub, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=24, mode=None):
    active_mode = mode or EVOLUTION_MODE
    rng = np.random.default_rng()
    pop_init, feats, targets, odds = _build_initial_pop_and_dataset(df_sub, seed_genes, migrant_pool, n_pop, rng)

    if len(feats) < 25:
        fb = tuple(float(x) for x in seed_genes) if (seed_genes and len(seed_genes) == 11) else _DEF_GENES
        return fb, 0.0, 0

    if active_mode == "v9_classic":
        g, roi, p, _ = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        return g, roi, p

    elif active_mode == "ab_test":
        g_c, roi_c, p_c, fit_c = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, np.random.default_rng(42))
        g_a, roi_a, p_a, fit_a = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, np.random.default_rng(42))
        winner = "V9.1 Adaptive" if fit_a >= fit_c else "V9.0 Classic"
        print(f"[GENESIS A/B] Classic: Fit={fit_c:.4f} (ROI {roi_c}%, {p_c}p) | Adaptive: Fit={fit_a:.4f} (ROI {roi_a}%, {p_a}p) -> {winner}")
        return (g_a, roi_a, p_a) if fit_a >= fit_c else (g_c, roi_c, p_c)

    else:
        g, roi, p, _ = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        return g, roi, p

@st.cache_data(ttl=3600, show_spinner=False)
def _evolve_v9_cached(df_hash, df_sub, migrants_t):
    g, _, _ = evolve_genesis(df_sub, migrant_pool=list(migrants_t), n_pop=30, n_gen=12)
    return g

def predict_v9_genesis(df, eq1, eq2, c1=2.25, cn=3.30, c2=3.10, genesis_genes=None, pool_migrants=None):
    sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(220).reset_index(drop=True)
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

    if genesis_genes and len(genesis_genes) == 11:
        g_use = tuple(float(x) for x in genesis_genes)
    else:
        m_tup = tuple(tuple(float(y) for y in x) for x in (pool_migrants or []) if isinstance(x, (list, tuple)) and len(x) == 11)
        dh = f"v9_{len(sub)}_{sub.iloc[-1]['HomeTeam']}_{sub.iloc[-1]['AwayTeam']}_{sub.iloc[-1]['FTR']}"
        g_use = _evolve_v9_cached(dh, sub, m_tup)

    feat = _extract_v9_features(sub, eq1, eq2, elo_dict, float(c1), float(cn), float(c2))
    pv, pn, pd_p, l1, l2 = _predict_v9_raw(g_use, feat)
    e_gate = max(1.05, min(1.22, 1.08 + float(g_use[10])))
    return {"p1": pv / 100.0, "pn": pn / 100.0, "p2": pd_p / 100.0, "lam_h": l1, "lam_a": l2, "edge_gate": e_gate}
    

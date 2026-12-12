import math
import numpy as np
import streamlit as st

EVOLUTION_MODE = "v9_adaptive"  # Options: "v9_classic", "v9_adaptive", "ab_test"

_DEF_GENES = (1.35, 0.35, 1.35, 0.35, 1.25, 0.25, 0.25, 1.00, 0.45, 0.45, 0.04)
_GENE_SCALES = np.array([0.12, 0.06, 0.12, 0.06, 0.12, 0.06, 0.06, 0.12, 0.08, 0.08, 0.02])


def _extract_v9_features(df_hist, eq1, eq2, elo_dict, c1=2.25, cn=3.30, c2=3.10):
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


def _predict_v9_raw(genes, feat):
    g = genes
    elo_d, f_d, att_h, def_h, att_a, def_a, mkt = feat
    lam_h = max(0.25, min(4.5, g[0] + g[1]*elo_d + g[2]*(att_h - def_a) + g[3]*f_d + g[4]*mkt))
    lam_a = max(0.25, min(4.5, g[5] - g[6]*elo_d + g[7]*(att_a - def_h) - g[8]*f_d - g[9]*mkt))
    draw_boost = max(0.6, min(1.6, 1.0 + (g[10] * 2.0) - abs(lam_h - lam_a)*0.15))

    p_h, p_d, p_a = 0.0, 0.0, 0.0
    for i in range(7):
        ph_i = (math.exp(-lam_h) * (lam_h**i)) / math.factorial(i)
        for j in range(7):
            pa_j = (math.exp(-lam_a) * (lam_a**j)) / math.factorial(j)
            prob = ph_i * pa_j
            if i > j:
                p_h += prob
            elif i == j:
                p_d += prob * draw_boost
            else:
                p_a += prob
    tot = max(1e-6, p_h + p_d + p_a)
    return (p_h / tot) * 100.0, (p_d / tot) * 100.0, (p_a / tot) * 100.0, lam_h, lam_a


def _build_initial_pop_and_dataset(df_sub, seed_genes, migrant_pool, n_pop, rng):
    pop = rng.normal(loc=list(_DEF_GENES), scale=_GENE_SCALES, size=(n_pop, 11))
    seeded = 0
    if seed_genes is not None and len(seed_genes) == 11:
        pop[0] = np.array(seed_genes, dtype=float)
        seeded += 1
    if migrant_pool:
        for mg in migrant_pool:
            if len(mg) == 11 and seeded < n_pop - 5:
                pop[seeded] = np.array(mg, dtype=float)
                seeded += 1
    for idx in range(seeded, n_pop):
        if idx % 3 == 0:
            pop[idx] = np.array(_DEF_GENES) + rng.normal(0, 0.05, size=11)

    feats, targets, odds = [], [], []
    elo_run = {}
    start = max(15, len(df_sub) - 165)
    for i, r in df_sub.iterrows():
        c1o, cno, c2o = r.get('B365H', 2.25), r.get('B365D', 3.30), r.get('B365A', 3.10)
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
                bets += 1
                mise_tot += m
                cap += m * (ch - 1.0) if t == 'H' else (-m if t == 'A' else 0.0)
            elif pd_p > 32.0 and ca > ct_a * e_gate and 1.75 <= ca <= 3.80 and cap > 1.0:
                ca_safe = max(1.01, ca)
                m = min(cap, ((cap / 20.0) / (ca_safe - 1.0)) * (ct_a / ca_safe))
                bets += 1
                mise_tot += m
                cap += m * (ca - 1.0) if t == 'A' else (-m if t == 'H' else 0.0)
        roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0 if bets >= 6 else -25.0
        fitness.append((log_loss / len(feats)) + (roi / 100.0) * 1.4)
        stats_gen.append((roi, bets))
    return np.array(fitness), stats_gen


def _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=None):
    pop = pop_init.copy()
    best_g, best_roi, best_p, best_fit = _DEF_GENES, 0.0, 0, -999.0
    hist_fit, hist_roi = [], []

    for gen_i in range(n_gen):
        if progress_cb:
            progress_cb(gen_i + 1, n_gen)

        fitness, stats_gen = _evaluate_population(pop, feats, targets, odds)
        order = np.argsort(fitness)
        idx_top = order[-1]
        cur_fit = float(fitness[idx_top])
        cur_roi = round(float(stats_gen[idx_top][0]), 1)

        hist_fit.append(round(cur_fit, 4))
        hist_roi.append(cur_roi)

        if cur_fit > best_fit:
            best_fit = cur_fit
            best_g = tuple(round(float(x), 4) for x in pop[idx_top].tolist())
            best_roi = cur_roi
            best_p = int(stats_gen[idx_top][1])

        if gen_i == n_gen - 1:
            break

        elites = pop[order[-8:]]
        next_pop = [elites[-1], elites[-2]]
        while len(next_pop) < n_pop:
            i1, i2 = rng.choice(8, size=2, replace=False).tolist()
            child = np.where(rng.random(11) < 0.5, elites[i1], elites[i2])
            if rng.random() < 0.38:
                child += rng.normal(0.0, 0.14, size=11)
            next_pop.append(child)
        pop = np.array(next_pop)

    return best_g, best_roi, best_p, best_fit, hist_fit, hist_roi


def _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=None):
    pop = pop_init.copy()
    best_g, best_roi, best_p, best_fit = _DEF_GENES, 0.0, 0, -999.0
    hist_fit, hist_roi = [], []
    stagnation = 0
    prev_best = -999.0

    def _tournament_select(fit_arr, k=3):
        idx = rng.choice(len(fit_arr), size=k, replace=False)
        return pop[idx[np.argmax(fit_arr[idx])]]

    for gen_i in range(n_gen):
        if progress_cb:
            progress_cb(gen_i + 1, n_gen)

        fitness, stats_gen = _evaluate_population(pop, feats, targets, odds)
        order = np.argsort(fitness)
        top_idx = order[-1]
        cur_best = float(fitness[top_idx])
        cur_roi = round(float(stats_gen[top_idx][0]), 1)

        hist_fit.append(round(cur_best, 4))
        hist_roi.append(cur_roi)

        if cur_best > best_fit:
            best_fit = cur_best
            best_g = tuple(round(float(x), 4) for x in pop[top_idx].tolist())
            best_roi = cur_roi
            best_p = int(stats_gen[top_idx][1])

        stagnation = stagnation + 1 if (cur_best - prev_best) < 1e-4 else 0
        prev_best = cur_best

        if gen_i == n_gen - 1:
            break

        next_pop = [pop[order[-1]].copy(), pop[order[-2]].copy()]
        progress = gen_i / max(1, n_gen - 1)
        mut_prob = min(0.65, 0.32 + 0.04 * stagnation)
        mut_strength = max(0.05, 0.18 * (1.0 - 0.65 * progress))

        while len(next_pop) < n_pop:
            p1 = _tournament_select(fitness, k=3)
            p2 = _tournament_select(fitness, k=3)
            alpha = rng.uniform(-0.15, 1.15, size=11)
            child = alpha * p1 + (1.0 - alpha) * p2

            if rng.random() < mut_prob:
                mask = rng.random(11) < 0.45
                child += mask * rng.normal(0.0, mut_strength * _GENE_SCALES * 8.0, size=11)

            child[0] = np.clip(child[0], 0.50, 2.50)
            child[5] = np.clip(child[5], 0.50, 2.50)
            child[10] = np.clip(child[10], -0.02, 0.14)

            next_pop.append(child)
        pop = np.array(next_pop)

    return best_g, best_roi, best_p, best_fit, hist_fit, hist_roi


def evolve_genesis(df, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=35, seed=42, mode=None):
    active_mode = mode or EVOLUTION_MODE
    df_sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(220).reset_index(drop=True)
    rng = np.random.default_rng(seed)
    pop_init, feats, targets, odds = _build_initial_pop_and_dataset(df_sub, seed_genes, migrant_pool, n_pop, rng)

    if len(feats) < 25:
        fb = tuple(float(x) for x in seed_genes) if (seed_genes and len(seed_genes) == 11) else _DEF_GENES
        return fb, 0.0, 0

    if active_mode == "v9_classic":
        g, roi, p, _, _, _ = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        return g, roi, p
    elif active_mode == "ab_test":
        g_c, roi_c, p_c, fit_c, _, _ = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        g_a, roi_a, p_a, fit_a, _, _ = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        winner = "V9.1 Adaptive" if fit_a >= fit_c else "V9.0 Classic"
        print(f"[GENESIS A/B] Classic: Fit={fit_c:.4f} (ROI {roi_c}%, {p_c}p) | Adaptive: Fit={fit_a:.4f} (ROI {roi_a}%, {p_a}p) -> Winner: {winner}")
        return (g_a, roi_a, p_a) if fit_a >= fit_c else (g_c, roi_c, p_c)

    else:
        g, roi, p, _, _, _ = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        return g, roi, p


def run_ab_benchmark(df, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=35, seed=42, progress_cb=None):
    df_sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(220).reset_index(drop=True)
    rng = np.random.default_rng(seed)
    pop_init, feats, targets, odds = _build_initial_pop_and_dataset(df_sub, seed_genes, migrant_pool, n_pop, rng)

    if len(feats) < 25:
        fb = tuple(float(x) for x in seed_genes) if (seed_genes and len(seed_genes) == 11) else _DEF_GENES
        return {
            "Classic (V9.0)": {"Fitness": 0.0, "ROI (%)": 0.0, "Paris": 0, "Genes": fb, "hist_fit": [], "hist_roi": []},
            "Adaptive (V9.1)": {"Fitness": 0.0, "ROI (%)": 0.0, "Paris": 0, "Genes": fb, "hist_fit": [], "hist_roi": []}
        }

    cb_c = (lambda g, tot: progress_cb("V9.0 Classic", g, tot)) if progress_cb else None
    cb_a = (lambda g, tot: progress_cb("V9.1 Adaptive", g, tot)) if progress_cb else None

    g_c, roi_c, p_c, fit_c, hfit_c, hroi_c = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=cb_c)
    g_a, roi_a, p_a, fit_a, hfit_a, hroi_a = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=cb_a)

    return {
        "Classic (V9.0)": {"Fitness": round(fit_c, 4), "ROI (%)": roi_c, "Paris": p_c, "Genes": g_c, "hist_fit": hfit_c, "hist_roi": hroi_c},
        "Adaptive (V9.1)": {"Fitness": round(fit_a, 4), "ROI (%)": roi_a, "Paris": p_a, "Genes": g_a, "hist_fit": hfit_a, "hist_roi": hroi_a}
    }


@st.cache_data(ttl=3600, show_spinner=False)
def _evolve_v9_cached(df_hash, df_sub, migrants_t):
    g, _, _ = evolve_genesis(df_sub, migrant_pool=list(migrants_t), n_pop=30, n_gen=20)
    return g


def predict_v9_genesis(df, eq1, eq2, c1=2.25, cn=3.30, c2=3.10, genesis_genes=None, migrant_pool=None, pool_migrants=None):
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
        raw_pool = pool_migrants if pool_migrants is not None else migrant_pool
        m_tup = tuple(tuple(float(y) for y in x) for x in (raw_pool or []))
        dh = f"v9_{len(sub)}_{sub.iloc[-1]['HomeTeam']}_{sub.iloc[-1]['AwayTeam']}"
        g_use = _evolve_v9_cached(dh, sub, m_tup)

    feat = _extract_v9_features(sub, eq1, eq2, elo_dict, float(c1), float(cn), float(c2))
    pv, pn, pd_p, l1, l2 = _predict_v9_raw(g_use, feat)
    e_gate = max(1.05, min(1.22, 1.08 + float(g_use[10])))
    return {"p1": pv / 100.0, "pn": pn / 100.0, "p2": pd_p / 100.0, "lam_h": l1, "lam_a": l2, "edge_gate": e_gate}
    

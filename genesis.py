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
            top_p = max(pv, pd_p)
            ct_h, ct_a = 100.0 / max(1.0, pv), 100.0 / max(1.0, pd_p)
            if pv == top_p and pv > 32.0 and ch > ct_h * e_gate and 1.75 <= ch <= 3.80 and cap > 1.0:
                ch_safe = max(1.01, ch)
                m = min(cap, ((cap / 20.0) / (ch_safe - 1.0)) * (ct_h / ch_safe))
                bets += 1
                mise_tot += m
                cap += m * (ch - 1.0) if t == 'H' else (-m if t == 'A' else 0.0)
            elif pd_p == top_p and pd_p > 32.0 and ca > ct_a * e_gate and 1.75 <= ca <= 3.80 and cap > 1.0:
                ca_safe = max(1.01, ca)
                m = min(cap, ((cap / 20.0) / (ca_safe - 1.0)) * (ct_a / ca_safe))
                bets += 1
                mise_tot += m
                cap += m * (ca - 1.0) if t == 'A' else (-m if t == 'H' else 0.0)
        roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0 if bets >= 6 else -25.0
        fitness.append((log_loss / len(feats)) + (roi / 100.0) * 1.4)
        stats_gen.append((roi, bets))
    return np.array(fitness), stats_gen

def _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=None, return_hist=False):
    pop = pop_init.copy()
    best_g, best_roi, best_p, best_fit = _DEF_GENES, 0.0, 0, -999.0
    hist_fit, hist_roi = [], []
    for gen_i in range(n_gen):
        if progress_cb:
            progress_cb("V9.0 Classic", gen_i + 1, n_gen)
        fitness, stats_gen = _evaluate_population(pop, feats, targets, odds)
        order = np.argsort(fitness)
        idx_top = order[-1]
        hist_fit.append(round(float(fitness[idx_top]), 4))
        hist_roi.append(round(float(stats_gen[idx_top][0]), 1))
        elites = pop[order[-8:]]
        if gen_i == n_gen - 1:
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
    if return_hist:
        return best_g, best_roi, best_p, best_fit, hist_fit, hist_roi
    return best_g, best_roi, best_p, best_fit

from genesis_v2 import _evolve_adaptive
from genesis_bench import evolve_genesis, run_ab_benchmark

@st.cache_data(ttl=3600, show_spinner=False)
def _evolve_v9_cached(df_hash, df_sub, migrants_t):
    g, _, _ = evolve_genesis(df_sub, migrant_pool=list(migrants_t), n_pop=30, n_gen=20)
    return g

def predict_v9_genesis(df, eq1, eq2, c1=2.25, cn=3.30, c2=3.10, genesis_genes=None, migrant_pool=None):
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
        m_tup = tuple(tuple(float(y) for y in x) for x in (migrant_pool or []))
        dh = f"v9_{len(sub)}_{sub.iloc[-1]['HomeTeam']}_{sub.iloc[-1]['AwayTeam']}"
        g_use = _evolve_v9_cached(dh, sub, m_tup)

    feat = _extract_v9_features(sub, eq1, eq2, elo_dict, float(c1), float(cn), float(c2))
    pv, pn, pd_p, l1, l2 = _predict_v9_raw(g_use, feat)
    e_gate = max(1.05, min(1.22, 1.08 + float(g_use[10])))
    return {"p1": pv / 100.0, "pn": pn / 100.0, "p2": pd_p / 100.0, "lam_h": l1, "lam_a": l2, "edge_gate": e_gate}
    

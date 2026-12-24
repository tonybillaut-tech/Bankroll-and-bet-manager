import numpy as np
import streamlit as st
from genesis_core import (
    _DEF_GENES_13,
    _GENE_SCALES_13,
    _build_initial_pop_and_dataset,
    _evaluate_population,
    _extract_v9_features,
    _normalize_genes,
    _notify_progress,
    _predict_v9_raw,
)

EVOLUTION_MODE = "v9_adaptive"


def _evolve_adaptive(
    pop_init,
    feats,
    targets,
    odds,
    n_pop,
    n_gen,
    rng,
    progress_cb=None,
    return_hist=False,
):
    pop = pop_init[:, :13].copy()
    best_g, best_roi, best_p, best_fit = _DEF_GENES_13, 0.0, 0, -999.0
    stagnation, prev_best = 0, -999.0
    hist_fit, hist_roi = [], []

    def _tournament_select(fit_arr, k=3):
        idx = rng.choice(len(fit_arr), size=k, replace=False)
        return pop[idx[np.argmax(fit_arr[idx])]]

    for gen_i in range(n_gen):
        _notify_progress(progress_cb, gen_i + 1, n_gen)
        fitness, stats_gen = _evaluate_population(pop, feats, targets, odds)
        order = np.argsort(fitness)
        top_idx = order[-1]
        cur_best = float(fitness[top_idx])

        if cur_best > best_fit:
            best_fit = cur_best
            best_g = tuple(round(float(x), 4) for x in pop[top_idx].tolist())
            best_roi, best_p = (
                round(float(stats_gen[top_idx][0]), 1),
                int(stats_gen[top_idx][1]),
            )
        hist_fit.append(round(best_fit, 4))
        hist_roi.append(best_roi)

        stagnation = stagnation + 1 if (cur_best - prev_best) < 1e-4 else 0
        prev_best = cur_best
        if gen_i == n_gen - 1:
            break

        next_pop = [pop[order[-1]].copy(), pop[order[-2]].copy()]
        progress = gen_i / max(1, n_gen - 1)
        mut_prob = min(0.65, 0.32 + 0.04 * stagnation)
        mut_strength = max(0.05, 0.18 * (1.0 - 0.65 * progress))

        while len(next_pop) < n_pop:
            p1, p2 = _tournament_select(fitness, k=3), _tournament_select(fitness, k=3)
            alpha = rng.uniform(-0.15, 1.15, size=13)
            child = alpha * p1 + (1.0 - alpha) * p2
            if rng.random() < mut_prob:
                child += (rng.random(13) < 0.45) * rng.normal(
                    0.0, mut_strength * _GENE_SCALES_13 * 8.0, size=13
                )
            child[0], child[5] = (
                np.clip(child[0], 0.50, 2.50),
                np.clip(child[5], 0.50, 2.50),
            )
            child[10], child[11], child[12] = (
                np.clip(child[10], -0.02, 0.14),
                np.clip(child[11], 0.05, 0.40),
                np.clip(child[12], 0.10, 0.85),
            )
            next_pop.append(child)
        pop = np.array(next_pop)

    return (
        (best_g, best_roi, best_p, best_fit, hist_fit, hist_roi)
        if return_hist
        else (best_g, best_roi, best_p, best_fit)
    )


def evolve_genesis(
    df,
    seed_genes=None,
    migrant_pool=None,
    n_pop=45,
    n_gen=35,
    seed=42,
    mode=None,
):
    df_sub = (
        df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"])
        .tail(220)
        .reset_index(drop=True)
    )
    rng = np.random.default_rng(seed)
    is_eval_only = int(n_gen) <= 1 and seed_genes is not None

    pop_init, feats, targets, odds = _build_initial_pop_and_dataset(
        df_sub, seed_genes, migrant_pool, n_pop, rng, n_genes=13
    )

    min_feats = 3 if is_eval_only else 25
    if len(feats) < min_feats:
        return _normalize_genes(seed_genes, 13), 0.0, 0

    if is_eval_only:
        g_norm = _normalize_genes(seed_genes, 13)
        pop_eval = np.array([g_norm], dtype=float)
        _, stats_gen = _evaluate_population(pop_eval, feats, targets, odds)
        return (
            g_norm,
            round(float(stats_gen[0][0]), 1),
            int(stats_gen[0][1]),
        )

    g, roi, p, _ = _evolve_adaptive(
        pop_init, feats, targets, odds, n_pop, n_gen, rng
    )
    return g, roi, p


@st.cache_data(ttl=3600, show_spinner=False)
def _evolve_v9_cached(df_hash, df_sub, migrants_t):
    g, _, _ = evolve_genesis(
        df_sub, migrant_pool=list(migrants_t), n_pop=30, n_gen=20
    )
    return g


def predict_v9_genesis(
    df,
    eq1,
    eq2,
    c1=2.25,
    cn=3.30,
    c2=3.10,
    genesis_genes=None,
    migrant_pool=None,
):
    sub = (
        df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"])
        .tail(220)
        .reset_index(drop=True)
    )
    if len(sub) < 35:
        return {
            "p1": 0.40,
            "pn": 0.30,
            "p2": 0.30,
            "lam_h": 1.3,
            "lam_a": 1.1,
            "edge_gate": 1.12,
            "kelly_mult": 0.20,
            "polyvalence": 0.35,
        }

    elo_dict = {}
    for _, r in sub.iterrows():
        h, a = r["HomeTeam"], r["AwayTeam"]
        eh, ea = elo_dict.get(h, 1500.0), elo_dict.get(a, 1500.0)
        exp_h = 1.0 / (1.0 + 10.0 ** ((ea - (eh + 65.0)) / 400.0))
        res_h = 1.0 if r["FTR"] == "H" else (0.5 if r["FTR"] == "D" else 0.0)
        elo_dict[h] = eh + 24.0 * (res_h - exp_h)
        elo_dict[a] = ea + 24.0 * ((1.0 - res_h) - (1.0 - exp_h))

    if genesis_genes and len(genesis_genes) in (11, 12, 13):
        g_use = _normalize_genes(genesis_genes, 13)
    else:
        m_tup = tuple(tuple(float(y) for y in x) for x in (migrant_pool or []))
        dh = f"v9_{len(sub)}_{sub.iloc[-1]['HomeTeam']}_{sub.iloc[-1]['AwayTeam']}"
        g_use = _evolve_v9_cached(dh, sub, m_tup)

    feat = _extract_v9_features(
        sub, eq1, eq2, elo_dict, float(c1), float(cn), float(c2)
    )
    pv, pn, pd_p, l1, l2 = _predict_v9_raw(g_use, feat)
    return {
        "p1": pv / 100.0,
        "pn": pn / 100.0,
        "p2": pd_p / 100.0,
        "lam_h": l1,
        "lam_a": l2,
        "edge_gate": max(1.05, min(1.22, 1.08 + float(g_use[10]))),
        "kelly_mult": float(np.clip(g_use[11], 0.05, 0.40)),
        "polyvalence": float(np.clip(g_use[12], 0.10, 0.85)),
    }

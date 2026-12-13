import numpy as np
from genesis_v2 import _evolve_adaptive

_DEF_GENES = (1.35, 0.35, 1.35, 0.35, 1.25, 0.25, 0.25, 1.00, 0.45, 0.45, 0.04)

def evolve_genesis(df, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=35, seed=42, mode=None):
    from genesis import EVOLUTION_MODE, _build_initial_pop_and_dataset, _evolve_classic
    active_mode = mode or EVOLUTION_MODE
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

    else:
        g, roi, p, _ = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng)
        return g, roi, p

def run_ab_benchmark(df, seed_genes=None, migrant_pool=None, n_pop=45, n_gen=35, seed=42, progress_cb=None):
    from genesis import _build_initial_pop_and_dataset, _evolve_classic
    df_sub = df.dropna(subset=['HomeTeam', 'AwayTeam', 'FTR']).tail(220).reset_index(drop=True)
    rng = np.random.default_rng(seed)
    pop_init, feats, targets, odds = _build_initial_pop_and_dataset(df_sub, seed_genes, migrant_pool, n_pop, rng)

    if len(feats) < 25:
        fb = tuple(float(x) for x in seed_genes) if (seed_genes and len(seed_genes) == 11) else _DEF_GENES
        return {
            "Classic (V9.0)": {"Fitness": 0.0, "ROI (%)": 0.0, "Paris": 0, "Genes": fb, "hist_fit": [], "hist_roi": []},
            "Adaptive (V9.1)": {"Fitness": 0.0, "ROI (%)": 0.0, "Paris": 0, "Genes": fb, "hist_fit": [], "hist_roi": []}
        }

    g_c, roi_c, p_c, fit_c, h_fc, h_rc = _evolve_classic(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=progress_cb, return_hist=True)
    g_a, roi_a, p_a, fit_a, h_fa, h_ra = _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=progress_cb, return_hist=True)

    return {
        "Classic (V9.0)": {"Fitness": round(fit_c, 4), "ROI (%)": roi_c, "Paris": p_c, "Genes": g_c, "hist_fit": h_fc, "hist_roi": h_rc},
        "Adaptive (V9.1)": {"Fitness": round(fit_a, 4), "ROI (%)": roi_a, "Paris": p_a, "Genes": g_a, "hist_fit": h_fa, "hist_roi": h_ra}
      }
  

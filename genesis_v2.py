import numpy as np

_DEF_GENES = (1.35, 0.35, 1.35, 0.35, 1.25, 0.25, 0.25, 1.00, 0.45, 0.45, 0.04)
_GENE_SCALES = np.array([0.12, 0.06, 0.12, 0.06, 0.12, 0.06, 0.06, 0.12, 0.08, 0.08, 0.02])

def _evolve_adaptive(pop_init, feats, targets, odds, n_pop, n_gen, rng, progress_cb=None, return_hist=False):
    from genesis import _evaluate_population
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
            progress_cb("V9.1 Adaptive", gen_i + 1, n_gen)
        fitness, stats_gen = _evaluate_population(pop, feats, targets, odds)
        order = np.argsort(fitness)
        top_idx = order[-1]
        cur_best = float(fitness[top_idx])

        if cur_best > best_fit:
            best_fit = cur_best
            best_g = tuple(round(float(x), 4) for x in pop[top_idx].tolist())
            best_roi, best_p = round(float(stats_gen[top_idx][0]), 1), int(stats_gen[top_idx][1])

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

    if return_hist:
        return best_g, best_roi, best_p, best_fit, hist_fit, hist_roi
    return best_g, best_roi, best_p, best_fit
  

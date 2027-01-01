import numpy as np
import pandas as pd
from custom_algo import DEFAULT_GENES, FORMULA_LABELS, backtest_custom_algo

_FORMULAS = list(FORMULA_LABELS.keys())

def _gene_key(g: dict) -> tuple:
    return tuple(sorted((k, v) for k, v in g.items()))

def _dedup_genes(cands: list[dict]) -> list[dict]:
    seen, out = set(), []
    for c in cands:
        k = _gene_key(c)
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out

def _compromise_score(res: dict, min_bets: int = 5) -> float:
    paris = int(res.get("paris", 0))
    if paris < min_bets:
        return -100.0 + paris * 5.0
    roi = float(res.get("roi", 0.0))
    wr = float(res.get("wr", 0.0))
    gain = float(res.get("gain", 0.0))
    max_dd = max(0.0, float(res.get("max_dd", 0.0)))
    rob = float(res.get("robust_score", roi))
    return (0.65 * roi + 0.35 * rob) * 1.10 + (wr - 50.0) * 0.40 + gain * 0.20 + min(12.0, paris * 0.35) - max_dd * 0.30

def _build_candidates(cur: dict, rng, n_iter: int) -> list:
    base_cur = {"min_edge": 3.5, **cur}
    cands = [dict(base_cur)] + [{**base_cur, "formula": f} for f in _FORMULAS]
    for _ in range(max(20, int(n_iter))):
        cands.append({
            "formula": str(rng.choice(_FORMULAS)),
            "window": int(rng.integers(5, 17)),
            "vnd_weight": round(float(rng.uniform(0.0, 1.0)), 2),
            "home_boost": round(float(rng.uniform(0.85, 1.45)), 2),
            "draw_sens": round(float(rng.uniform(0.75, 1.30)), 2),
            "decay": round(float(rng.uniform(0.86, 1.00)), 2),
            "min_prob": round(float(rng.choice(np.arange(46.0, 58.0, 1.0))), 1),
            "min_edge": round(float(rng.choice(np.arange(2.0, 7.5, 0.5))), 1),
        })
    return _dedup_genes(cands)

def _build_refined(scored: list, rng, existing: set) -> list:
    refined = []
    for top_idx in range(min(3, len(scored))):
        base_top = scored[top_idx][1]
        cur_edge = float(base_top.get("min_edge", 3.5))
        for _ in range(5):
            cand = {
                "formula": base_top["formula"] if rng.random() > 0.25 else str(rng.choice(_FORMULAS)),
                "window": int(np.clip(base_top["window"] + int(rng.choice([-2, -1, 0, 1, 2])), 5, 16)),
                "vnd_weight": round(float(np.clip(base_top["vnd_weight"] + rng.normal(0.0, 0.10), 0.0, 1.0)), 2),
                "home_boost": round(float(np.clip(base_top["home_boost"] + rng.normal(0.0, 0.06), 0.80, 1.50)), 2),
                "draw_sens": round(float(np.clip(base_top["draw_sens"] + rng.normal(0.0, 0.06), 0.70, 1.35)), 2),
                "decay": round(float(np.clip(base_top["decay"] + rng.normal(0.0, 0.02), 0.85, 1.00)), 2),
                "min_prob": round(float(np.clip(base_top["min_prob"] + rng.choice([-2.0, -1.0, 0.0, 1.0, 2.0]), 45.0, 58.0)), 1),
                "min_edge": round(float(np.clip(cur_edge + rng.choice([-1.0, -0.5, 0.0, 0.5, 1.0]), 2.0, 7.5)), 1),
            }
            k = _gene_key(cand)
            if k not in existing:
                existing.add(k)
                refined.append(cand)
    return refined

def optimize_custom_algo(df: pd.DataFrame, base_genes: dict, n_iter: int = 36, on_progress=None) -> tuple[dict, dict]:
    if df is None or len(df) < 65:
        return dict(base_genes), {"paris": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0}

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(180).reset_index(drop=True)
    split_idx = max(45, int(len(sub) * 0.70))
    df_tr = sub.iloc[:split_idx].reset_index(drop=True)
    df_oos = sub.iloc[max(0, split_idx - 40):].reset_index(drop=True)

    rng = np.random.default_rng()
    cur = {**DEFAULT_GENES, **(base_genes or {})}
    candidates = _build_candidates(cur, rng, n_iter)
    seen_keys = {_gene_key(c) for c in candidates}

    tot_steps = len(candidates) + 12 + 8
    scored = []
    for idx_c, c in enumerate(candidates):
        if on_progress:
            f_lbl = FORMULA_LABELS.get(c["formula"], "").split(" ", 1)[-1]
            on_progress(min(0.65, (idx_c + 1) / tot_steps), f"Exploration {f_lbl} ({idx_c + 1}/{len(candidates)})")
        scored.append((_compromise_score(backtest_custom_algo(df_tr, c), min_bets=4), c))
    scored.sort(key=lambda x: x[0], reverse=True)

    refined = _build_refined(scored, rng, seen_keys)
    for idx_r, c in enumerate(refined):
        if on_progress:
            on_progress(min(0.85, (len(candidates) + idx_r + 1) / tot_steps), f"Affinage fin ({idx_r + 1}/{len(refined)})")
        scored.append((_compromise_score(backtest_custom_algo(df_tr, c), min_bets=4), c))
    scored.sort(key=lambda x: x[0], reverse=True)

    best_g = scored[0][1] if scored else dict(cur)
    best_oos_res = backtest_custom_algo(df_oos, best_g)
    best_oos_sc = _compromise_score(best_oos_res, min_bets=3)

    for idx_v, (_, c) in enumerate(scored[:8]):
        if on_progress:
            on_progress(min(0.99, (len(candidates) + len(refined) + idx_v + 1) / tot_steps), f"Validation OOS ({idx_v + 1}/8)")
        r_val = backtest_custom_algo(df_oos, c)
        sc_v = _compromise_score(r_val, min_bets=3)
        if sc_v > best_oos_sc:
            best_oos_sc, best_g, best_oos_res = sc_v, c, r_val

    return best_g, best_oos_res

def optimize_on_benchmark_leagues(dfs_map: dict, base_genes: dict, n_iter: int = 28, on_progress=None) -> tuple[dict, dict]:
    """Entraîne et valide un modèle sur un panier aléatoire de ligues étalons avec pénalité de variance."""
    splits = []
    for lig_name, df in (dfs_map or {}).items():
        if isinstance(df, pd.DataFrame) and len(df) >= 65:
            sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(160).reset_index(drop=True)
            sp = max(45, int(len(sub) * 0.70))
            splits.append((lig_name, sub.iloc[:sp].reset_index(drop=True), sub.iloc[max(0, sp - 40):].reset_index(drop=True)))

    if not splits:
        return dict(base_genes), {"paris": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0}

    def _eval_multi(genes: dict, use_oos: bool = False) -> tuple[float, dict]:
        sc_list = []
        tot_p, tot_g, tot_m, tot_gain = 0, 0, 0.0, 0.0
        for _, d_tr, d_oos in splits:
            r = backtest_custom_algo(d_oos if use_oos else d_tr, genes)
            sc_list.append(_compromise_score(r, min_bets=3 if use_oos else 4))
            p = int(r.get("paris", 0))
            wr = float(r.get("wr", 0.0))
            roi = float(r.get("roi", 0.0))
            gain = float(r.get("gain", 0.0))
            tot_p += p
            tot_g += round(p * wr / 100.0)
            if "mise" in r and float(r["mise"]) > 0:
                mise_est = float(r["mise"])
            elif abs(roi) > 0.5:
                mise_est = float(np.clip(gain / (roi / 100.0), p * 0.25, p * 5.0))
            else:
                mise_est = float(p)
            tot_m += max(0.0, mise_est)
            tot_gain += gain

        mean_sc = float(np.mean(sc_list))
        std_sc = float(np.std(sc_list)) if len(sc_list) > 1 else 0.0
        robust_sc = mean_sc - 0.35 * std_sc
        roi_agg = round((tot_gain / tot_m) * 100.0, 1) if tot_m > 0 else 0.0
        agg = {
            "paris": tot_p,
            "wr": round((tot_g / max(1, tot_p)) * 100.0, 1) if tot_p > 0 else 0.0,
            "roi": roi_agg,
            "roi_oos": roi_agg if use_oos else None,
            "gain": round(tot_gain, 2),
        }
        return robust_sc, agg

    rng = np.random.default_rng()
    cur = {**DEFAULT_GENES, **(base_genes or {})}
    candidates = _build_candidates(cur, rng, n_iter)
    seen_keys = {_gene_key(c) for c in candidates}
    tot_steps = len(candidates) + 12 + 6

    scored = []
    for idx_c, c in enumerate(candidates):
        if on_progress:
            f_lbl = FORMULA_LABELS.get(c["formula"], "").split(" ", 1)[-1]
            on_progress(min(0.65, (idx_c + 1) / tot_steps), f"🎲 Étalons • {f_lbl} ({idx_c + 1}/{len(candidates)})")
        sc_c, _ = _eval_multi(c, use_oos=False)
        scored.append((sc_c, c))
    scored.sort(key=lambda x: x[0], reverse=True)

    refined = _build_refined(scored, rng, seen_keys)
    for idx_r, c in enumerate(refined):
        if on_progress:
            on_progress(min(0.85, (len(candidates) + idx_r + 1) / tot_steps), f"🎲 Affinage étalons ({idx_r + 1}/{len(refined)})")
        sc_r, _ = _eval_multi(c, use_oos=False)
        scored.append((sc_r, c))
    scored.sort(key=lambda x: x[0], reverse=True)

    best_g = scored[0][1] if scored else dict(cur)
    best_oos_sc, best_oos_res = _eval_multi(best_g, use_oos=True)

    for idx_v, (_, c) in enumerate(scored[:6]):
        if on_progress:
            on_progress(min(0.99, (len(candidates) + len(refined) + idx_v + 1) / tot_steps), f"🎲 Validation croisée ({idx_v + 1}/6)")
        sc_v, agg_v = _eval_multi(c, use_oos=True)
        if sc_v > best_oos_sc:
            best_oos_sc, best_g, best_oos_res = sc_v, c, agg_v

    return best_g, best_oos_res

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
    return roi * 1.15 + (wr - 50.0) * 0.45 + gain * 0.25 + min(12.0, paris * 0.35) - max_dd * 0.30

def _build_candidates(cur: dict, rng, n_iter: int) -> list:
    cands = [dict(cur)] + [{**cur, "formula": f} for f in _FORMULAS]
    for _ in range(max(20, int(n_iter))):
        cands.append({
            "formula": str(rng.choice(_FORMULAS)),
            "window": int(rng.integers(5, 17)),
            "vnd_weight": round(float(rng.uniform(0.0, 1.0)), 2),
            "home_boost": round(float(rng.uniform(0.85, 1.45)), 2),
            "draw_sens": round(float(rng.uniform(0.75, 1.30)), 2),
            "decay": round(float(rng.uniform(0.86, 1.00)), 2),
            "min_prob": round(float(rng.choice(np.arange(46.0, 62.0, 1.0))), 1),
        })
    return _dedup_genes(cands)

def _build_refined(scored: list, rng, existing: set) -> list:
    refined = []
    for top_idx in range(min(3, len(scored))):
        base_top = scored[top_idx][1]
        for _ in range(5):
            cand = {
                "formula": base_top["formula"] if rng.random() > 0.25 else str(rng.choice(_FORMULAS)),
                "window": int(np.clip(base_top["window"] + int(rng.choice([-2, -1, 0, 1, 2])), 5, 16)),
                "vnd_weight": round(float(np.clip(base_top["vnd_weight"] + rng.normal(0.0, 0.10), 0.0, 1.0)), 2),
                "home_boost": round(float(np.clip(base_top["home_boost"] + rng.normal(0.0, 0.06), 0.80, 1.50)), 2),
                "draw_sens": round(float(np.clip(base_top["draw_sens"] + rng.normal(0.0, 0.06), 0.70, 1.35)), 2),
                "decay": round(float(np.clip(base_top["decay"] + rng.normal(0.0, 0.02), 0.85, 1.00)), 2),
                "min_prob": round(float(np.clip(base_top["min_prob"] + rng.choice([-2.0, -1.0, 0.0, 1.0, 2.0]), 45.0, 65.0)), 1),
            }
            k = _gene_key(cand)
            if k not in existing:
                existing.add(k)
                refined.append(cand)
    return refined

def optimize_custom_algo(df: pd.DataFrame, base_genes: dict, n_iter: int = 36, on_progress=None) -> tuple[dict, dict]:
    if df is None or len(df) < 65:
        return dict(base_genes), {"paris": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0}

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(200).reset_index(drop=True)
    sp_tr = max(45, int(len(sub) * 0.65))
    df_tr = sub.iloc[:sp_tr].reset_index(drop=True)
    df_val = sub.iloc[max(0, sp_tr - 45):int(len(sub) * 0.85)].reset_index(drop=True)
    df_oos = sub.iloc[max(0, int(len(sub) * 0.85) - 45):].reset_index(drop=True)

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

    best_g = dict(cur)
    best_val_sc = _compromise_score(backtest_custom_algo(df_val, cur), min_bets=3)

    for idx_v, (_, c) in enumerate(scored[:8]):
        if on_progress:
            on_progress(min(0.99, (len(candidates) + len(refined) + idx_v + 1) / tot_steps), f"Validation OOS ({idx_v + 1}/8)")
        r_val = backtest_custom_algo(df_val, c)
        sc_v = _compromise_score(r_val, min_bets=3)
        if sc_v > best_val_sc:
            best_val_sc, best_g = sc_v, c

    best_oos_res = backtest_custom_algo(df_oos, best_g)
    return best_g, best_oos_res

def optimize_on_benchmark_leagues(dfs_map: dict, base_genes: dict, n_iter: int = 28, on_progress=None) -> tuple[dict, dict]:
    """Entraîne et valide un modèle sur un panier aléatoire de ligues étalons avec pénalité de variance."""
    splits = []
    for lig_name, df in (dfs_map or {}).items():
        if isinstance(df, pd.DataFrame) and len(df) >= 65:
            sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(200).reset_index(drop=True)
            sp_tr = max(45, int(len(sub) * 0.65))
            sp_val = max(sp_tr + 15, int(len(sub) * 0.85))
            splits.append((
                lig_name,
                sub.iloc[:sp_tr].reset_index(drop=True),
                sub.iloc[max(0, sp_tr - 45):sp_val].reset_index(drop=True),
                sub.iloc[max(0, sp_val - 45):].reset_index(drop=True),
            ))

    if not splits:
        return dict(base_genes), {"paris": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0}

    def _eval_multi(genes: dict, split_idx: int = 1) -> tuple[float, dict]:
        sc_list = []
        tot_p, tot_g, tot_m, tot_gain = 0, 0, 0.0, 0.0
        min_b = 4 if split_idx == 1 else 3
        for sp_tuple in splits:
            r = backtest_custom_algo(sp_tuple[split_idx], genes)
            sc_list.append(_compromise_score(r, min_bets=min_b))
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
        agg = {
            "paris": tot_p,
            "wr": round((tot_g / max(1, tot_p)) * 100.0, 1) if tot_p > 0 else 0.0,
            "roi": round((tot_gain / tot_m) * 100.0, 1) if tot_m > 0 else 0.0,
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
        sc_c, _ = _eval_multi(c, split_idx=1)
        scored.append((sc_c, c))
    scored.sort(key=lambda x: x[0], reverse=True)

    refined = _build_refined(scored, rng, seen_keys)
    for idx_r, c in enumerate(refined):
        if on_progress:
            on_progress(min(0.85, (len(candidates) + idx_r + 1) / tot_steps), f"🎲 Affinage étalons ({idx_r + 1}/{len(refined)})")
        sc_r, _ = _eval_multi(c, split_idx=1)
        scored.append((sc_r, c))
    scored.sort(key=lambda x: x[0], reverse=True)

    best_g = dict(cur)
    best_val_sc, _ = _eval_multi(cur, split_idx=2)

    for idx_v, (_, c) in enumerate(scored[:6]):
        if on_progress:
            on_progress(min(0.99, (len(candidates) + len(refined) + idx_v + 1) / tot_steps), f"🎲 Validation croisée ({idx_v + 1}/6)")
        sc_v, _ = _eval_multi(c, split_idx=2)
        if sc_v > best_val_sc:
            best_val_sc, best_g = sc_v, c

    _, best_oos_res = _eval_multi(best_g, split_idx=3)
    return best_g, best_oos_res

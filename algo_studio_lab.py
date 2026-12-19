import numpy as np
import pandas as pd
from custom_algo import DEFAULT_GENES, FORMULA_LABELS, backtest_custom_algo

_FORMULAS = list(FORMULA_LABELS.keys())

def _compromise_score(res: dict, min_bets: int = 5) -> float:
    paris = int(res.get("paris", 0))
    if paris < min_bets:
        return -100.0 + paris * 5.0
    roi = float(res.get("roi", 0.0))
    wr = float(res.get("wr", 0.0))
    gain = float(res.get("gain", 0.0))
    return roi * 1.15 + (wr - 50.0) * 0.45 + gain * 0.25 + min(12.0, paris * 0.35)

def optimize_custom_algo(df: pd.DataFrame, base_genes: dict, n_iter: int = 36, on_progress=None) -> tuple[dict, dict]:
    if df is None or len(df) < 65:
        return dict(base_genes), {"paris": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0}

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(180).reset_index(drop=True)
    split_idx = max(45, int(len(sub) * 0.70))
    df_tr = sub.iloc[:split_idx].reset_index(drop=True)
    df_oos = sub.iloc[max(0, split_idx - 40):].reset_index(drop=True)

    rng = np.random.default_rng()
    cur = {**DEFAULT_GENES, **(base_genes or {})}
    candidates = [dict(cur)] + [{**cur, "formula": f} for f in _FORMULAS]

    for _ in range(max(24, int(n_iter))):
        candidates.append({
            "formula": str(rng.choice(_FORMULAS)),
            "window": int(rng.integers(5, 17)),
            "vnd_weight": round(float(rng.uniform(0.0, 1.0)), 2),
            "home_boost": round(float(rng.uniform(0.85, 1.45)), 2),
            "draw_sens": round(float(rng.uniform(0.75, 1.30)), 2),
            "decay": round(float(rng.uniform(0.86, 1.00)), 2),
            "min_prob": round(float(rng.choice(np.arange(46.0, 62.0, 1.0))), 1),
        })

    tot_steps = len(candidates) + 12 + 8
    scored = []
    for idx_c, c in enumerate(candidates):
        if on_progress:
            f_lbl = FORMULA_LABELS.get(c["formula"], "").split(" ", 1)[-1]
            on_progress(min(0.65, (idx_c + 1) / tot_steps), f"Exploration {f_lbl} ({idx_c + 1}/{len(candidates)})")
        scored.append((_compromise_score(backtest_custom_algo(df_tr, c), min_bets=4), c))
    scored.sort(key=lambda x: x[0], reverse=True)

    refined = []
    for top_idx in range(min(3, len(scored))):
        base_top = scored[top_idx][1]
        for _ in range(4):
            refined.append({
                "formula": base_top["formula"] if rng.random() > 0.25 else str(rng.choice(_FORMULAS)),
                "window": int(np.clip(base_top["window"] + int(rng.choice([-2, -1, 0, 1, 2])), 5, 16)),
                "vnd_weight": round(float(np.clip(base_top["vnd_weight"] + rng.normal(0.0, 0.10), 0.0, 1.0)), 2),
                "home_boost": round(float(np.clip(base_top["home_boost"] + rng.normal(0.0, 0.06), 0.80, 1.50)), 2),
                "draw_sens": round(float(np.clip(base_top["draw_sens"] + rng.normal(0.0, 0.06), 0.70, 1.35)), 2),
                "decay": round(float(np.clip(base_top["decay"] + rng.normal(0.0, 0.02), 0.85, 1.00)), 2),
                "min_prob": round(float(np.clip(base_top["min_prob"] + rng.choice([-2.0, -1.0, 0.0, 1.0, 2.0]), 45.0, 65.0)), 1),
            })

    for idx_r, c in enumerate(refined):
        if on_progress:
            on_progress(min(0.85, (len(candidates) + idx_r + 1) / tot_steps), f"Affinage fin ({idx_r + 1}/{len(refined)})")
        scored.append((_compromise_score(backtest_custom_algo(df_tr, c), min_bets=4), c))
    scored.sort(key=lambda x: x[0], reverse=True)

    best_g = dict(cur)
    best_oos_sc = -999.0
    best_oos_res = backtest_custom_algo(df_oos, cur)

    for idx_v, (_, c) in enumerate(scored[:8]):
        if on_progress:
            on_progress(min(0.99, (len(candidates) + len(refined) + idx_v + 1) / tot_steps), f"Validation OOS ({idx_v + 1}/8)")
        r_val = backtest_custom_algo(df_oos, c)
        sc_v = _compromise_score(r_val, min_bets=3)
        if sc_v > best_oos_sc:
            best_oos_sc, best_g, best_oos_res = sc_v, c, r_val

    return best_g, best_oos_res

import math
import pandas as pd
from apex import DEFAULT_GP_CFG, eval_apex_on_df
from genesis import evolve_genesis
from genesis_core import _DEF_GENES_13
from oracle import evolve_oracle
from quant import evolve_quant
from sim_utils import eval_darwin, simuler_v4
from tony_v2 import evolve_tony_v2
from algo_studio_metrics import compute_model_grade_20

ENGINE_CHOICES = {
    "v7": "🧪 V7 Apex",
    "v5": "🦖 V5 Darwin",
    "v4": "🤖 V4 Méta",
    "tv2": "🎯 Tony v2",
}

ARCHIVED_ENGINE_CHOICES = {
    "v9": "🧬 V9 Genesis",
    "v8": "🌌 V8 Oracle",
    "v6": "⚛️ V6 Quant",
}

def _pick_best_league_cfg(meta: dict, param_key: str, roi_key: str, paris_key: str, min_p: int = 3):
    best_cfg, best_r = None, -999.0
    for k, v in (meta or {}).items():
        if str(k).startswith("_") or not isinstance(v, dict):
            continue
        cfg = v.get(param_key)
        p = int(v.get(paris_key, 0) or 0)
        r = float(v.get(roi_key, -999.0) or -999.0)
        if cfg and p >= min_p and math.isfinite(r) and r > best_r:
            best_cfg, best_r = cfg, r
    return best_cfg

def _resolve_engine_params(db: dict, kind: str):
    meta = (db or {}).get("_v4_meta") or {}
    if kind == "v7":
        migs = meta.get("_v7_migrants")
        if isinstance(migs, list) and migs and isinstance(migs[0], dict):
            return migs[0]
        return _pick_best_league_cfg(meta, "apex_params", "apex_roi", "apex_paris", 3) or dict(DEFAULT_GP_CFG)
    if kind == "v9":
        migs = meta.get("_v9_migrants")
        if isinstance(migs, list) and migs and isinstance(migs[0], (list, tuple)) and len(migs[0]) == 13:
            return list(migs[0])
        return _pick_best_league_cfg(meta, "genesis_genes", "genesis_roi", "genesis_paris", 3) or list(_DEF_GENES_13)
    if kind == "v6":
        return _pick_best_league_cfg(meta, "quant_params", "quant_roi", "quant_paris", 3)
    if kind == "v5":
        return _pick_best_league_cfg(meta, "darwin_genes", "darwin_roi", "darwin_paris", 3) or [1.0] * 8
    if kind == "v8":
        return _pick_best_league_cfg(meta, "oracle_params", "oracle_roi", "oracle_paris", 3)
    if kind == "tv2":
        return _pick_best_league_cfg(meta, "tony_v2_params", "tony_v2_roi", "tony_v2_paris", 3)
    if kind == "v4":
        best_c, best_a, best_r = 0.5, 0.70, -999.0
        for k, v in meta.items():
            if not str(k).startswith("_") and isinstance(v, dict) and int(v.get("paris_bt", 0) or 0) >= 3:
                r = float(v.get("roi_bt", -999.0) or -999.0)
                if math.isfinite(r) and r > best_r:
                    best_c, best_a, best_r = float(v.get("C", 0.5)), float(v.get("alpha", 0.70)), r
        return (best_c, best_a)
    return None

def _clean_eval_slice(df: pd.DataFrame) -> pd.DataFrame:
    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).copy()
    odds_cols = [c for c in ("B365H", "B365D", "B365A") if c in sub.columns]
    if len(odds_cols) == 3:
        for c in odds_cols:
            sub[c] = pd.to_numeric(sub[c], errors="coerce")
        sub = sub.dropna(subset=odds_cols)
        sub = sub[(sub["B365H"] > 1.01) & (sub["B365D"] > 1.01) & (sub["B365A"] > 1.01)]
    return sub.tail(140).reset_index(drop=True)

def eval_system_engine_on_dfs(db: dict, kind: str, dfs_map: dict) -> dict:
    """Évalue un moteur système (V4..Tv2) sur les 140 derniers matchs valides de chaque ligue de l'Échantillon A."""
    params = _resolve_engine_params(db, kind)
    meta = (db or {}).get("_v4_meta") or {}
    tot_p, tot_w_roi, tot_matches = 0, 0.0, 0

    for code_l, df in (dfs_map or {}).items():
        if not isinstance(df, pd.DataFrame) or len(df) < 65:
            continue
        sub = _clean_eval_slice(df)
        if len(sub) < 65:
            continue
        tot_matches += max(1, len(sub) - 35)
        try:
            if kind == "v7":
                r, p = eval_apex_on_df(params, sub)
            elif kind == "v9":
                _, r, p = evolve_genesis(sub, seed_genes=params, migrant_pool=[params], n_pop=1, n_gen=1, mode="v9_adaptive")
            elif kind == "v6":
                _, r, p = evolve_quant(sub, seed_params=params, n_iter=1)
            elif kind == "v5":
                p, r = eval_darwin(sub, params, 1500.0, start_idx=35)
            elif kind == "v4":
                p, r = simuler_v4(sub, params[0], params[1], start_idx=35)
            elif kind == "v8":
                ctx = {"C": 0.5, "alpha": 0.7, "_v7_migrants": meta.get("_v7_migrants") or [], "_v9_migrants": meta.get("_v9_migrants") or []}
                _, r, p = evolve_oracle(sub, v4c=ctx, seed_oracle=params, n_iter=1)
            elif kind == "tv2":
                _, r, p = evolve_tony_v2(sub, seed_params=params, n_iter=1, n_gen_evo=1, db=db, league_code=code_l)
            else:
                continue
            p_i = int(p or 0)
            r_f = float(r)
            if p_i > 0 and math.isfinite(r_f):
                tot_p += p_i
                tot_w_roi += r_f * p_i
        except Exception:
            continue

    roi_avg = round(tot_w_roi / tot_p, 1) if tot_p > 0 else 0.0
    if not math.isfinite(roi_avg):
        roi_avg = 0.0
    gain_est = round(tot_p * (roi_avg / 100.0), 2)
    wr_est = round(max(0.0, min(95.0, 48.0 + roi_avg * 0.25)), 1) if tot_p > 0 else 0.0
    stats = {"paris": tot_p, "wr": wr_est, "roi": roi_avg, "gain": gain_est, "curve": [20.0, round(20.0 + gain_est, 2)]}
    note_20 = compute_model_grade_20(stats, max(1, tot_matches))
    all_labels = {**ENGINE_CHOICES, **ARCHIVED_ENGINE_CHOICES}
    return {"kind": kind, "label": all_labels.get(kind, kind), "note_20": note_20, **stats}

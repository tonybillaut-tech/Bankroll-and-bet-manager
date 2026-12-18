import inspect
import numpy as np
from moteur import calc_v4_meta, calc_v5_darwin
from quant import predict_v6_quant
from apex import predict_v7_apex
from genesis import predict_v9_genesis

_DEF_V8 = {"w4": 0.10, "w5": 0.20, "w6": 0.20, "w7": 0.25, "w9": 0.25, "draw_boost": 0.02, "sharp_w": 0.12}

def _unpack(res, fallback):
    if isinstance(res, dict):
        return (float(res["p1"]), float(res["pn"]), float(res["p2"]), float(res["lam_h"]), float(res["lam_a"]))
    return fallback

def _call_v9(df, home_team, away_team, c1, cn, c2, m):
    try:
        params = inspect.signature(predict_v9_genesis).parameters
        kw = {}
        if "c1" in params: kw.update({"c1": c1, "cn": cn, "c2": c2})
        for k_meta, k_fn in (("v4c", m), ("cloud_params", m), ("meta", m), ("genesis_genes", m.get("genesis_genes")), ("genes", m.get("genesis_genes"))):
            if k_meta in params:
                kw[k_meta] = k_fn
                break
        return predict_v9_genesis(df, home_team, away_team, **kw)
    except Exception:
        return None

def get_base_preds(df, home_team, away_team, c1=None, cn=None, c2=None, meta=None):
    m = meta if isinstance(meta, dict) else {}
    t1_4, tn_4, t2_4, l1_4, l2_4 = calc_v4_meta(df, home_team, away_team, C_val=m.get("C", 0.5), alpha=m.get("alpha", 0.8))
    s4 = max(1.0, t1_4 + tn_4 + t2_4)
    v4_p = (t1_4 / s4, tn_4 / s4, t2_4 / s4, float(l1_4), float(l2_4))

    t1_5, tn_5, t2_5, l1_5, l2_5 = calc_v5_darwin(df, home_team, away_team, cloud_genome=m.get("darwin_genes"))
    s5 = max(1.0, t1_5 + tn_5 + t2_5)
    v5_p = (t1_5 / s5, tn_5 / s5, t2_5 / s5, float(l1_5), float(l2_5))

    q = predict_v6_quant(df, home_team, away_team, c1=c1, cn=cn, c2=c2, cloud_params=m.get("quant_params"))
    v6_p = _unpack(q, v5_p)

    ax = predict_v7_apex(df, home_team, away_team, darwin_genes=m.get("darwin_genes"), quant_params=m.get("quant_params"), apex_params=m.get("apex_params"), pre_v5=(t1_5, tn_5, t2_5, l1_5, l2_5), pre_v6=q)
    v7_p = _unpack(ax, v5_p)

    v9_p = _unpack(_call_v9(df, home_team, away_team, c1, cn, c2, m), v7_p)
    return (v4_p, v5_p, v6_p, v7_p, v9_p)

def predict_v8_oracle(df, home_team, away_team, c1=None, cn=None, c2=None, v4c=None, pre=None):
    if df is None or len(df) < 10:
        return None
    meta = v4c if isinstance(v4c, dict) else {}
    cfg = meta.get("oracle_params") if isinstance(meta.get("oracle_params"), dict) else _DEF_V8
    preds = pre if (pre is not None and len(pre) == 5) else get_base_preds(df, home_team, away_team, c1, cn, c2, meta)

    ws = np.clip(np.array([float(cfg.get(k, _DEF_V8[k])) for k in ("w4", "w5", "w6", "w7", "w9")], dtype=float), 0.05, 0.70)
    ws = ws / ws.sum()

    mat = np.array([x[:3] for x in preds], dtype=float)
    p = ws @ mat
    p[1] = np.clip(p[1] + float(cfg.get("draw_boost", 0.02)), 0.10, 0.48)
    p = p / p.sum()

    sharp_tag = ""
    if c1 and cn and c2 and min(c1, cn, c2) > 1.01:
        imp = np.array([1.0 / float(c1), 1.0 / float(cn), 1.0 / float(c2)], dtype=float)
        imp = imp / imp.sum()
        sw = float(np.clip(cfg.get("sharp_w", 0.12), 0.0, 0.35))
        p = (1.0 - sw) * p + sw * imp
        p = p / p.sum()
        sharp_tag = f" • SmartMoney {int(round(sw * 100))}%"

    agree = float(np.clip(1.0 - np.std(mat, axis=0).mean() * 3.2, 0.0, 1.0))
    lam_h = float(ws @ np.array([x[3] for x in preds]))
    lam_a = float(ws @ np.array([x[4] for x in preds]))
    return {"p1": round(float(p[0]), 4), "pn": round(float(p[1]), 4), "p2": round(float(p[2]), 4), "lam_h": round(lam_h, 2), "lam_a": round(lam_a, 2), "agree": int(round(agree * 100)), "sharp_tag": sharp_tag}

def evolve_oracle(df, v4c=None, seed_oracle=None, n_iter=55):
    from oracle_evo import run_evolve_oracle
    return run_evolve_oracle(df, v4c=v4c, seed_oracle=seed_oracle, n_iter=n_iter)


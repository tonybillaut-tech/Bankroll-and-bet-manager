import numpy as np
from moteur import calc_v4_meta, calc_v5_darwin
from quant import prepare_quant_df, predict_v6_quant
from apex import predict_v7_apex

_DEF_V8 = {"w4": 0.15, "w5": 0.35, "w6": 0.25, "w7": 0.25, "draw_boost": 0.02, "sharp_w": 0.12}

def predict_v8_oracle(df, home_team, away_team, c1=None, cn=None, c2=None, v4c=None, pre=None):
    if df is None or len(df) < 10:
        return None
    meta = v4c if isinstance(v4c, dict) else {}
    cfg = meta.get("oracle_params") if isinstance(meta.get("oracle_params"), dict) else _DEF_V8

    if pre is not None:
        v4_p, v5_p, v6_p, v7_p = pre
    else:
        t1_4, tn_4, t2_4, l1_4, l2_4 = calc_v4_meta(df, home_team, away_team, C_val=meta.get("C", 0.5), alpha=meta.get("alpha", 0.8))
        s4 = max(1.0, t1_4 + tn_4 + t2_4)
        v4_p = (t1_4 / s4, tn_4 / s4, t2_4 / s4, float(l1_4), float(l2_4))

        t1_5, tn_5, t2_5, l1_5, l2_5 = calc_v5_darwin(df, home_team, away_team, cloud_genome=meta.get("darwin_genes"))
        s5 = max(1.0, t1_5 + tn_5 + t2_5)
        v5_p = (t1_5 / s5, tn_5 / s5, t2_5 / s5, float(l1_5), float(l2_5))

        q = predict_v6_quant(df, home_team, away_team, c1=c1, cn=cn, c2=c2, cloud_params=meta.get("quant_params"))
        v6_p = (q["p1"], q["pn"], q["p2"], q["lam_h"], q["lam_a"]) if q else v5_p

        ax = predict_v7_apex(df, home_team, away_team, darwin_genes=meta.get("darwin_genes"), quant_params=meta.get("quant_params"), apex_params=meta.get("apex_params"), pre_v5=(t1_5, tn_5, t2_5, l1_5, l2_5), pre_v6=q)
        v7_p = (ax["p1"], ax["pn"], ax["p2"], ax["lam_h"], ax["lam_a"]) if ax else v5_p

    ws = np.clip(np.array([float(cfg.get("w4", 0.15)), float(cfg.get("w5", 0.35)), float(cfg.get("w6", 0.25)), float(cfg.get("w7", 0.25))], dtype=float), 0.05, 0.80)
    ws = ws / ws.sum()

    mat = np.array([v4_p[:3], v5_p[:3], v6_p[:3], v7_p[:3]], dtype=float)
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
    lam_h = float(ws @ np.array([v4_p[3], v5_p[3], v6_p[3], v7_p[3]]))
    lam_a = float(ws @ np.array([v4_p[4], v5_p[4], v6_p[4], v7_p[4]]))

    return {"p1": round(float(p[0]), 4), "pn": round(float(p[1]), 4), "p2": round(float(p[2]), 4), "lam_h": round(lam_h, 2), "lam_a": round(lam_a, 2), "agree": int(round(agree * 100)), "sharp_tag": sharp_tag}

def evolve_oracle(df, v4c=None, seed_oracle=None, n_iter=55):
    d = prepare_quant_df(df)
    if d is None or len(d) < 65:
        return dict(_DEF_V8), -999.0, 0
    meta = v4c if isinstance(v4c, dict) else {}
    has_odds = {"B365H", "B365D", "B365A"}.issubset(d.columns)

    cache, err_m, draw_err, mkt_gain = [], np.zeros(4), 0.0, 0.0
    for i in range(60, len(d)):
        row = d.iloc[i]
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        sub_long, sub_short = d.iloc[:max(60, (i // 50) * 50)], d.iloc[max(0, i - 85):i]
        t1_4, tn_4, t2_4, l1_4, l2_4 = calc_v4_meta(sub_long, row["HomeTeam"], row["AwayTeam"], C_val=meta.get("C", 0.5), alpha=meta.get("alpha", 0.8))
        s4 = max(1.0, t1_4 + tn_4 + t2_4)
        v4_p = (t1_4 / s4, tn_4 / s4, t2_4 / s4, float(l1_4), float(l2_4))
        t1_5, tn_5, t2_5, l1_5, l2_5 = calc_v5_darwin(sub_long, row["HomeTeam"], row["AwayTeam"], cloud_genome=meta.get("darwin_genes"))
        s5 = max(1.0, t1_5 + tn_5 + t2_5)
        v5_p = (t1_5 / s5, tn_5 / s5, t2_5 / s5, float(l1_5), float(l2_5))
        q = predict_v6_quant(sub_short, row["HomeTeam"], row["AwayTeam"], c1=c1_o, cn=cn_o, c2=c2_o, cloud_params=meta.get("quant_params"))
        v6_p = (q["p1"], q["pn"], q["p2"], q["lam_h"], q["lam_a"]) if q else v5_p
        ax = predict_v7_apex(sub_short, row["HomeTeam"], row["AwayTeam"], darwin_genes=meta.get("darwin_genes"), quant_params=meta.get("quant_params"), apex_params=meta.get("apex_params"), pre_v5=(t1_5, tn_5, t2_5, l1_5, l2_5), pre_v6=q)
        v7_p = (ax["p1"], ax["pn"], ax["p2"], ax["lam_h"], ax["lam_a"]) if ax else v5_p

        y = np.array([1.0, 0.0, 0.0]) if row["FTR"] == "H" else (np.array([0.0, 1.0, 0.0]) if row["FTR"] == "D" else np.array([0.0, 0.0, 1.0]))
        preds = [np.array(v4_p[:3]), np.array(v5_p[:3]), np.array(v6_p[:3]), np.array(v7_p[:3])]
        for m_i, pr in enumerate(preds):
            err_m[m_i] += float(np.sum((pr - y) ** 2))
        p_mean = sum(preds) / 4.0
        draw_err += float(y[1] - p_mean[1])
        imp = np.array([1.0 / c1_o, 1.0 / cn_o, 1.0 / c2_o])
        imp = imp / imp.sum()
        mkt_gain += float(np.sum((p_mean - y) ** 2) - np.sum((imp - y) ** 2))
        cache.append((row["FTR"], c1_o, cn_o, c2_o, (v4_p, v5_p, v6_p, v7_p)))

    bounds = {"w4": (0.05, 0.50), "w5": (0.10, 0.65), "w6": (0.10, 0.60), "w7": (0.10, 0.65), "draw_boost": (-0.04, 0.08), "sharp_w": (0.00, 0.30)}
    keys = list(bounds.keys())
    rng = np.random.default_rng()

    def _eval(cfg):
        cap, mise_tot, paris, brier_s = 100.0, 0.0, 0, 0.0
        for ftr, c1_o, cn_o, c2_o, pre_t in cache:
            r = predict_v8_oracle(d, "", "", c1=c1_o, cn=cn_o, c2=c2_o, v4c={"oracle_params": cfg}, pre=pre_t)
            y = (1.0, 0.0, 0.0) if ftr == "H" else ((0.0, 1.0, 0.0) if ftr == "D" else (0.0, 0.0, 1.0))
            brier_s += (r["p1"] - y[0]) ** 2 + (r["pn"] - y[1]) ** 2 + (r["p2"] - y[2]) ** 2
            t3v, t3d = max(0.01, r["p1"]), max(0.01, r["p2"])
            top_p = max(t3v, t3d)
            for side, ct, cr in [("H", 1.0 + t3d / t3v, c1_o * (cn_o - 1.0) / cn_o), ("A", 1.0 + t3v / t3d, c2_o * (cn_o - 1.0) / cn_o)]:
                p_side = t3v if side == "H" else t3d
                if p_side == top_p and cr > ct * 1.10 and 1.90 <= cr <= 3.50 and cap > 1.0:
                    cr_safe = max(1.01, float(cr))
                    mise = min(cap, ((cap / 20.0) / (cr_safe - 1.0)) * (float(ct) / cr_safe))
                    paris += 1; mise_tot += mise
                    cap += mise * (cr - 1.0) if ftr == side else (0.0 if ftr == "D" else -mise)
                    break
        roi = round(((cap - 100.0) / max(1.0, mise_tot)) * 100.0, 1)
        brier = brier_s / max(1, len(cache))
        sc = (roi - max(0.0, (brier - 0.58) * 120.0)) if paris >= 8 else (roi - 50.0)
        return sc, roi, paris

    best_cfg = dict(seed_oracle) if isinstance(seed_oracle, dict) and all(k in seed_oracle for k in keys) else dict(_DEF_V8)
    best_sc, best_roi, best_p = _eval(best_cfg)

    inv_err = 1.0 / np.maximum(0.05, err_m / max(1, len(cache)))
    inv_err = inv_err / inv_err.sum()
    directed = {
        "w4": round(float(np.clip(inv_err[0], 0.05, 0.50)), 4),
        "w5": round(float(np.clip(inv_err[1], 0.10, 0.65)), 4),
        "w6": round(float(np.clip(inv_err[2], 0.10, 0.60)), 4),
        "w7": round(float(np.clip(inv_err[3], 0.10, 0.65)), 4),
        "draw_boost": round(float(np.clip(draw_err / max(1, len(cache)), -0.04, 0.08)), 4),
        "sharp_w": round(float(np.clip(0.18 if mkt_gain > 0 else 0.06, 0.0, 0.30)), 4),
    }
    sc_d, roi_d, p_d = _eval(directed)
    if sc_d > best_sc:
        best_sc, best_cfg, best_roi, best_p = sc_d, directed, roi_d, p_d

    for step in range(n_iter):
        scale = 0.22 * (1.0 - step / max(1, n_iter)) + 0.02
        cand = {k: round(float(np.clip(best_cfg[k] + rng.normal(0.0, (bounds[k][1] - bounds[k][0]) * scale), bounds[k][0], bounds[k][1])), 4) for k in keys}
        sc_c, roi_c, p_c = _eval(cand)
        if sc_c > best_sc:
            best_sc, best_cfg, best_roi, best_p = sc_c, cand, roi_c, p_c
    return best_cfg, best_roi, best_p
        

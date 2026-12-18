import numpy as np
from quant import prepare_quant_df
from oracle import _DEF_V8, get_base_preds, predict_v8_oracle
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

def run_evolve_oracle(df, v4c=None, seed_oracle=None, n_iter=55):
    d = prepare_quant_df(df)
    if d is None or len(d) < 65:
        return dict(_DEF_V8), -999.0, 0
    meta = v4c if isinstance(v4c, dict) else {}
    has_odds = {"B365H", "B365D", "B365A"}.issubset(d.columns)

    cache, err_m, draw_err, mkt_gain = [], np.zeros(5), 0.0, 0.0
    for i in range(60, len(d)):
        row = d.iloc[i]
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        preds = get_base_preds(d.iloc[:i], row["HomeTeam"], row["AwayTeam"], c1_o, cn_o, c2_o, meta)
        y = np.array([1.0, 0.0, 0.0]) if row["FTR"] == "H" else (np.array([0.0, 1.0, 0.0]) if row["FTR"] == "D" else np.array([0.0, 0.0, 1.0]))
        for m_i, pr in enumerate(preds):
            err_m[m_i] += float(np.sum((np.array(pr[:3]) - y) ** 2))
        p_mean = sum(np.array(pr[:3]) for pr in preds) / 5.0
        draw_err += float(y[1] - p_mean[1])
        imp = np.array([1.0 / c1_o, 1.0 / cn_o, 1.0 / c2_o]); imp /= imp.sum()
        mkt_gain += float(np.sum((p_mean - y) ** 2) - np.sum((imp - y) ** 2))
        cache.append((row["FTR"], c1_o, cn_o, c2_o, preds))

    bounds = {"w4": (0.05, 0.45), "w5": (0.05, 0.55), "w6": (0.05, 0.55), "w7": (0.10, 0.65), "w9": (0.10, 0.65), "draw_boost": (-0.04, 0.08), "sharp_w": (0.00, 0.30)}
    keys = list(bounds.keys())
    rng = np.random.default_rng()
    p_min = PROB_MIN_PCT / 100.0

    def _eval(cfg):
        cap, mise_tot, paris, brier_s = 100.0, 0.0, 0, 0.0
        for ftr, c1_o, cn_o, c2_o, pre_t in cache:
            r = predict_v8_oracle(d, "", "", c1=c1_o, cn=cn_o, c2=c2_o, v4c={"oracle_params": cfg}, pre=pre_t)
            y = (1.0, 0.0, 0.0) if ftr == "H" else ((0.0, 1.0, 0.0) if ftr == "D" else (0.0, 0.0, 1.0))
            brier_s += (r["p1"] - y[0]) ** 2 + (r["pn"] - y[1]) ** 2 + (r["p2"] - y[2]) ** 2
            probs, odds, sides = (r["p1"], r["pn"], r["p2"]), (c1_o, cn_o, c2_o), ("H", "D", "A")
            idx = int(np.argmax(probs))
            p_best, cr = probs[idx], float(odds[idx])
            ct = 1.0 / max(0.05, p_best)
            if p_best > p_min and cr > ct and COTE_MIN <= cr <= COTE_MAX and cap > 1.0:
                mise = min(cap, ((cap / 20.0) / max(0.05, cr - 1.0)) * (ct / cr))
                paris += 1; mise_tot += mise
                cap += mise * (cr - 1.0) if ftr == sides[idx] else -mise
        roi = round(((cap - 100.0) / max(1.0, mise_tot)) * 100.0, 1)
        brier = brier_s / max(1, len(cache))
        sc = (roi - max(0.0, (brier - 0.58) * 120.0)) if paris >= 8 else (roi - 50.0)
        return sc, roi, paris

    best_cfg = dict(seed_oracle) if isinstance(seed_oracle, dict) and all(k in seed_oracle for k in keys) else dict(_DEF_V8)
    best_sc, best_roi, best_p = _eval(best_cfg)

    inv_err = 1.0 / np.maximum(0.05, err_m / max(1, len(cache))); inv_err /= inv_err.sum()
    directed = {k: round(float(np.clip(inv_err[i], bounds[k][0], bounds[k][1])), 4) for i, k in enumerate(("w4", "w5", "w6", "w7", "w9"))}
    directed["draw_boost"] = round(float(np.clip(draw_err / max(1, len(cache)), -0.04, 0.08)), 4)
    directed["sharp_w"] = round(float(np.clip(0.18 if mkt_gain > 0 else 0.06, 0.0, 0.30)), 4)
    sc_d, roi_d, p_d = _eval(directed)
    if sc_d > best_sc: best_sc, best_cfg, best_roi, best_p = sc_d, directed, roi_d, p_d

    for step in range(n_iter):
        scale = 0.22 * (1.0 - step / max(1, n_iter)) + 0.02
        cand = {k: round(float(np.clip(best_cfg[k] + rng.normal(0.0, (bounds[k][1] - bounds[k][0]) * scale), bounds[k][0], bounds[k][1])), 4) for k in keys}
        sc_c, roi_c, p_c = _eval(cand)
        if sc_c > best_sc: best_sc, best_cfg, best_roi, best_p = sc_c, cand, roi_c, p_c
    return best_cfg, best_roi, best_p

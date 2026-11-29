import numpy as np
from moteur import calc_v5_darwin
from quant import prepare_quant_df, predict_v6_quant


def predict_v7_apex(df, home_team, away_team, darwin_genes=None, quant_params=None, apex_params=None, pre_v5=None, pre_v6=None):
    if df is None or len(df) < 10:
        return None

    cfg = apex_params if isinstance(apex_params, dict) else {}
    w_darwin = float(cfg.get("w_darwin", 0.55))
    fatigue_shift = float(cfg.get("fatigue_shift", 0.25))
    consensus_min = float(cfg.get("consensus_min", 0.72))

    if pre_v5 is not None:
        d1, dn, d2, dl1, dl2 = pre_v5
    else:
        d1, dn, d2, dl1, dl2 = calc_v5_darwin(df, home_team, away_team, cloud_genome=darwin_genes)

    if pre_v6 is not None:
        q_res = pre_v6
    else:
        q_res = predict_v6_quant(df, home_team, away_team, cloud_params=quant_params)

    if not q_res:
        tot = max(1.0, d1 + dn + d2)
        return {
            "p1": round(d1 / tot, 4),
            "pn": round(dn / tot, 4),
            "p2": round(d2 / tot, 4),
            "lam_h": round(float(dl1), 2),
            "lam_a": round(float(dl2), 2),
            "w_d": 1.0,
            "consensus": 1.0,
            "rest_days": (None, None),
        }

    tot_d = max(1.0, d1 + dn + d2)
    pd_vec = np.array([d1 / tot_d, dn / tot_d, d2 / tot_d], dtype=float)
    pq_vec = np.array([q_res["p1"], q_res["pn"], q_res["p2"]], dtype=float)

    # Bascule dynamique vers Quant en cas de fatigue calendrier détectée
    fh, fa = q_res.get("fatigue", (1.0, 1.0))
    fat_alert = abs(1.0 - fh) + abs(1.0 - fa)
    eff_w_d = float(np.clip(w_darwin - (fatigue_shift if fat_alert > 0.04 else 0.0), 0.15, 0.90))
    eff_w_q = 1.0 - eff_w_d

    # Indice de consensus parental (1.0 = accord parfait entre Darwin et Quant)
    consensus = float(np.clip(1.0 - 0.5 * np.abs(pd_vec - pq_vec).sum(), 0.0, 1.0))
    p_blend = eff_w_d * pd_vec + eff_w_q * pq_vec

    # Si désaccord parental fort (< consensus_min), tempère légèrement les extrêmes
    if consensus < consensus_min:
        p_blend = 0.85 * p_blend + 0.15 * np.array([0.44, 0.27, 0.29])

    p_blend = p_blend / p_blend.sum()
    lam_h = eff_w_d * float(dl1) + eff_w_q * float(q_res["lam_h"])
    lam_a = eff_w_d * float(dl2) + eff_w_q * float(q_res["lam_a"])

    return {
        "p1": round(float(p_blend), 4),
        "pn": round(float(p_blend), 4),
        "p2": round(float(p_blend), 4),
        "lam_h": round(float(lam_h), 2),
        "lam_a": round(float(lam_a), 2),
        "w_d": round(eff_w_d, 2),
        "consensus": round(consensus, 2),
        "rest_days": q_res.get("rest_days", (None, None)),
    }


def evolve_apex(df, darwin_genes=None, quant_params=None, seed_apex=None, n_iter=70):
    d = prepare_quant_df(df)
    if d is None or len(d) < 65:
        return {"w_darwin": 0.55, "fatigue_shift": 0.25, "consensus_min": 0.72}, -999.0, 0

    has_odds = {"B365H", "B365D", "B365A"}.issubset(d.columns)
    cache = []
    for i in range(60, len(d)):
        row = d.iloc[i]
        v5_out = calc_v5_darwin(d.iloc[:max(60, (i // 50) * 50)], row["HomeTeam"], row["AwayTeam"], cloud_genome=darwin_genes)
        v6_out = predict_v6_quant(d.iloc[max(0, i - 85):i], row["HomeTeam"], row["AwayTeam"], cloud_params=quant_params)
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        cache.append((row["FTR"], c1_o, cn_o, c2_o, v5_out, v6_out))

    bounds = {
        "w_darwin": (0.15, 0.85),
        "fatigue_shift": (0.00, 0.45),
        "consensus_min": (0.55, 0.90),
    }
    keys = list(bounds.keys())
    rng = np.random.default_rng()

    def _eval(cfg):
        cap, mise_tot, paris = 100.0, 0.0, 0
        for ftr, c1_o, cn_o, c2_o, v5_out, v6_out in cache:
            res = predict_v7_apex(d, "", "", apex_params=cfg, pre_v5=v5_out, pre_v6=v6_out)
            if not res:
                continue
            t3v, t3d = max(0.01, res["p1"]), max(0.01, res["p2"])
            for side, ct, cr in [("H", 1.0 + t3d / t3v, c1_o * (cn_o - 1.0) / cn_o), ("A", 1.0 + t3v / t3d, c2_o * (cn_o - 1.0) / cn_o)]:
                if cr > ct * 1.10 and 1.90 <= cr <= 3.50 and cap > 1.0:
                    mise = min(cap, ((cap * 0.05) * (cr / 2.0)) / (cr - 1.0))
                    paris += 1
                    mise_tot += mise
                    if ftr == side:
                        cap += mise * (cr - 1.0)
                    elif ftr != "D":
                        cap -= mise
                    break
        return round(((cap - 100.0) / max(1.0, mise_tot)) * 100.0, 1), paris

    best_cfg = dict(seed_apex) if isinstance(seed_apex, dict) and all(k in seed_apex for k in keys) else {"w_darwin": 0.55, "fatigue_shift": 0.25, "consensus_min": 0.72}
    best_roi, best_p = _eval(best_cfg)
    best_sc = best_roi if best_p >= 8 else (best_roi - 50.0)

    for step in range(n_iter):
        shock = (step % 5 == 0)
        scale = 0.55 if shock else (0.25 * (1.0 - step / max(1, n_iter)) + 0.03)
        cand = {}
        for k in keys:
            lo, hi = bounds[k]
            val = best_cfg[k] + rng.normal(0.0, (hi - lo) * scale)
            cand[k] = round(float(np.clip(val, lo, hi)), 4)
        roi_c, p_c = _eval(cand)
        sc_c = roi_c if p_c >= 8 else (roi_c - 50.0)
        if sc_c > best_sc:
            best_sc, best_cfg, best_roi, best_p = sc_c, cand, roi_c, p_c

    return best_cfg, best_roi, best_p
  

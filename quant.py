import numpy as np
import pandas as pd
from scipy.stats import poisson


def _num_col(df, col, fallback_arr):
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").fillna(pd.Series(fallback_arr, index=df.index)).to_numpy(dtype=float)
    return np.asarray(fallback_arr, dtype=float)


def prepare_quant_df(df):
    if df is None or len(df) < 10:
        return None
    d = df.copy()
    if "_quant_ready" in d.columns:
        return d
    if "Date" in d.columns:
        d["_dt"] = pd.to_datetime(d["Date"], dayfirst=True, errors="coerce")
        d = d.sort_values("_dt").reset_index(drop=True)
    else:
        d["_dt"] = pd.NaT

    fthg = pd.to_numeric(d["FTHG"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
    ftag = pd.to_numeric(d["FTAG"], errors="coerce").fillna(0.0).to_numpy(dtype=float)

    if "xG" in d.columns and "xGA" in d.columns:
        xg_h = _num_col(d, "xG", fthg)
        xg_a = _num_col(d, "xGA", ftag)
    else:
        hst = _num_col(d, "HST", fthg * 3.0)
        ast = _num_col(d, "AST", ftag * 3.0)
        hs = _num_col(d, "HS", hst * 2.5)
        as_ = _num_col(d, "AS", ast * 2.5)
        xg_h = 0.32 * hst + 0.06 * np.maximum(0.0, hs - hst)
        xg_a = 0.32 * ast + 0.06 * np.maximum(0.0, as_ - ast)

    hc = _num_col(d, "HC", np.full(len(d), 5.0))
    ac = _num_col(d, "AC", np.full(len(d), 4.5))

    d["_fthg"] = fthg
    d["_ftag"] = ftag
    d["_xgh"] = xg_h
    d["_xga"] = xg_a
    d["_hc"] = hc
    d["_ac"] = ac
    d["_quant_ready"] = True
    return d


def predict_v6_quant(df, home_team, away_team, c1=None, cn=None, c2=None, cloud_params=None):
    d = prepare_quant_df(df)
    if d is None or len(d) < 10:
        return None

    cfg = cloud_params if isinstance(cloud_params, dict) else {}
    decay_long = float(cfg.get("decay_long", 0.012))
    decay_short = float(cfg.get("decay_short", 0.095))
    w_short = float(cfg.get("w_short", 0.35))
    w_xg = float(cfg.get("w_xg", 0.62))
    w_corn = float(cfg.get("w_corn", 0.12))
    fat_pen = float(cfg.get("fat_pen", 0.08))
    rho = float(cfg.get("rho", -0.12))

    n = len(d)
    idx_rev = np.arange(n - 1, -1, -1, dtype=float)
    w_l = np.exp(-decay_long * idx_rev)
    w_s = np.exp(-decay_short * idx_rev)

    perf_h = (1.0 - w_xg) * d["_fthg"].to_numpy() + w_xg * d["_xgh"].to_numpy()
    perf_a = (1.0 - w_xg) * d["_ftag"].to_numpy() + w_xg * d["_xga"].to_numpy()

    hc = d["_hc"].to_numpy()
    ac = d["_ac"].to_numpy()
    tot_c = np.maximum(1.0, hc + ac)
    dom_h = (hc / tot_c) / 0.53
    dom_a = (ac / tot_c) / 0.47
    perf_h = perf_h * (1.0 - w_corn + w_corn * np.clip(dom_h, 0.6, 1.5))
    perf_a = perf_a * (1.0 - w_corn + w_corn * np.clip(dom_a, 0.6, 1.5))

    avg_h_l = max(0.2, float(np.average(perf_h, weights=w_l)))
    avg_a_l = max(0.2, float(np.average(perf_a, weights=w_l)))
    avg_h_s = max(0.2, float(np.average(perf_h, weights=w_s)))
    avg_a_s = max(0.2, float(np.average(perf_a, weights=w_s)))

    h_mask = (d["HomeTeam"] == home_team).to_numpy()
    a_mask = (d["AwayTeam"] == away_team).to_numpy()

    if h_mask.sum() >= 3:
        att_h_l = float(np.average(perf_h[h_mask], weights=w_l[h_mask])) / avg_h_l
        def_h_l = float(np.average(perf_a[h_mask], weights=w_l[h_mask])) / avg_a_l
        att_h_s = float(np.average(perf_h[h_mask], weights=w_s[h_mask])) / avg_h_s
        def_h_s = float(np.average(perf_a[h_mask], weights=w_s[h_mask])) / avg_a_s
        att_h = (1.0 - w_short) * att_h_l + w_short * att_h_s
        def_h = (1.0 - w_short) * def_h_l + w_short * def_h_s
    else:
        att_h, def_h = 1.0, 1.0

    if a_mask.sum() >= 3:
        att_a_l = float(np.average(perf_a[a_mask], weights=w_l[a_mask])) / avg_a_l
        def_a_l = float(np.average(perf_h[a_mask], weights=w_l[a_mask])) / avg_h_l
        att_a_s = float(np.average(perf_a[a_mask], weights=w_s[a_mask])) / avg_a_s
        def_a_s = float(np.average(perf_h[a_mask], weights=w_s[a_mask])) / avg_h_s
        att_a = (1.0 - w_short) * att_a_l + w_short * att_a_s
        def_a = (1.0 - w_short) * def_a_l + w_short * def_a_s
    else:
        att_a, def_a = 1.0, 1.0

    fatigue_h, fatigue_a = 1.0, 1.0
    rest_h_days, rest_a_days = None, None
    if d["_dt"].notna().any():
        last_dt = d["_dt"].iloc[-1]
        h_all = d[(d["HomeTeam"] == home_team) | (d["AwayTeam"] == home_team)]
        a_all = d[(d["HomeTeam"] == away_team) | (d["AwayTeam"] == away_team)]
        if len(h_all) > 0 and pd.notna(h_all["_dt"].iloc[-1]):
            rest_h_days = max(1, int((last_dt - h_all["_dt"].iloc[-1]).days))
            if rest_h_days <= 3:
                fatigue_h -= fat_pen
            elif rest_h_days >= 7:
                fatigue_h += fat_pen * 0.4
        if len(a_all) > 0 and pd.notna(a_all["_dt"].iloc[-1]):
            rest_a_days = max(1, int((last_dt - a_all["_dt"].iloc[-1]).days))
            if rest_a_days <= 3:
                fatigue_a -= fat_pen
                if a_all["AwayTeam"].iloc[-1] == away_team:
                    fatigue_a -= fat_pen * 0.35
            elif rest_a_days >= 7:
                fatigue_a += fat_pen * 0.4

    base_h = (1.0 - w_short) * avg_h_l + w_short * avg_h_s
    base_a = (1.0 - w_short) * avg_a_l + w_short * avg_a_s

    lam_h = float(np.clip(base_h * att_h * def_a * fatigue_h, 0.25, 4.3))
    lam_a = float(np.clip(base_a * att_a * def_h * fatigue_a, 0.20, 4.1))

    max_g = 8
    p_h_vec = poisson.pmf(np.arange(max_g), lam_h)
    p_a_vec = poisson.pmf(np.arange(max_g), lam_a)
    mat = np.outer(p_h_vec, p_a_vec)

    dc = np.ones_like(mat)
    dc.put(0, max(0.0, 1.0 - lam_h * lam_a * rho))
    dc.put(1, max(0.0, 1.0 + lam_h * rho))
    dc.put(max_g, max(0.0, 1.0 + lam_a * rho))
    dc.put(max_g + 1, max(0.0, 1.0 - rho))
    mat = mat * dc
    mat = mat / mat.sum()

    p1 = float(np.tril(mat, -1).sum())
    pn = float(np.trace(mat))
    p2 = float(np.triu(mat, 1).sum())

    return {
        "p1": round(p1, 4),
        "pn": round(pn, 4),
        "p2": round(p2, 4),
        "lam_h": round(lam_h, 2),
        "lam_a": round(lam_a, 2),
        "rest_days": (rest_h_days, rest_a_days),
        "fatigue": (round(fatigue_h, 3), round(fatigue_a, 3)),
    }


def evolve_quant(df, seed_params=None, n_iter=100):
    d = prepare_quant_df(df)
    if d is None or len(d) < 65:
        return {"decay_long": 0.012, "decay_short": 0.095, "w_short": 0.35, "w_xg": 0.62, "w_corn": 0.12, "fat_pen": 0.08, "rho": -0.12}, -999.0, 0

    rng = np.random.default_rng()
    bounds = {
        "decay_long": (0.004, 0.025),
        "decay_short": (0.040, 0.180),
        "w_short": (0.15, 0.60),
        "w_xg": (0.30, 0.85),
        "w_corn": (0.00, 0.30),
        "fat_pen": (0.02, 0.15),
        "rho": (-0.18, -0.02),
    }
    keys = list(bounds.keys())
    has_odds = {"B365H", "B365D", "B365A"}.issubset(d.columns)

    def _eval(cfg):
        cap, mise_tot, paris = 100.0, 0.0, 0
        for i in range(60, len(d)):
            row = d.iloc[i]
            res = predict_v6_quant(d.iloc[max(0, i - 85):i], row["HomeTeam"], row["AwayTeam"], cloud_params=cfg)
            if not res:
                continue
            t3v, t3d = max(0.01, res["p1"]), max(0.01, res["p2"])
            top_p = max(t3v, t3d)
            c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
            for side, ct, cr in [("H", 1.0 + t3d / t3v, c1_o * (cn_o - 1.0) / cn_o), ("A", 1.0 + t3v / t3d, c2_o * (cn_o - 1.0) / cn_o)]:
                p_side = t3v if side == "H" else t3d
                if p_side == top_p and cr > ct * 1.10 and 1.90 <= cr <= 3.50 and cap > 1.0:
                    cr_safe = max(1.01, float(cr))
                    mise = min(cap, ((cap / 20.0) / (cr_safe - 1.0)) * (float(ct) / cr_safe))
                    paris += 1
                    mise_tot += mise
                    if row["FTR"] == side:
                        cap += mise * (cr - 1.0)
                    elif row["FTR"] != "D":
                        cap -= mise
                    break
        roi = round(((cap - 100.0) / max(1.0, mise_tot)) * 100.0, 1)
        return roi, paris

    best_cfg = dict(seed_params) if isinstance(seed_params, dict) and all(k in seed_params for k in keys) else {k: round((lo + hi) / 2.0, 4) for k, (lo, hi) in bounds.items()}
    best_roi, best_p = _eval(best_cfg)
    best_sc = best_roi if best_p >= 8 else (best_roi - 50.0)

    stagnation = 0
    for step in range(n_iter):
        mutagen_shock = (step % 5 == 0) or (stagnation >= 12)
        scale = 0.65 if mutagen_shock else (0.30 * (1.0 - step / max(1, n_iter)) + 0.04)
        prob_gene = 0.90 if mutagen_shock else 0.55

        cand = {}
        for k in keys:
            lo, hi = bounds[k]
            if rng.random() < prob_gene:
                base_v = rng.uniform(lo, hi) if (mutagen_shock and rng.random() < 0.35) else best_cfg[k]
                val = base_v + rng.normal(0.0, (hi - lo) * scale)
                cand[k] = round(float(np.clip(val, lo, hi)), 4)
            else:
                cand[k] = best_cfg[k]

        roi_c, p_c = _eval(cand)
        sc_c = roi_c if p_c >= 8 else (roi_c - 50.0)
        if sc_c > best_sc:
            best_sc, best_cfg, best_roi, best_p = sc_c, cand, roi_c, p_c
            stagnation = 0
        else:
            stagnation += 1

    return best_cfg, best_roi, best_p
    

import numpy as np
import pandas as pd
from scipy.stats import poisson


def predict_v6_quant(df, home_team, away_team, c1=None, cn=None, c2=None, cloud_params=None):
    if df is None or len(df) < 10:
        return None

    cfg = cloud_params if isinstance(cloud_params, dict) else {}
    decay_q = float(cfg.get("decay", 0.012))
    w_xg = float(cfg.get("w_xg", 0.55))
    w_mkt = float(cfg.get("w_mkt", 0.18))

    d = df.copy()
    if "Date" in d.columns:
        d["_dt"] = pd.to_datetime(d["Date"], dayfirst=True, errors="coerce")
        d = d.sort_values("_dt").reset_index(drop=True)
    else:
        d["_dt"] = pd.NaT

    if "xG" in d.columns and "xGA" in d.columns:
        d["_xg_h"] = pd.to_numeric(d["xG"], errors="coerce").fillna(d["FTHG"])
        d["_xg_a"] = pd.to_numeric(d["xGA"], errors="coerce").fillna(d["FTAG"])
    else:
        hst = pd.to_numeric(d.get("HST", d["FTHG"] * 3), errors="coerce").fillna(d["FTHG"] * 3)
        ast = pd.to_numeric(d.get("AST", d["FTAG"] * 3), errors="coerce").fillna(d["FTAG"] * 3)
        hs = pd.to_numeric(d.get("HS", hst * 2.5), errors="coerce").fillna(hst * 2.5)
        as_ = pd.to_numeric(d.get("AS", ast * 2.5), errors="coerce").fillna(ast * 2.5)
        d["_xg_h"] = (1.0 - w_xg) * d["FTHG"] + w_xg * (0.31 * hst + 0.06 * np.maximum(0, hs - hst))
        d["_xg_a"] = (1.0 - w_xg) * d["FTAG"] + w_xg * (0.31 * ast + 0.06 * np.maximum(0, as_ - ast))

    n = len(d)
    weights = np.exp(-decay_q * (n - 1 - np.arange(n)))
    d["_w"] = weights

    avg_h = np.average(d["_xg_h"], weights=weights)
    avg_a = np.average(d["_xg_a"], weights=weights)

    h_rows = d[d["HomeTeam"] == home_team]
    a_rows = d[d["AwayTeam"] == away_team]

    att_h = (np.average(h_rows["_xg_h"], weights=h_rows["_w"]) / avg_h) if len(h_rows) >= 3 else 1.0
    def_h = (np.average(h_rows["_xg_a"], weights=h_rows["_w"]) / avg_a) if len(h_rows) >= 3 else 1.0
    att_a = (np.average(a_rows["_xg_a"], weights=a_rows["_w"]) / avg_a) if len(a_rows) >= 3 else 1.0
    def_a = (np.average(a_rows["_xg_h"], weights=a_rows["_w"]) / avg_h) if len(a_rows) >= 3 else 1.0

    fatigue_h, fatigue_a = 1.0, 1.0
    rest_h_days, rest_a_days = None, None
    if d["_dt"].notna().any():
        last_dt = d["_dt"].max()
        last_h = d[(d["HomeTeam"] == home_team) | (d["AwayTeam"] == home_team)]["_dt"].max()
        last_a = d[(d["HomeTeam"] == away_team) | (d["AwayTeam"] == away_team)]["_dt"].max()
        if pd.notna(last_h):
            rest_h_days = max(1, int((last_dt - last_h).days))
            if rest_h_days <= 3:
                fatigue_h = 0.93
            elif rest_h_days >= 7:
                fatigue_h = 1.03
        if pd.notna(last_a):
            rest_a_days = max(1, int((last_dt - last_a).days))
            if rest_a_days <= 3:
                fatigue_a = 0.93
            elif rest_a_days >= 7:
                fatigue_a = 1.03

    lam_h = float(np.clip(avg_h * att_h * def_a * fatigue_h, 0.25, 4.2))
    lam_a = float(np.clip(avg_a * att_a * def_h * fatigue_a, 0.20, 4.0))

    max_g = 8
    p_h_vec = poisson.pmf(np.arange(max_g), lam_h)
    p_a_vec = poisson.pmf(np.arange(max_g), lam_a)
    mat = np.outer(p_h_vec, p_a_vec)

    rho = -0.11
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

    if c1 and cn and c2 and min(c1, cn, c2) > 1.01 and w_mkt > 0:
        inv = np.array([1.0 / c1, 1.0 / cn, 1.0 / c2])
        mkt = inv / inv.sum()
        p1, pn, p2 = ((1.0 - w_mkt) * np.array([p1, pn, p2]) + w_mkt * mkt).tolist()

    return {
        "p1": round(float(p1), 4),
        "pn": round(float(pn), 4),
        "p2": round(float(p2), 4),
        "lam_h": round(lam_h, 2),
        "lam_a": round(lam_a, 2),
        "rest_days": (rest_h_days, rest_a_days),
        "fatigue": (fatigue_h, fatigue_a),
    }
    

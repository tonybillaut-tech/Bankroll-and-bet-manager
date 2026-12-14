import numpy as np
import pandas as pd
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

DEFAULT_GENES = {
    "window": 10,        # Fenêtre de forme (5 à 16 matchs)
    "vnd_weight": 0.60,  # 1.0 = pur V/N/D (Tony), 0.0 = pur Buts (Poisson)
    "home_boost": 1.15,  # Avantage domicile (0.80 à 1.50)
    "draw_sens": 1.00,   # Sensibilité au nul (0.70 à 1.35)
    "decay": 0.94,       # Décroissance temporelle (0.85 à 1.00)
    "min_prob": 50.0,    # Seuil de déclenchement (45 à 65 %)
}

def _team_stats(df: pd.DataFrame, team: str, win_n: int, decay: float, is_home: bool) -> dict:
    sub_all = df[(df["HomeTeam"] == team) | (df["AwayTeam"] == team)].tail(win_n)
    sub_loc = df[df["HomeTeam"] == team].tail(max(4, win_n // 2)) if is_home else df[df["AwayTeam"] == team].tail(max(4, win_n // 2))

    def _agg(sub):
        w_sum = v = n = d = gf = ga = 0.0
        rows = list(sub.iterrows())
        m = len(rows)
        for idx, (_, r) in enumerate(rows):
            res = r.get("FTR")
            if res not in ("H", "D", "A"):
                continue
            w = float(decay) ** (m - 1 - idx)
            w_sum += w
            if r.get("HomeTeam") == team:
                hg, ag = float(r.get("FTHG", 1.0) or 1.0), float(r.get("FTAG", 1.0) or 1.0)
                gf += w * hg
                ga += w * ag
                if res == "H": v += w
                elif res == "D": n += w
                else: d += w
            else:
                hg, ag = float(r.get("FTHG", 1.0) or 1.0), float(r.get("FTAG", 1.0) or 1.0)
                gf += w * ag
                ga += w * hg
                if res == "A": v += w
                elif res == "D": n += w
                else: d += w
        w_sum = max(1e-6, w_sum)
        return {"v": v / w_sum, "n": n / w_sum, "d": d / w_sum, "gf": gf / w_sum, "ga": ga / w_sum}

    g = _agg(sub_all)
    l = _agg(sub_loc)
    return {k: 0.55 * g[k] + 0.45 * l[k] for k in ("v", "n", "d", "gf", "ga")}

def eval_custom_algo(df: pd.DataFrame, eq1: str, eq2: str, genes: dict) -> tuple[float, float, float, float, float, str]:
    g = {**DEFAULT_GENES, **(genes or {})}
    if df is None or len(df) < 8 or not eq1 or not eq2:
        return 38.0, 31.0, 31.0, 1.35, 1.15, "🛠️ Studio IA"

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).reset_index(drop=True)
    win_n = int(max(5, min(16, g["window"])))
    decay = float(max(0.85, min(1.00, g["decay"])))
    vnd_w = float(max(0.0, min(1.0, g["vnd_weight"])))
    h_boost = float(max(0.80, min(1.50, g["home_boost"])))
    d_sens = float(max(0.70, min(1.35, g["draw_sens"])))

    s1 = _team_stats(sub, eq1, win_n, decay, is_home=True)
    s2 = _team_stats(sub, eq2, win_n, decay, is_home=False)

    # 1. Composante V/N/D (inspirée de Tony)
    p1_vnd = max(0.02, (s1["v"] + s2["d"]) * 0.5 * h_boost)
    pn_vnd = max(0.02, (s1["n"] + s2["n"]) * 0.5 * d_sens)
    p2_vnd = max(0.02, (s2["v"] + s1["d"]) * 0.5 / (h_boost ** 0.5))
    tot_vnd = p1_vnd + pn_vnd + p2_vnd
    p1_vnd, pn_vnd, p2_vnd = p1_vnd / tot_vnd, pn_vnd / tot_vnd, p2_vnd / tot_vnd

    # 2. Composante Buts / Poisson
    lam1 = float(np.clip(((s1["gf"] + s2["ga"]) * 0.5) * h_boost, 0.35, 3.6))
    lam2 = float(np.clip(((s2["gf"] + s1["ga"]) * 0.5) / (h_boost ** 0.35), 0.30, 3.2))
    k = np.arange(7)
    pmf1 = np.exp(-lam1) * (lam1 ** k) / np.array([1, 1, 2, 6, 24, 120, 720], dtype=float)
    pmf2 = np.exp(-lam2) * (lam2 ** k) / np.array([1, 1, 2, 6, 24, 120, 720], dtype=float)
    mat = np.outer(pmf1, pmf2)
    p1_poi = float(np.tril(mat, -1).sum())
    pn_poi = float(np.trace(mat)) * d_sens
    p2_poi = float(np.triu(mat, 1).sum())
    tot_poi = max(1e-6, p1_poi + pn_poi + p2_poi)
    p1_poi, pn_poi, p2_poi = p1_poi / tot_poi, pn_poi / tot_poi, p2_poi / tot_poi

    # Fusion pondérée
    p1 = (vnd_w * p1_vnd + (1.0 - vnd_w) * p1_poi) * 100.0
    pn = (vnd_w * pn_vnd + (1.0 - vnd_w) * pn_poi) * 100.0
    p2 = (vnd_w * p2_vnd + (1.0 - vnd_w) * p2_poi) * 100.0
    tot_f = max(1.0, p1 + pn + p2)
    p1, pn, p2 = round(p1 * 100.0 / tot_f, 1), round(pn * 100.0 / tot_f, 1), round(p2 * 100.0 / tot_f, 1)

    info = f"🛠️ Studio IA • Forme {win_n}m • V/N/D {int(round(vnd_w * 100))}%"
    return p1, pn, p2, round(lam1, 2), round(lam2, 2), info

def backtest_custom_algo(df: pd.DataFrame, genes: dict) -> dict:
    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(150).reset_index(drop=True)
    if len(sub) < 45:
        return {"paris": 0, "gagnes": 0, "wr": 0.0, "roi": 0.0, "gain": 0.0}

    has_odds = {"B365H", "B365D", "B365A"}.issubset(sub.columns)
    p_min = float((genes or {}).get("min_prob", PROB_MIN_PCT))
    cap = 100.0
    mise_tot = 0.0
    paris = gagnes = 0

    for i in range(40, len(sub)):
        row = sub.iloc[i]
        h, aw, ftr = row["HomeTeam"], row["AwayTeam"], row["FTR"]
        if ftr not in ("H", "D", "A"):
            continue
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        p1, pn, p2, _, _, _ = eval_custom_algo(sub.iloc[:i], h, aw, genes)
        tot = max(1.0, p1 + pn + p2)
        cands = [("H", p1, tot / max(1.0, p1), c1_o), ("D", pn, tot / max(1.0, pn), cn_o), ("A", p2, tot / max(1.0, p2), c2_o)]
        top_side, top_p, c_th, c_re = max(cands, key=lambda x: x[1])

        if top_p >= p_min and COTE_MIN <= c_re <= COTE_MAX and cap > 1.0:
            cr_safe = max(1.01, c_re)
            mkt_ratio = float(c_th) / cr_safe
            m = min(cap, ((cap / 20.0) / (cr_safe - 1.0)) * mkt_ratio)
            paris += 1
            mise_tot += m
            if ftr == top_side:
                gagnes += 1
                cap += m * (cr_safe - 1.0)
            else:
                cap -= m

    roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0 if mise_tot > 0 else 0.0
    wr = (gagnes / paris) * 100.0 if paris > 0 else 0.0
    return {"paris": paris, "gagnes": gagnes, "wr": round(wr, 1), "roi": round(roi, 1), "gain": round(cap - 100.0, 2)}
  

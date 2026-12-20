import numpy as np
import pandas as pd
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX
from custom_algo_red import (
    safe_red,
    has_red_cards,
    team_red_penalty,
    last_match_red_context,
    apply_suspension_penalty,
)

FORMULA_LABELS = {
    "hybrid": "⚖️ Hybride Linéaire",
    "poisson_rel": "📐 Poisson Relatif Ligue",
    "momentum_gd": "🚀 Momentum & Écart Buts",
    "consensus_geo": "🧬 Consensus Géométrique",
}

DEFAULT_GENES = {
    "formula": "hybrid", # Formule de calcul ("hybrid", "poisson_rel", "momentum_gd", "consensus_geo")
    "window": 10,        # Fenêtre de forme (5 à 16 matchs)
    "vnd_weight": 0.60,  # 1.0 = pur V/N/D, 0.0 = pur Buts
    "home_boost": 1.15,  # Avantage domicile (0.80 à 1.50)
    "draw_sens": 1.00,   # Sensibilité au nul (0.70 à 1.35)
    "decay": 0.94,       # Décroissance temporelle (0.85 à 1.00)
    "min_prob": 50.0,    # Seuil de déclenchement (45 à 65 %)
}

def _team_stats(df: pd.DataFrame, team: str, win_n: int, decay: float, is_home: bool) -> dict:
    has_rc = has_red_cards(df)
    sub_all = df[(df["HomeTeam"] == team) | (df["AwayTeam"] == team)].tail(win_n)
    sub_loc = df[df["HomeTeam"] == team].tail(max(4, win_n // 2)) if is_home else df[df["AwayTeam"] == team].tail(max(4, win_n // 2))

    def _agg(sub):
        w_sum = v = n = d = gf = ga = pts_mom = 0.0
        rows = list(sub.iterrows())
        m = len(rows)
        for idx, (_, r) in enumerate(rows):
            res = r.get("FTR")
            if res not in ("H", "D", "A"):
                continue
            w = float(decay) ** (m - 1 - idx)
            is_h_row = r.get("HomeTeam") == team

            if has_rc:
                team_rc = safe_red(r.get("HR")) if is_h_row else safe_red(r.get("AR"))
                if team_rc > 0:
                    w *= 0.50

            w_sum += w
            if is_h_row:
                hg, ag = float(r.get("FTHG", 1.0) or 1.0), float(r.get("FTAG", 1.0) or 1.0)
                gf += w * hg
                ga += w * ag
                if res == "H":
                    v += w
                    pts_mom += w * (1.0 + 0.15 * max(0.0, hg - ag))
                elif res == "D":
                    n += w
                    pts_mom += w * 0.35
                else:
                    d += w
            else:
                hg, ag = float(r.get("FTHG", 1.0) or 1.0), float(r.get("FTAG", 1.0) or 1.0)
                gf += w * ag
                ga += w * hg
                if res == "A":
                    v += w
                    pts_mom += w * (1.0 + 0.15 * max(0.0, ag - hg))
                elif res == "D":
                    n += w
                    pts_mom += w * 0.35
                else:
                    d += w
        w_sum = max(1e-6, w_sum)
        return {"v": v / w_sum, "n": n / w_sum, "d": d / w_sum, "gf": gf / w_sum, "ga": ga / w_sum, "mom": pts_mom / w_sum}

    g = _agg(sub_all)
    l = _agg(sub_loc)
    return {k: 0.55 * g[k] + 0.45 * l[k] for k in ("v", "n", "d", "gf", "ga", "mom")}

def _poisson_probs(lam1: float, lam2: float, d_sens: float, dixon_coles: bool = False) -> tuple[float, float, float]:
    k = np.arange(7)
    fact = np.array([1, 1, 2, 6, 24, 120, 720], dtype=float)
    pmf1 = np.exp(-lam1) * (lam1 ** k) / fact
    pmf2 = np.exp(-lam2) * (lam2 ** k) / fact
    mat = np.outer(pmf1, pmf2)
    if dixon_coles:
        mat[0, 0] *= 1.08
        mat[1, 1] *= 1.05
    p1 = float(np.tril(mat, -1).sum())
    pn = float(np.trace(mat)) * d_sens
    p2 = float(np.triu(mat, 1).sum())
    tot = max(1e-6, p1 + pn + p2)
    return p1 / tot, pn / tot, p2 / tot

def eval_custom_algo(df: pd.DataFrame, eq1: str, eq2: str, genes: dict) -> tuple[float, float, float, float, float, str]:
    g = {**DEFAULT_GENES, **(genes or {})}
    if df is None or len(df) < 8 or not eq1 or not eq2:
        return 38.0, 31.0, 31.0, 1.35, 1.15, "🛠️ Studio IA"

    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).reset_index(drop=True)
    formula = str(g.get("formula", "hybrid"))
    if formula not in FORMULA_LABELS:
        formula = "hybrid"

    win_n = int(max(5, min(16, g["window"])))
    decay = float(max(0.85, min(1.00, g["decay"])))
    vnd_w = float(max(0.0, min(1.0, g["vnd_weight"])))
    h_boost = float(max(0.80, min(1.50, g["home_boost"])))
    d_sens = float(max(0.70, min(1.35, g["draw_sens"])))

    s1 = _team_stats(sub, eq1, win_n, decay, is_home=True)
    s2 = _team_stats(sub, eq2, win_n, decay, is_home=False)

    rc1, lost1 = last_match_red_context(sub, eq1)
    rc2, lost2 = last_match_red_context(sub, eq2)
    susp_details: list[str] = []
    if rc1 > 0:
        pen1, n1 = team_red_penalty(sub, eq1, decay)
        s1 = apply_suspension_penalty(s1, rc1, pen1, lost_last=lost1)
        eff1 = pen1 * (0.96 if lost1 else 1.0)
        tag1 = "💀" if lost1 else ""
        susp_details.append(f"1{tag1}:{int(round((eff1 - 1.0) * 100))}%({n1})")
    if rc2 > 0:
        pen2, n2 = team_red_penalty(sub, eq2, decay)
        s2 = apply_suspension_penalty(s2, rc2, pen2, lost_last=lost2)
        eff2 = pen2 * (0.96 if lost2 else 1.0)
        tag2 = "💀" if lost2 else ""
        susp_details.append(f"2{tag2}:{int(round((eff2 - 1.0) * 100))}%({n2})")

    p1_vnd = max(0.02, (s1["v"] + s2["d"]) * 0.5 * h_boost)
    pn_vnd = max(0.02, (s1["n"] + s2["n"]) * 0.5 * d_sens)
    p2_vnd = max(0.02, (s2["v"] + s1["d"]) * 0.5 / (h_boost ** 0.5))
    tot_vnd = p1_vnd + pn_vnd + p2_vnd
    p1_vnd, pn_vnd, p2_vnd = p1_vnd / tot_vnd, pn_vnd / tot_vnd, p2_vnd / tot_vnd

    lam1 = float(np.clip(((s1["gf"] + s2["ga"]) * 0.5) * h_boost, 0.35, 3.6))
    lam2 = float(np.clip(((s2["gf"] + s1["ga"]) * 0.5) / (h_boost ** 0.35), 0.30, 3.2))
    p1_poi, pn_poi, p2_poi = _poisson_probs(lam1, lam2, d_sens, dixon_coles=False)

    if formula == "poisson_rel":
        tail_lg = sub.tail(80)
        avg_h = max(0.6, float(pd.to_numeric(tail_lg.get("FTHG"), errors="coerce").mean() or 1.45))
        avg_a = max(0.5, float(pd.to_numeric(tail_lg.get("FTAG"), errors="coerce").mean() or 1.15))
        att1, def1 = s1["gf"] / avg_h, s1["ga"] / avg_a
        att2, def2 = s2["gf"] / avg_a, s2["ga"] / avg_h
        lam1 = float(np.clip(att1 * def2 * avg_h * (h_boost / 1.15), 0.30, 3.8))
        lam2 = float(np.clip(att2 * def1 * avg_a / ((h_boost / 1.15) ** 0.4), 0.25, 3.4))
        p1_rel, pn_rel, p2_rel = _poisson_probs(lam1, lam2, d_sens, dixon_coles=True)
        w_blend = 0.25 * vnd_w
        p1 = (w_blend * p1_vnd + (1.0 - w_blend) * p1_rel) * 100.0
        pn = (w_blend * pn_vnd + (1.0 - w_blend) * pn_rel) * 100.0
        p2 = (w_blend * p2_vnd + (1.0 - w_blend) * p2_rel) * 100.0

    elif formula == "momentum_gd":
        gd1 = s1["gf"] - s1["ga"]
        gd2 = s2["gf"] - s2["ga"]
        diff = (s1["mom"] - s2["mom"]) * 1.6 + (gd1 - gd2) * 0.35 + (h_boost - 1.0) * 0.9
        sig1 = 1.0 / (1.0 + np.exp(-diff))
        sig2 = 1.0 / (1.0 + np.exp(diff))
        pn_m = max(0.08, (0.28 - 0.08 * abs(diff)) * d_sens)
        p1_m = max(0.04, sig1 * (1.0 - pn_m))
        p2_m = max(0.04, sig2 * (1.0 - pn_m))
        p1 = (vnd_w * p1_m + (1.0 - vnd_w) * p1_poi) * 100.0
        pn = (vnd_w * pn_m + (1.0 - vnd_w) * pn_poi) * 100.0
        p2 = (vnd_w * p2_m + (1.0 - vnd_w) * p2_poi) * 100.0

    elif formula == "consensus_geo":
        p1 = ((p1_vnd ** vnd_w) * (p1_poi ** (1.0 - vnd_w))) * 100.0
        pn = ((pn_vnd ** vnd_w) * (pn_poi ** (1.0 - vnd_w))) * 100.0
        p2 = ((p2_vnd ** vnd_w) * (p2_poi ** (1.0 - vnd_w))) * 100.0

    else:  # "hybrid"
        p1 = (vnd_w * p1_vnd + (1.0 - vnd_w) * p1_poi) * 100.0
        pn = (vnd_w * pn_vnd + (1.0 - vnd_w) * pn_poi) * 100.0
        p2 = (vnd_w * p2_vnd + (1.0 - vnd_w) * p2_poi) * 100.0

    tot_f = max(1.0, p1 + pn + p2)
    p1, pn, p2 = round(p1 * 100.0 / tot_f, 1), round(pn * 100.0 / tot_f, 1), round(p2 * 100.0 / tot_f, 1)

    f_short = FORMULA_LABELS.get(formula, "Hybride").split(" ", 1)[-1]
    susp_tag = f" • 🟥 {' '.join(susp_details)}" if susp_details else ""
    info = f"🛠️ {f_short} • {win_n}m • V/N/D {int(round(vnd_w * 100))}%{susp_tag}"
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

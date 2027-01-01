import math
import pandas as pd
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

# Priorité aux cotes Pinnacle (PSH/PSD/PSA) puis moyenne marché (AvgH) pour un backtest exigeant
_ODDS_COLS = [
    ("PSH", "PSD", "PSA"),
    ("AvgH", "AvgD", "AvgA"),
    ("B365H", "B365D", "B365A"),
    ("MaxH", "MaxD", "MaxA"),
    ("BWH", "BWD", "BWA"),
]

def _row_odds(row: pd.Series, avail_sets: list[tuple[str, str, str]]) -> tuple[float, float, float]:
    for ch, cd, ca in avail_sets:
        try:
            c1, cn, c2 = float(row[ch]), float(row[cd]), float(row[ca])
            if not (math.isnan(c1) or math.isnan(cn) or math.isnan(c2)) and c1 > 1.01 and cn > 1.01 and c2 > 1.01:
                return c1, cn, c2
        except (ValueError, TypeError, KeyError):
            continue
    return 2.25, 3.30, 3.10

def run_custom_backtest(df: pd.DataFrame, genes: dict, eval_fn) -> dict:
    """Exécute la simulation historique avec filtre Edge réel et validation Train / Out-Of-Sample."""
    sub = df.dropna(subset=["HomeTeam", "AwayTeam", "FTR"]).tail(180).reset_index(drop=True)
    if len(sub) < 45:
        return {"paris": 0, "gagnes": 0, "wr": 0.0, "roi": 0.0, "roi_oos": 0.0, "robust_score": -999.0, "gain": 0.0, "mise": 0.0, "max_dd": 0.0}

    avail_sets = [triplet for triplet in _ODDS_COLS if set(triplet).issubset(sub.columns)]
    p_min = float((genes or {}).get("min_prob", PROB_MIN_PCT))
    min_edge = float((genes or {}).get("min_edge", 3.0))  # Exige au moins +3% d'Edge réel en backtest

    cap = peak = 100.0
    max_dd = mise_tot = 0.0
    paris = gagnes = 0

    # Séparation 70% Train / 30% Out-of-Sample (OOS) pour mesurer la vraie généralisation
    split_idx = 40 + int((len(sub) - 40) * 0.70)
    mise_train = prof_train = 0.0
    mise_oos = prof_oos = 0.0
    paris_oos = 0

    for i in range(40, len(sub)):
        row = sub.iloc[i]
        h, aw, ftr = row["HomeTeam"], row["AwayTeam"], row["FTR"]
        if ftr not in ("H", "D", "A"):
            continue

        c1_o, cn_o, c2_o = _row_odds(row, avail_sets)
        p1, pn, p2, _, _, _ = eval_fn(sub.iloc[:i], h, aw, genes)
        tot = max(1.0, p1 + pn + p2)

        # Sélectionne l'issue offrant le meilleur Edge positif parmi les candidats valides
        cands = [
            ("H", p1, tot / max(1.0, p1), c1_o),
            ("D", pn, tot / max(1.0, pn), cn_o),
            ("A", p2, tot / max(1.0, p2), c2_o),
        ]
        valid_cands = []
        for side, prob, c_th, c_re in cands:
            edge_pct = ((c_re / max(1.01, c_th)) - 1.0) * 100.0
            if prob >= p_min and COTE_MIN <= c_re <= COTE_MAX and edge_pct >= min_edge:
                valid_cands.append((edge_pct, side, prob, c_th, c_re))

        if not valid_cands or cap <= 1.0:
            continue

        _, top_side, _, c_th, c_re = max(valid_cands, key=lambda x: x[0])
        cr_safe = max(1.01, c_re)
        mkt_ratio = min(1.35, float(c_th) / cr_safe)
        m = min(cap, ((cap / 20.0) / (cr_safe - 1.0)) * mkt_ratio)

        paris += 1
        mise_tot += m
        pnl = (m * (cr_safe - 1.0)) if (ftr == top_side) else -m
        if ftr == top_side:
            gagnes += 1
        cap += pnl

        if i < split_idx:
            mise_train += m
            prof_train += pnl
        else:
            mise_oos += m
            prof_oos += pnl
            paris_oos += 1

        if cap > peak:
            peak = cap
        dd_cur = ((peak - cap) / peak) * 100.0 if peak > 0 else 0.0
        if dd_cur > max_dd:
            max_dd = dd_cur

    roi = ((cap - 100.0) / max(1.0, mise_tot)) * 100.0 if mise_tot > 0 else 0.0
    roi_train = (prof_train / max(1.0, mise_train)) * 100.0 if mise_train > 0 else 0.0
    roi_oos = (prof_oos / max(1.0, mise_oos)) * 100.0 if mise_oos > 0 else 0.0
    wr = (gagnes / paris) * 100.0 if paris > 0 else 0.0

    # Score anti-overfitting : privilégie la régularité OOS, le volume et pénalise le drawdown
    vol_bonus = min(1.0, paris / 20.0)
    robust_score = ((0.40 * roi_train + 0.60 * roi_oos) * vol_bonus) - (0.25 * max_dd)

    return {
        "paris": paris,
        "gagnes": gagnes,
        "wr": round(wr, 1),
        "roi": round(roi, 1),
        "roi_oos": round(roi_oos, 1),
        "paris_oos": paris_oos,
        "robust_score": round(robust_score, 2),
        "gain": round(cap - 100.0, 2),
        "mise": round(mise_tot, 2),
        "max_dd": round(max_dd, 1),
    }

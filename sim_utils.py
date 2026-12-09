import math
from algo_v4 import calc_v4_meta
from algo_v5 import predict_with_genome, extract_features_row

MIN_BETS_OOS = 12

def kelly_sim(cap, ct, cr):
    edge = ((cr / ct) - 1.0) * 100.0
    if edge < 5.0 or cap <= 1.0 or cr <= 1.01:
        return 0.0
    p_win = min(0.99, max(0.01, 1.0 / ct))
    kelly_frac = max(0.0, ((p_win * cr) - 1.0) / max(0.05, cr - 1.0))
    kelly_base = min(cap * 0.05, cap * kelly_frac)
    mkt_ratio = min(1.0, float(ct) / max(1.01, float(cr)))
    eff = 0.5 if edge < 8.0 else 1.0
    return kelly_base * mkt_ratio * eff

def reliable_score(roi, n_bets):
    if n_bets < MIN_BETS_OOS:
        return -999.0 + float(n_bets)
    return float(roi) * max(0.1, 1.0 - (1.0 / math.sqrt(float(n_bets))))

def is_better(new_roi, new_p, old_roi, old_p, has_old):
    if not has_old or old_roi is None:
        return new_p >= MIN_BETS_OOS
    if new_p < MIN_BETS_OOS:
        return False
    return reliable_score(new_roi, new_p) > reliable_score(float(old_roi), int(old_p or MIN_BETS_OOS))

def simuler_v4(df, C_val, alpha, start_idx=60):
    cap, mise_tot, paris = 100.0, 0.0, 0
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df.columns)
    for i in range(max(60, start_idx), len(df)):
        row = df.iloc[i]
        t3v, t3n, t3d, _, _ = calc_v4_meta(df.iloc[:max(60, (i // 30) * 30)], row["HomeTeam"], row["AwayTeam"], C_val=C_val, alpha=alpha)
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        for side, ct, cr in [("H", 1 + t3d / t3v, c1_o * (cn_o - 1) / cn_o), ("A", 1 + t3v / t3d, c2_o * (cn_o - 1) / cn_o)]:
            m = kelly_sim(cap, ct, cr)
            if m > 0.0:
                paris += 1; mise_tot += m
                cap += m * (cr - 1.0) if row["FTR"] == side else (0.0 if row["FTR"] == "D" else -m)
                break
    return paris, round(((cap - 100.0) / max(1.0, mise_tot)) * 100, 1)

def eval_darwin(df, genome, elo_dict, start_idx=60):
    cap, mise_tot, paris = 100.0, 0.0, 0
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df.columns)
    for i in range(max(60, start_idx), len(df)):
        row = df.iloc[i]
        feat = extract_features_row(df.iloc[max(0, i - 40):i], row["HomeTeam"], row["AwayTeam"], elo_dict)
        t3v, t3n, t3d, _, _ = predict_with_genome(genome, feat)
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        for side, ct, cr in [("H", 1 + t3d / t3v, c1_o * (cn_o - 1) / cn_o), ("A", 1 + t3v / t3d, c2_o * (cn_o - 1) / cn_o)]:
            m = kelly_sim(cap, ct, cr)
            if m > 0.0:
                paris += 1; mise_tot += m
                cap += m * (cr - 1.0) if row["FTR"] == side else (0.0 if row["FTR"] == "D" else -m)
                break
    return paris, round(((cap - 100.0) / max(1.0, mise_tot)) * 100, 1)

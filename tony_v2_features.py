import numpy as np
import pandas as pd

STAT_PAIRS = (
    ("FTHG", "FTAG"),
    ("HTHG", "HTAG"),
    ("HS", "AS"),
    ("HST", "AST"),
    ("HC", "AC"),
    ("HF", "AF"),
    ("HY", "AY"),
    ("HR", "AR"),
)

def _f(val, default: float = 0.0) -> float:
    try:
        v = float(val)
        return default if np.isnan(v) else v
    except (TypeError, ValueError):
        return default

def extract_team_multi_features(sub: pd.DataFrame, team: str, n_gen: int, n_loc: int, is_home: bool) -> list[float]:
    """
    Extrait un vecteur normalisé de signaux statistiques et d'interactions croisées
    à partir de toutes les colonnes disponibles dans le CSV pour une équipe.
    """
    avail_pairs = {(hc, ac) for hc, ac in STAT_PAIRS if hc in sub.columns and ac in sub.columns}
    g_df = sub[(sub["HomeTeam"] == team) | (sub["AwayTeam"] == team)].tail(n_gen)
    l_df = sub[sub["HomeTeam"] == team].tail(n_loc) if is_home else sub[sub["AwayTeam"] == team].tail(n_loc)

    def _summarize(df_slice: pd.DataFrame) -> list[float]:
        if df_slice.empty:
            return [0.0] * (5 + 2 * len(STAT_PAIRS))
        v = n = d = ht_comeback = 0.0
        for_sums = [0.0] * len(STAT_PAIRS)
        ag_sums = [0.0] * len(STAT_PAIRS)
        cnt = 0.0

        for idx, (_, r) in enumerate(df_slice.iterrows()):
            res = r.get("FTR")
            if res not in ("H", "D", "A"):
                continue
            w = 0.94 ** (len(df_slice) - 1 - idx)
            cnt += w
            is_h = r.get("HomeTeam") == team

            if (is_h and res == "H") or (not is_h and res == "A"):
                v += w
            elif res == "D":
                n += w
            else:
                d += w

            htr = r.get("HTR")
            if htr in ("H", "D", "A"):
                if (is_h and htr != "H" and res == "H") or (not is_h and htr != "A" and res == "A"):
                    ht_comeback += w

            for p_i, (hc, ac) in enumerate(STAT_PAIRS):
                if (hc, ac) in avail_pairs:
                    hv, av = _f(r.get(hc)), _f(r.get(ac))
                    for_sums[p_i] += w * (hv if is_h else av)
                    ag_sums[p_i] += w * (av if is_h else hv)

        cnt = max(1e-6, cnt)
        base = [v / cnt, n / cnt, d / cnt, (v - d) / cnt, ht_comeback / cnt]
        # Normalisation douce des volumes (tirs, corners, fautes) pour stabiliser le gradient
        scales = (3.0, 2.0, 15.0, 6.0, 7.0, 15.0, 3.0, 1.0)
        means_for = [for_sums[i] / (cnt * scales[i]) for i in range(len(STAT_PAIRS))]
        means_ag = [ag_sums[i] / (cnt * scales[i]) for i in range(len(STAT_PAIRS))]
        return base + means_for + means_ag

    feat_g = _summarize(g_df)
    feat_l = _summarize(l_df)

    last_red = last_loss = red_x_loss = last_sot_diff = 0.0
    if not g_df.empty:
        lr = g_df.iloc[-1]
        is_h_last = lr.get("HomeTeam") == team
        res_last = lr.get("FTR")
        last_loss = 1.0 if ((is_h_last and res_last == "A") or (not is_h_last and res_last == "H")) else 0.0
        if "HR" in sub.columns and "AR" in sub.columns:
            last_red = _f(lr.get("HR") if is_h_last else lr.get("AR"))
        red_x_loss = last_red * last_loss
        if "HST" in sub.columns and "AST" in sub.columns:
            hst, ast = _f(lr.get("HST")), _f(lr.get("AST"))
            last_sot_diff = ((hst - ast) if is_h_last else (ast - hst)) / 6.0

    gf_g = feat_g[5] * 3.0
    sot_g = feat_g[8] * 6.0
    clinical_ratio = (gf_g / max(1.0, sot_g)) if sot_g > 0 else 0.25

    return feat_g + feat_l + [last_red, last_loss, red_x_loss, last_sot_diff, clinical_ratio]

def build_match_vector(sub: pd.DataFrame, eq1: str, eq2: str, n_gen: int, n_loc: int) -> np.ndarray:
    f1 = extract_team_multi_features(sub, eq1, n_gen, n_loc, is_home=True)
    f2 = extract_team_multi_features(sub, eq2, n_gen, n_loc, is_home=False)
    diff = [a - b for a, b in zip(f1, f2)]
    prod = [a * b for a, b in zip(f1[:10], f2[:10])]
    return np.array([1.0] + f1 + f2 + diff + prod, dtype=float)

def fit_and_predict_tv2_ml(sub: pd.DataFrame, eq1: str, eq2: str, n_gen: int, n_loc: int, w_ter: float, w_nul: float) -> tuple[float, float, float, str]:
    """
    Apprentissage multinomial non-linéaire (NumPy pur, zéro dépendance)
    sur toutes les colonnes du CSV et leurs interactions croisées.
    """
    n_rows = len(sub)
    if n_rows < 38:
        return 0.42, 0.28, 0.30, "fallback"

    X_list, y_list = [], []
    label_map = {"H": 0, "D": 1, "A": 2}
    start_i = max(18, n_rows - 120)

    for i in range(start_i, n_rows):
        row = sub.iloc[i]
        ftr = row.get("FTR")
        if ftr not in label_map:
            continue
        X_list.append(build_match_vector(sub.iloc[:i], row["HomeTeam"], row["AwayTeam"], n_gen, n_loc))
        y_list.append(label_map[ftr])

    if len(set(y_list)) < 3 or len(y_list) < 20:
        return 0.42, 0.28, 0.30, "fallback"

    X = np.vstack(X_list)
    Y = np.eye(3, dtype=float)[np.array(y_list, dtype=int)]
    W = np.zeros((X.shape[1], 3), dtype=float)

    # Descente de gradient vectorisée avec régularisation L2 (ultra-rapide)
    lr = 0.08
    l2 = 0.06
    n_samples = float(X.shape[0])
    for _ in range(70):
        logits = np.clip(X @ W, -15.0, 15.0)
        exp_l = np.exp(logits - np.max(logits, axis=1, keepdims=True))
        probs_tr = exp_l / np.sum(exp_l, axis=1, keepdims=True)
        grad = (X.T @ (probs_tr - Y)) / n_samples + l2 * W
        grad[0, :] -= l2 * W[0, :]
        W -= lr * grad

    x_target = build_match_vector(sub, eq1, eq2, n_gen, n_loc)
    logits_t = np.clip(x_target @ W, -15.0, 15.0)
    exp_t = np.exp(logits_t - np.max(logits_t))
    probs = exp_t / np.sum(exp_t)

    p1 = max(0.06, float(probs[0]) * (w_ter ** 0.45))
    pn = max(0.10, float(probs[1]) * w_nul)
    p2 = max(0.06, float(probs[2]) / (w_ter ** 0.35))
    tot = p1 + pn + p2
    avail_cnt = sum(1 for hc, ac in STAT_PAIRS if hc in sub.columns and ac in sub.columns)
    return p1 / tot, pn / tot, p2 / tot, f"ML-{avail_cnt * 2}cols"


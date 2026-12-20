import numpy as np
import pandas as pd

def safe_red(val) -> int:
    try:
        v = float(val)
        return int(v) if not np.isnan(v) and v > 0 else 0
    except (TypeError, ValueError):
        return 0

def has_red_cards(df: pd.DataFrame) -> bool:
    return df is not None and {"HR", "AR"}.issubset(df.columns)

def _collect_red_impact_samples(df: pd.DataFrame) -> tuple[dict[str, list[float]], dict[str, list[float]]]:
    """Reconstitue pour chaque équipe les points pris avec et sans suspension précédente."""
    last_red: dict[str, int] = {}
    pts_norm: dict[str, list[float]] = {}
    pts_red: dict[str, list[float]] = {}

    for _, r in df.tail(400).iterrows():
        h, a, res = r.get("HomeTeam"), r.get("AwayTeam"), r.get("FTR")
        if not h or not a or res not in ("H", "D", "A"):
            continue

        ph = 3.0 if res == "H" else (1.0 if res == "D" else 0.0)
        pa = 3.0 if res == "A" else (1.0 if res == "D" else 0.0)

        (pts_red if last_red.get(h, 0) > 0 else pts_norm).setdefault(h, []).append(ph)
        (pts_red if last_red.get(a, 0) > 0 else pts_norm).setdefault(a, []).append(pa)

        last_red[h] = safe_red(r.get("HR"))
        last_red[a] = safe_red(r.get("AR"))

    return pts_norm, pts_red

def team_red_penalty(df: pd.DataFrame, team: str, decay: float) -> tuple[float, int]:
    """
    Calcule le facteur de résilience aux suspensions propre à l'équipe concernée,
    ancré bayésiennement sur la moyenne empirique de la ligue.
    """
    if not has_red_cards(df) or len(df) < 25:
        return 0.94, 0

    pts_norm, pts_red = _collect_red_impact_samples(df)

    all_norm = [p for arr in pts_norm.values() for p in arr]
    all_red = [p for arr in pts_red.values() for p in arr]
    if len(all_red) >= 6 and len(all_norm) >= 20:
        lg_ratio = float(np.mean(all_red)) / max(0.5, float(np.mean(all_norm)))
        league_pen = float(np.clip(0.6 * lg_ratio + 0.4 * 0.94, 0.85, 1.00))
    else:
        league_pen = 0.94

    t_norm = pts_norm.get(team) or []
    t_red = pts_red.get(team) or []
    n_obs = len(t_red)
    if n_obs == 0 or len(t_norm) < 3:
        return league_pen, 0

    w_norm = np.array([decay ** (len(t_norm) - 1 - i) for i in range(len(t_norm))], dtype=float)
    w_red = np.array([decay ** (n_obs - 1 - i) for i in range(n_obs)], dtype=float)

    avg_t_norm = max(0.45, float(np.average(t_norm, weights=w_norm)))
    avg_t_red = float(np.average(t_red, weights=w_red))
    team_ratio = float(np.clip(avg_t_red / avg_t_norm, 0.78, 1.03))

    w_team = n_obs / (n_obs + 3.0)
    final_pen = w_team * team_ratio + (1.0 - w_team) * league_pen
    return float(np.clip(final_pen, 0.82, 1.02)), n_obs

def last_match_red_context(df: pd.DataFrame, team: str) -> tuple[int, bool]:
    """Retourne (nb_cartons_rouges, defaite_au_dernier_match) pour l'équipe."""
    if not has_red_cards(df):
        return 0, False
    sub = df[(df["HomeTeam"] == team) | (df["AwayTeam"] == team)]
    if sub.empty:
        return 0, False
    last_r = sub.iloc[-1]
    res = last_r.get("FTR")
    if last_r.get("HomeTeam") == team:
        return safe_red(last_r.get("HR")), (res == "A")
    return safe_red(last_r.get("AR")), (res == "H")

def apply_suspension_penalty(stats: dict, red_count: int, team_pen: float, lost_last: bool = False) -> dict:
    """Applique la pénalité évolutive propre à l'équipe sur ses forces offensives et défensives."""
    if red_count <= 0:
        return stats
    factor = team_pen ** min(2, red_count)
    if lost_last:
        factor = max(0.78, factor * 0.96)
    inv_factor = max(0.85, 1.0 + (1.0 - factor) * 0.85)
    return {
        "v": stats["v"] * factor,
        "n": stats["n"],
        "d": min(0.95, stats["d"] * inv_factor),
        "gf": stats["gf"] * factor,
        "ga": stats["ga"] * inv_factor,
        "mom": stats["mom"] * factor,
    }

def team_home_away_boost(df: pd.DataFrame, eq1: str, eq2: str, base_home_boost: float) -> tuple[float, float, str]:
    """
    Individualise l'avantage terrain autour du gène général `base_home_boost` :
    - boost_home : amplifié si eq1 surperforme chez elle (forteresse), réduit sinon.
    - boost_away : réduit la pénalité subie par eq2 si eq2 voyage particulièrement bien.
    """
    sub = df.tail(350)
    h_home = sub[sub["HomeTeam"] == eq1]
    h_away = sub[sub["AwayTeam"] == eq1]
    a_home = sub[sub["HomeTeam"] == eq2]
    a_away = sub[sub["AwayTeam"] == eq2]

    def _ppg(rows: pd.DataFrame, is_h: bool) -> float | None:
        if rows.empty:
            return None
        pts = 0.0
        cnt = 0
        for res in rows["FTR"]:
            if res not in ("H", "D", "A"):
                continue
            cnt += 1
            if (is_h and res == "H") or (not is_h and res == "A"):
                pts += 3.0
            elif res == "D":
                pts += 1.0
        return (pts / cnt) if cnt > 0 else None

    mult1 = 1.0
    p1_h, p1_a = _ppg(h_home, True), _ppg(h_away, False)
    if p1_h is not None and p1_a is not None and len(h_home) >= 3 and len(h_away) >= 3:
        # En moyenne dans une ligue, une équipe prend ~1.35x plus de points à domicile qu'à l'extérieur
        raw_ratio1 = (p1_h + 0.35) / max(0.45, (p1_a + 0.35) * 1.30)
        w1 = min(len(h_home), len(h_away)) / (min(len(h_home), len(h_away)) + 6.0)
        mult1 = float(np.clip(1.0 + w1 * (raw_ratio1 - 1.0), 0.86, 1.16))

    mult2 = 1.0
    p2_h, p2_a = _ppg(a_home, True), _ppg(a_away, False)
    if p2_h is not None and p2_a is not None and len(a_home) >= 3 and len(a_away) >= 3:
        # Si eq2 prend presque autant de points dehors que chez elle, elle subit moins le déplacement
        raw_ratio2 = (p2_h + 0.35) / max(0.45, (p2_a + 0.35) * 1.30)
        w2 = min(len(a_home), len(a_away)) / (min(len(a_home), len(a_away)) + 6.0)
        mult2 = float(np.clip(1.0 + w2 * (raw_ratio2 - 1.0), 0.86, 1.16))

    boost_h = float(np.clip(base_home_boost * mult1, 0.80, 1.55))
    boost_a = float(np.clip(base_home_boost * mult2, 0.80, 1.55))

    tags = []
    if mult1 >= 1.05:
        tags.append("🏠+")
    elif mult1 <= 0.95:
        tags.append("🏠-")
    if mult2 <= 0.95:
        tags.append("✈️+")
    elif mult2 >= 1.05:
        tags.append("✈️-")

    return boost_h, boost_a, (" ".join(tags))

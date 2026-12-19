import os
from typing import Any
import pandas as pd

VALID_FORMULAS = ("hybrid", "geometric", "poisson", "elo_blend")

DEFAULT_GENES: dict[str, Any] = {
    "formula": "hybrid",
    "window": 10,
    "vnd_weight": 0.6,
    "home_boost": 1.15,
    "draw_sens": 1.0,
    "decay": 0.94,
    "min_prob": 50.0,
}


def _pick_col(df: pd.DataFrame, candidates: tuple[str, ...]) -> str | None:
    lower_map = {str(c).strip().lower(): c for c in df.columns}
    for cand in candidates:
        if cand in lower_map:
            return lower_map[cand]
    return None


def _to_float(val: Any) -> float | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    txt = str(val).strip().replace(",", ".").replace("%", "")
    try:
        return float(txt)
    except (TypeError, ValueError):
        return None


def _infer_outcome(row: pd.Series, res_col: str | None, hg_col: str | None, ag_col: str | None) -> str | None:
    if res_col:
        raw = str(row.get(res_col) or "").strip().upper()
        if raw in ("H", "1", "HOME", "DOM", "VICTOIRE DOM"):
            return "H"
        if raw in ("D", "N", "X", "DRAW", "NUL"):
            return "D"
        if raw in ("A", "2", "AWAY", "EXT", "VICTOIRE EXT"):
            return "A"

    if hg_col and ag_col:
        hg = _to_float(row.get(hg_col))
        ag = _to_float(row.get(ag_col))
        if hg is not None and ag is not None:
            if hg > ag:
                return "H"
            if hg < ag:
                return "A"
            return "D"
    return None


def diagnose_csv_errors(csv_paths: list[str], max_rows: int = 400) -> dict[str, Any]:
    """Détecte les schémas d'erreurs récurrents sur les CSV quotidiens aux colonnes variables."""
    frames: list[pd.DataFrame] = []
    for path in csv_paths:
        if path and os.path.isfile(path):
            try:
                df = pd.read_csv(path, low_memory=False)
                if not df.empty:
                    frames.append(df.tail(max_rows))
            except Exception:
                continue

    if not frames:
        return {
            "samples": 0,
            "draw_rate": 0.0,
            "close_fav_loss_rate": 0.0,
            "underdog_win_rate": 0.0,
            "reason_fr": "Aucun CSV récent exploitable pour le diagnostic nocturne.",
        }

    data = pd.concat(frames, ignore_index=True).tail(max_rows)
    res_col = _pick_col(data, ("ftr", "res", "result", "outcome", "resultat", "issue"))
    hg_col = _pick_col(data, ("fthg", "hg", "home_goals", "buts_dom"))
    ag_col = _pick_col(data, ("ftag", "ag", "away_goals", "buts_ext"))
    oh_col = _pick_col(data, ("b365h", "psh", "odd_h", "odds_h", "cote_1", "c1"))
    oa_col = _pick_col(data, ("b365a", "psa", "odd_a", "odds_a", "cote_2", "c2"))

    total = draws = close_fav_losses = close_fav_total = underdog_wins = underdog_total = 0

    for _, row in data.iterrows():
        outcome = _infer_outcome(row, res_col, hg_col, ag_col)
        if outcome is None:
            continue
        total += 1
        if outcome == "D":
            draws += 1

        oh = _to_float(row.get(oh_col)) if oh_col else None
        oa = _to_float(row.get(oa_col)) if oa_col else None
        if oh and oa:
            fav_side, fav_odd, dog_side, dog_odd = ("H", oh, "A", oa) if oh <= oa else ("A", oa, "H", oh)
            if 1.45 <= fav_odd <= 1.95:
                close_fav_total += 1
                if outcome != fav_side:
                    close_fav_losses += 1
            if dog_odd >= 3.20:
                underdog_total += 1
                if outcome == dog_side:
                    underdog_wins += 1

    draw_rate = (draws / total) if total else 0.0
    close_fav_loss_rate = (close_fav_losses / close_fav_total) if close_fav_total else 0.0
    underdog_win_rate = (underdog_wins / underdog_total) if underdog_total else 0.0

    reasons: list[str] = []
    if close_fav_total >= 15 and close_fav_loss_rate >= 0.45:
        reasons.append(f"{close_fav_loss_rate:.0%} d'échecs sur favoris serrés")
    if total >= 20 and draw_rate >= 0.30:
        reasons.append(f"{draw_rate:.0%} de matchs nuls observés")
    if underdog_total >= 15 and underdog_win_rate >= 0.32:
        reasons.append(f"{underdog_win_rate:.0%} de coups d'outsiders réussis")

    reason_fr = (
        "Diagnostic nocturne : " + ", ".join(reasons) + "."
        if reasons else
        "Diagnostic nocturne : légère dérive détectée sur les fenêtres récentes."
    )

    return {
        "samples": total,
        "draw_rate": round(draw_rate, 3),
        "close_fav_loss_rate": round(close_fav_loss_rate, 3),
        "underdog_win_rate": round(underdog_win_rate, 3),
        "reason_fr": reason_fr,
    }


def propose_candidate_genes(current_genes: dict[str, Any], diag: dict[str, Any]) -> tuple[dict[str, Any], float]:
    """Calcule un jeu de gènes candidat prudent et un delta ROI estimé."""
    genes = {**DEFAULT_GENES, **(current_genes or {})}
    cur_formula = str(genes.get("formula", "hybrid"))
    if cur_formula not in VALID_FORMULAS:
        cur_formula = "hybrid"

    draw_rate = float(diag.get("draw_rate", 0.0))
    close_fav_loss = float(diag.get("close_fav_loss_rate", 0.0))
    dog_win = float(diag.get("underdog_win_rate", 0.0))

    next_formula, roi_delta = cur_formula, 1.2
    if close_fav_loss >= 0.45 and cur_formula != "geometric":
        next_formula, roi_delta = "geometric", 2.8
    elif draw_rate >= 0.30 and cur_formula != "poisson":
        next_formula, roi_delta = "poisson", 2.4
    elif dog_win >= 0.32 and cur_formula != "elo_blend":
        next_formula, roi_delta = "elo_blend", 2.1

    window = int(genes.get("window", 10))
    if draw_rate >= 0.30:
        window = min(16, window + 2)
    elif close_fav_loss >= 0.45:
        window = max(6, window - 1)

    draw_sens = round(min(1.35, float(genes.get("draw_sens", 1.0)) + (0.12 if draw_rate >= 0.30 else 0.0)), 2)
    vnd_weight = round(min(1.0, float(genes.get("vnd_weight", 0.6)) + (0.15 if dog_win >= 0.32 else 0.0)), 2)
    min_prob = round(min(65.0, float(genes.get("min_prob", 50.0)) + (2.5 if close_fav_loss >= 0.45 else 0.0)), 1)

    candidate = {
        "formula": next_formula,
        "window": window,
        "vnd_weight": vnd_weight,
        "home_boost": round(float(genes.get("home_boost", 1.15)), 2),
        "draw_sens": draw_sens,
        "decay": round(float(genes.get("decay", 0.94)), 2),
        "min_prob": min_prob,
    }
    return candidate, roi_delta

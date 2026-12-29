import math
from typing import Optional


def _no_vig_probs(c1: float, cn: float, c2: float) -> Optional[tuple[float, float, float]]:
    """Convertit un triplet de cotes 1N2 en probabilités vraies (sans marge bookmaker)."""
    try:
        vals = [float(c1), float(cn), float(c2)]
        if any(not math.isfinite(x) or x <= 1.01 for x in vals):
            return None
        inv = [1.0 / x for x in vals]
        overround = sum(inv)
        if overround <= 0.0:
            return None
        return inv[0] / overround, inv[1] / overround, inv[2] / overround
    except (TypeError, ValueError):
        return None


def compute_clv(
    odds_taken: float,
    side: str,
    close_c1: float,
    close_cn: float,
    close_c2: float,
) -> dict:
    """
    Calcule la Closing Line Value (CLV) d'un pari validé.

    Paramètres :
      - odds_taken : cote capturée au moment de l'ajout au panier / ledger
      - side       : "1" (ou "H"), "N" (ou "D"), "2" (ou "A")
      - close_*    : cotes de clôture (ex. B365H/D/A récupérées après match)
    """
    side_map = {"1": 0, "H": 0, "N": 1, "D": 1, "2": 2, "A": 2}
    idx = side_map.get(str(side).strip().upper())
    if idx is None:
        return {"clv_pct": None, "fair_close_odds": None, "beat_close": None}

    try:
        taken = float(odds_taken)
        if not math.isfinite(taken) or taken <= 1.01:
            return {"clv_pct": None, "fair_close_odds": None, "beat_close": None}
    except (TypeError, ValueError):
        return {"clv_pct": None, "fair_close_odds": None, "beat_close": None}

    probs = _no_vig_probs(close_c1, close_cn, close_c2)
    if probs is None:
        return {"clv_pct": None, "fair_close_odds": None, "beat_close": None}

    p_close_fair = probs[idx]
    fair_close_odds = round(1.0 / max(1e-6, p_close_fair), 3)
    p_taken = 1.0 / taken

    clv_pct = round(((p_close_fair / p_taken) - 1.0) * 100.0, 2)
    return {
        "clv_pct": clv_pct,
        "fair_close_odds": fair_close_odds,
        "beat_close": clv_pct > 0.0,
    }


def enrich_ledger_with_clv(ledger_rows: list[dict], results_df) -> list[dict]:
    """
    Parcourt les entrées du _forward_ledger et renseigne la CLV dès que
    le match et ses cotes de clôture (B365H/D/A) apparaissent dans results_df.
    """
    if not ledger_rows or results_df is None or results_df.empty:
        return ledger_rows

    needed = {"HomeTeam", "AwayTeam", "B365H", "B365D", "B365A"}
    if not needed.issubset(results_df.columns):
        return ledger_rows

    # Index rapide sur (HomeTeam, AwayTeam) -> dernière ligne connue
    lookup = {}
    for _, r in results_df.iterrows():
        key = (str(r["HomeTeam"]).strip(), str(r["AwayTeam"]).strip())
        lookup[key] = (r["B365H"], r["B365D"], r["B365A"])

    for entry in ledger_rows:
        if entry.get("clv_pct") is not None:
            continue
        key = (str(entry.get("home", "")).strip(), str(entry.get("away", "")).strip())
        if key not in lookup:
            continue

        c1, cn, c2 = lookup[key]
        res = compute_clv(
            odds_taken=entry.get("cote"),
            side=entry.get("pronostic"),
            close_c1=c1,
            close_cn=cn,
            close_c2=c2,
        )
        if res["clv_pct"] is not None:
            entry.update(res)

    return ledger_rows


def summarize_engine_clv(ledger_rows: list[dict]) -> dict[str, dict]:
    """Agrège la CLV moyenne et le taux de clôture battue par moteur IA."""
    stats: dict[str, list[float]] = {}
    for row in ledger_rows:
        clv = row.get("clv_pct")
        if clv is None or not math.isfinite(float(clv)):
            continue
        eng = str(row.get("moteur") or "Inconnu")
        stats.setdefault(eng, []).append(float(clv))

    summary = {}
    for eng, vals in stats.items():
        n = len(vals)
        beats = sum(1 for v in vals if v > 0.0)
        summary[eng] = {
            "count": n,
            "avg_clv_pct": round(sum(vals) / n, 2),
            "beat_rate_pct": round((beats / n) * 100.0, 1),
        }
    return summary

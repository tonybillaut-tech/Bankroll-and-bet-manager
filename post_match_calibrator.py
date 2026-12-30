import json
from pathlib import Path
import numpy as np
import pandas as pd

_CALIB_FILE = Path("engine_calibration_stats.json")

def _load_calib_db() -> dict:
    try:
        if _CALIB_FILE.exists():
            return json.loads(_CALIB_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}

def _save_calib_db(data: dict) -> None:
    try:
        _CALIB_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

def record_prediction_outcome(engine_name: str, league_code: str, prob_pred: float, won: bool) -> None:
    """Enregistre le verdict réel d'une prédiction passée pour mettre à jour le Brier Score."""
    if not engine_name or not (0.01 <= float(prob_pred) <= 0.99):
        return
    p = float(prob_pred)
    y = 1.0 if won else 0.0
    brier_err = (p - y) ** 2
    bias_err = p - y  # > 0 = excès de confiance, < 0 = sous-estimation

    db = _load_calib_db()
    lg = str(league_code or "GLOBAL").upper()
    entry = db.setdefault(lg, {}).setdefault(engine_name, {"n": 0, "sum_brier": 0.0, "sum_bias": 0.0})

    # Moyenne mobile exponentielle douce (alpha=0.05) après 40 matchs pour suivre la forme récente sans sur-apprendre
    if entry["n"] >= 40:
        entry["sum_brier"] = entry["sum_brier"] * 0.95 + brier_err * 2.0
        entry["sum_bias"] = entry["sum_bias"] * 0.95 + bias_err * 2.0
    else:
        entry["n"] += 1
        entry["sum_brier"] += brier_err
        entry["sum_bias"] += bias_err

    _save_calib_db(db)

def get_calibrated_probability(engine_name: str, league_code: str, raw_prob: float) -> tuple[float, dict]:
    """
    Corrige automatiquement une probabilité brute en fonction du biais historique réel du moteur.
    Retourne (prob_corrigee, diagnostic_dict).
    """
    p = max(0.02, min(0.98, float(raw_prob)))
    db = _load_calib_db()
    lg = str(league_code or "GLOBAL").upper()
    stats = (db.get(lg) or {}).get(engine_name) or (db.get("GLOBAL") or {}).get(engine_name)

    if not stats or stats.get("n", 0) < 12:
        return round(p, 4), {"calibrated": False, "n": stats.get("n", 0) if stats else 0, "brier": None, "bias": 0.0}

    n = float(stats["n"])
    brier = float(stats["sum_brier"]) / n
    bias = float(stats["sum_bias"]) / n

    # Amortissement anti-surapprentissage : on ne corrige que 60 % du biais observé, plafonné à ±8 %
    shrinkage = min(1.0, n / 30.0) * 0.60
    correction = max(-0.08, min(0.08, bias * shrinkage))
    p_adj = max(0.02, min(0.98, p - correction))

    return round(p_adj, 4), {
        "calibrated": True,
        "n": int(n),
        "brier": round(brier, 4),
        "bias": round(bias, 4),
        "delta": round(-correction, 4),
    }

def compute_engine_weights(engines: list[str], league_code: str = "GLOBAL") -> dict[str, float]:
    """Calcule le poids relatif de chaque moteur (somme = 1.0) selon son Brier Score réel."""
    if not engines:
        return {}
    db = _load_calib_db()
    lg = str(league_code or "GLOBAL").upper()
    raw_scores = {}

    for eng in engines:
        st_e = (db.get(lg) or {}).get(eng) or (db.get("GLOBAL") or {}).get(eng)
        if not st_e or st_e.get("n", 0) < 10:
            raw_scores[eng] = 1.0  # Poids neutre tant que l'échantillon est < 10 matchs
        else:
            brier = float(st_e["sum_brier"]) / float(st_e["n"])
            # Brier de référence = 0.22. Plus le Brier est bas, plus le poids augmente (borné entre 0.35 et 2.2)
            skill = max(0.35, min(2.2, (0.25 / max(0.08, brier)) ** 1.5))
            raw_scores[eng] = skill

    tot = sum(raw_scores.values()) or 1.0
    return {k: round(v / tot, 4) for k, v in raw_scores.items()}

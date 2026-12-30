import json
from pathlib import Path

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
    if not engine_name or not (0.01 <= float(prob_pred) <= 0.99):
        return
    p = float(prob_pred)
    y = 1.0 if won else 0.0
    brier_err = (p - y) ** 2
    bias_err = p - y

    db = _load_calib_db()
    lg = str(league_code or "GLOBAL").upper()
    entry = db.setdefault(lg, {}).setdefault(engine_name, {"n": 0, "sum_brier": 0.0, "sum_bias": 0.0})

    if entry["n"] >= 40:
        entry["sum_brier"] = entry["sum_brier"] * 0.95 + brier_err * 2.0
        entry["sum_bias"] = entry["sum_bias"] * 0.95 + bias_err * 2.0
    else:
        entry["n"] += 1
        entry["sum_brier"] += brier_err
        entry["sum_bias"] += bias_err

    _save_calib_db(db)

def bootstrap_calibration_from_db(db: dict) -> int:
    """Initialise le Brier Score à partir de l'historique existant dans Supabase (exécuté une seule fois)."""
    if _CALIB_FILE.exists() or not isinstance(db, dict):
        return 0
    count = 0
    for uid, udata in db.items():
        if uid == "_v4_meta" or not isinstance(udata, dict):
            continue
        for p in udata.get("paris") or []:
            if not isinstance(p, dict):
                continue
            st_p = str(p.get("Statut") or "")
            if "✅" not in st_p and "Gagné" not in st_p and "❌" not in st_p and "Perdu" not in st_p:
                continue
            won = ("✅" in st_p or "Gagné" in st_p)
            raw_pr = p.get("Proba") or p.get("Prob") or p.get("Prob (%)")
            if raw_pr is not None:
                val = float(str(raw_pr).replace("%", "").strip())
                prob_val = val / 100.0 if val > 1.0 else val
            else:
                cote = float(p.get("Cote") or 0.0)
                prob_val = (1.0 / cote) if cote > 1.0 else 0.0
            if 0.01 <= prob_val <= 0.99:
                eng = str(p.get("Moteur") or p.get("Algo") or "Consensus").strip()
                code_p = str(p.get("Code") or "GLOBAL").strip()
                record_prediction_outcome(eng, code_p, prob_val, won=won)
                count += 1
    return count

def get_calibrated_probability(engine_name: str, league_code: str, raw_prob: float) -> tuple[float, dict]:
    p = max(0.02, min(0.98, float(raw_prob)))
    db = _load_calib_db()
    lg = str(league_code or "GLOBAL").upper()
    stats = (db.get(lg) or {}).get(engine_name) or (db.get("GLOBAL") or {}).get(engine_name)

    if not stats or stats.get("n", 0) < 12:
        return round(p, 4), {"calibrated": False, "n": stats.get("n", 0) if stats else 0, "brier": None, "bias": 0.0}

    n = float(stats["n"])
    brier = float(stats["sum_brier"]) / n
    bias = float(stats["sum_bias"]) / n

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
    if not engines:
        return {}
    db = _load_calib_db()
    lg = str(league_code or "GLOBAL").upper()
    raw_scores = {}

    for eng in engines:
        st_e = (db.get(lg) or {}).get(eng) or (db.get("GLOBAL") or {}).get(eng)
        if not st_e or st_e.get("n", 0) < 10:
            raw_scores[eng] = 1.0
        else:
            brier = float(st_e["sum_brier"]) / float(st_e["n"])
            skill = max(0.35, min(2.2, (0.25 / max(0.08, brier)) ** 1.5))
            raw_scores[eng] = skill

    tot = sum(raw_scores.values()) or 1.0
    return {k: round(v / tot, 4) for k, v in raw_scores.items()}

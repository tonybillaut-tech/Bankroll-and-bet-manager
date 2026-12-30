import json
from pathlib import Path
import re
import time
from utils.telegram_alerter import envoyer_alerte_telegram

_CALIB_FILE = Path("engine_calibration_stats.json")
_HUMAN_LABELS = {"👤 Humain", "Humain", "human", "manuel", "manual"}
_DRIFT_COOLDOWN: dict[str, float] = {}


def is_human_engine(raw_name: str) -> bool:
    s = str(raw_name or "").strip().lower()
    return s in {h.lower() for h in _HUMAN_LABELS} or "humain" in s or "manuel" in s


def _clean_engine_name(raw_name: str) -> str:
    s = str(raw_name or "Consensus").strip()
    low = s.lower()

    # 1. Priorité aux méta-modèles / compromis (avant de matcher V7, Amy, etc.)
    if "compromis" in low or s.startswith("🤝"):
        return "🤝 Compromis"

    # 2. Benchmark humain pur
    if is_human_engine(s):
        return "👤 Humain"

    # 3. Moteurs individuels connus
    if "amy" in low:
        return "Amy"
    m = re.search(r"\b(V\d+|Tony\s*\(?v?\d+\)?|Poisson|Dixon[^\)]*)\b", s, re.I)
    if m:
        return m.group(1).replace("(", "").replace(")", "").strip()

    # Nettoyage des emojis en préfixe éventuel
    cleaned = re.sub(r"^[^\w\s]+\s*", "", s).strip()
    return cleaned or "Consensus"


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
    except Exception as e:
        envoyer_alerte_telegram(
            "Erreur Sauvegarde Calibration",
            f"Impossible d'écrire `{_CALIB_FILE}` :\n`{e}`",
            niveau="ERROR",
        )


def _check_model_drift(eng: str, bucket: str, entry: dict) -> None:
    """Alerte sur Telegram (max 1 fois / 24h) si le Brier Score d'un moteur IA dérive (> 0.30)."""
    if is_human_engine(eng) or entry.get("n", 0) < 15:
        return
    brier = float(entry["sum_brier"]) / float(entry["n"])
    if brier > 0.30:
        key = f"{bucket}_{eng}"
        now = time.time()
        if now - _DRIFT_COOLDOWN.get(key, 0.0) >= 86400:
            _DRIFT_COOLDOWN[key] = now
            bias = float(entry["sum_bias"]) / float(entry["n"])
            envoyer_alerte_telegram(
                "Dérive Modèle Détectée",
                f"Moteur : *{eng}* (`{bucket}`)\nBrier Score : `{brier:.3f}` (seuil 0.30)\nBiais moyen : `{bias:+.3f}` sur `{int(entry['n'])}` paris.",
                niveau="WARNING",
            )


def record_prediction_outcome(engine_name: str, league_code: str, prob_pred: float, won: bool) -> None:
    if not engine_name or not (0.01 <= float(prob_pred) <= 0.99):
        return
    p = float(prob_pred)
    y = 1.0 if won else 0.0
    brier_err = (p - y) ** 2
    bias_err = p - y

    db = _load_calib_db()
    eng = _clean_engine_name(engine_name)
    lg = str(league_code or "GLOBAL").upper()

    for bucket in dict.fromkeys([lg, "GLOBAL"]):
        entry = db.setdefault(bucket, {}).setdefault(eng, {"n": 0, "sum_brier": 0.0, "sum_bias": 0.0})
        if entry["n"] >= 40:
            entry["sum_brier"] = entry["sum_brier"] * 0.95 + brier_err * 2.0
            entry["sum_bias"] = entry["sum_bias"] * 0.95 + bias_err * 2.0
        else:
            entry["n"] += 1
            entry["sum_brier"] += brier_err
            entry["sum_bias"] += bias_err
        _check_model_drift(eng, bucket, entry)

    _save_calib_db(db)


def bootstrap_calibration_from_db(db: dict) -> int:
    """Initialise le Brier Score à partir de l'historique existant dans Supabase."""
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
            raw_pr = p.get("Proba") or p.get("Prob") or p.get("Prob (%)") or p.get("prob")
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
    if count > 0:
        envoyer_alerte_telegram(
            "Bootstrap Calibration",
            f"Base `engine_calibration_stats.json` reconstruite depuis Supabase ({count} paris analysés).",
            niveau="INFO",
        )
    return count


def get_calibrated_probability(engine_name: str, league_code: str, raw_prob: float) -> tuple[float, dict]:
    p = max(0.02, min(0.98, float(raw_prob)))
    db = _load_calib_db()
    eng = _clean_engine_name(engine_name)
    lg = str(league_code or "GLOBAL").upper()
    stats = (db.get(lg) or {}).get(eng) or (db.get("GLOBAL") or {}).get(eng)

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

    for eng_raw in engines:
        if is_human_engine(eng_raw):
            continue
        eng = _clean_engine_name(eng_raw)
        st_e = (db.get(lg) or {}).get(eng) or (db.get("GLOBAL") or {}).get(eng)
        if not st_e or st_e.get("n", 0) < 10:
            raw_scores[eng_raw] = 1.0
        else:
            brier = float(st_e["sum_brier"]) / float(st_e["n"])
            skill = max(0.35, min(2.2, (0.25 / max(0.08, brier)) ** 1.5))
            raw_scores[eng_raw] = skill

    tot = sum(raw_scores.values()) or 1.0
    return {k: (0.0 if is_human_engine(k) else round(raw_scores[k] / tot, 4)) for k in engines}

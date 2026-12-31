from datetime import datetime, timedelta
from notifier import send_alert

def detect_engines_to_retrain(db: dict, meta: dict, notify: bool = True) -> set[str]:
    """Règle unique : >= 15 paris avec CLV, ROI <= -8% ET CLV moy <= -1%, cooldown 14j."""
    now = datetime.utcnow()
    last_retrain = meta.get("_auto_retrain_ts") if isinstance(meta.get("_auto_retrain_ts"), dict) else {}
    stats: dict[str, list[tuple[float, float, float]]] = {}

    sources = [udata.get("paris") or [] for uid, udata in db.items() if not str(uid).startswith("_") and isinstance(udata, dict)]
    if isinstance(meta.get("_forward_ledger"), list):
        sources.append(meta["_forward_ledger"])

    for plist in sources:
        for p in plist:
            if not isinstance(p, dict):
                continue
            st_p = str(p.get("Statut") or p.get("status") or "")
            is_win = any(k in st_p for k in ("✅", "Gagné", "WIN"))
            is_loss = any(k in st_p for k in ("❌", "Perdu", "LOSS"))
            if not (is_win or is_loss):
                continue

            clv_raw = p.get("clv_percent") if p.get("clv_percent") is not None else p.get("clv")
            if clv_raw is None or clv_raw == "":
                continue
            try:
                clv_val = float(clv_raw)
            except (TypeError, ValueError):
                continue

            mot = str(p.get("Moteur") or p.get("Algo") or p.get("engine") or "").upper()
            eng_key = next((f"v{d}" for d in ("9", "8", "7", "6", "5", "4") if f"V{d}" in mot), "")
            if not eng_key:
                continue

            mise = float(p.get("Mise (€)", p.get("Mise", 1.0)) or 1.0)
            cote = float(p.get("Cote", p.get("odds", 1.0)) or 1.0)
            prof = (mise * (cote - 1.0)) if is_win else -mise
            stats.setdefault(eng_key, []).append((prof, mise, clv_val))

    to_retrain, alerts = set(), []
    for eng_key, records in stats.items():
        recent = records[-25:]
        if len(recent) < 15:
            continue

        prev_iso = last_retrain.get(eng_key)
        if prev_iso:
            try:
                if (now - datetime.fromisoformat(str(prev_iso))) < timedelta(days=14):
                    continue
            except Exception:
                pass

        roi_pct = (sum(x[0] for x in recent) / max(1e-6, sum(x[1] for x in recent))) * 100.0
        clv_avg = sum(x[2] for x in recent) / len(recent)

        if roi_pct <= -8.0 and clv_avg <= -1.0:
            to_retrain.add(eng_key)
            last_retrain[eng_key] = now.isoformat(timespec="seconds")
            alerts.append(f"• {eng_key.upper()} : ROI {roi_pct:+.1f}% | CLV {clv_avg:+.2f}% ({len(recent)}p)")

    if to_retrain:
        meta["_auto_retrain_ts"] = last_retrain
        if notify:
            try:
                send_alert(
                    "Règle Unique déclenchée (ROI ≤ -8% & CLV ≤ -1%) :\n" + "\n".join(alerts),
                    title="🧬 SMARTSTAKE • RECALIBRAGE AUTO ACTIVÉ",
                )
            except Exception:
                pass
    return to_retrain

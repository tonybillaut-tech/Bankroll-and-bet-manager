from datetime import datetime, timedelta
from database import load_db, HTTP_SESS, SUPABASE_URL, _sb_headers
from notifier import send_alert
from onglets.panier.calculs import now_paris
from stats_motors_filter import clean_motor_label

_SB_WEEKLY_UID = "_telegram_weekly_reports"


def _is_panier(p) -> bool:
    return isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier"))


def _source_kind(p: dict) -> str:
    srcs = p.get("Sources")
    if isinstance(srcs, list) and srcs:
        norm = {str(s).strip().lower() for s in srcs if str(s).strip()}
        if norm == {"humain"}:
            return "humain"
        if norm == {"ia"}:
            return "ia"
        return "mix"
    m = str(p.get("Moteur") or p.get("Algo") or "")
    if "Mix" in m:
        return "mix"
    if ("Humain" in m) or ("Manuel" in m):
        return "humain"
    return "ia"


def _get_float(p: dict, key: str):
    val = p.get(key)
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _parse_bet_date(p: dict) -> datetime | None:
    raw = str(p.get("Date") or p.get("Kickoff") or "").strip()
    if not raw:
        return None
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw[: len(fmt) + 2].strip(), fmt)
        except Exception:
            pass
    return None


def _already_sent_week(week_key: str) -> bool:
    try:
        r = HTTP_SESS.get(
            f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq.{_SB_WEEKLY_UID}&select=v4_meta",
            headers=_sb_headers(),
            timeout=6,
        )
        if r.status_code == 200 and r.json():
            meta = (r.json()[0] or {}).get("v4_meta")
            return isinstance(meta, dict) and bool(meta.get(week_key))
    except Exception:
        pass
    return False


def _mark_week_sent(week_key: str):
    try:
        cur = {}
        r = HTTP_SESS.get(
            f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq.{_SB_WEEKLY_UID}&select=v4_meta",
            headers=_sb_headers(),
            timeout=6,
        )
        if r.status_code == 200 and r.json():
            m = (r.json()[0] or {}).get("v4_meta")
            if isinstance(m, dict):
                cur = m
        cur[week_key] = now_paris().strftime("%Y-%m-%d %H:%M")
        trimmed = dict(list(cur.items())[-52:])
        HTTP_SESS.post(
            f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id",
            headers=_sb_headers(),
            json={"user_id": _SB_WEEKLY_UID, "v4_meta": trimmed},
            timeout=6,
        )
    except Exception:
        pass


def run_weekly_telegram_report(days: int = 7, force: bool = False) -> tuple[bool, str]:
    now = now_paris()
    iso_y, iso_w, _ = now.isocalendar()
    week_key = f"{iso_y}-W{iso_w:02d}"

    if not force and _already_sent_week(week_key):
        return True, f"Rapport hebdomadaire {week_key} déjà envoyé"

    db = load_db()
    if not isinstance(db, dict):
        return False, "Base Supabase inaccessible"

    cutoff = now - timedelta(days=days)
    par_moteur: dict[str, dict] = {}
    tot_g = tot_p = steam_count = 0
    tot_mise = tot_prof = 0.0
    clv_global: list[float] = []
    pin_clv_global: list[float] = []

    for uid, udata in db.items():
        if str(uid).startswith("_") or not isinstance(udata, dict):
            continue
        for p in (udata.get("paris") or []):
            if not isinstance(p, dict) or _is_panier(p) or _source_kind(p) != "ia":
                continue

            st_p = str(p.get("Statut", ""))
            is_win = "✅" in st_p or "Gagné" in st_p
            is_loss = "❌" in st_p or "Perdu" in st_p
            if not (is_win or is_loss):
                continue

            dt_p = _parse_bet_date(p)
            if dt_p is not None and dt_p < cutoff:
                continue

            mise = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
            cote = float(p.get("Cote", 1.0) or 1.0)
            if mise <= 0:
                continue

            raw_mot = str(p.get("Moteur") or p.get("Algo") or "IA").strip()
            mot = clean_motor_label("IA" if raw_mot in ("—", "-", "None", "nan", "") else raw_mot)

            d = par_moteur.setdefault(mot, {"P": 0, "G": 0, "B": 0.0, "M": 0.0, "CLV": [], "PIN": []})
            d["P"] += 1
            d["M"] += mise
            tot_mise += mise

            if is_win:
                gp = mise * (cote - 1.0)
                d["G"] += 1
                d["B"] += gp
                tot_g += 1
                tot_prof += gp
            else:
                d["B"] -= mise
                tot_p += 1
                tot_prof -= mise

            clv = _get_float(p, "clv_percent")
            if clv is not None:
                d["CLV"].append(clv)
                clv_global.append(clv)

            pin_clv = _get_float(p, "pinnacle_clv_percent")
            if pin_clv is not None:
                d["PIN"].append(pin_clv)
                pin_clv_global.append(pin_clv)

            if p.get("steam_move_alert"):
                steam_count += 1

    if not par_moteur:
        return True, f"Aucun pari IA réglé sur les {days} derniers jours"

    ranked = []
    for mot, d in par_moteur.items():
        roi = (d["B"] / d["M"]) * 100.0 if d["M"] > 0 else 0.0
        wr = (d["G"] / d["P"]) * 100.0 if d["P"] > 0 else 0.0
        clv_m = (sum(d["CLV"]) / len(d["CLV"])) if d["CLV"] else None
        pin_m = (sum(d["PIN"]) / len(d["PIN"])) if d["PIN"] else None
        ranked.append((roi, d["B"], d["P"], wr, clv_m, len(d["CLV"]), pin_m, mot))
    ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)

    tot_n = tot_g + tot_p
    tot_roi = (tot_prof / tot_mise * 100.0) if tot_mise > 0 else 0.0
    tot_wr = (tot_g / tot_n * 100.0) if tot_n > 0 else 0.0

    clv_parts = []
    if clv_global:
        clv_parts.append(f"CLV {sum(clv_global)/len(clv_global):+.2f}%")
    if pin_clv_global:
        clv_parts.append(f"Pin {sum(pin_clv_global)/len(pin_clv_global):+.2f}%")
    if steam_count > 0:
        clv_parts.append(f"⚡{steam_count}")
    clv_str = f" • {' | '.join(clv_parts)}" if clv_parts else ""

    medals = ("🥇", "🥈", "🥉")
    lines = [
        f"📅 Bilan 7j ({cutoff.strftime('%d/%m')} → {now.strftime('%d/%m')}) : {tot_n} paris IA",
        f"💰 Global : {tot_prof:+.2f} € ({tot_roi:+.1f}% ROI • {tot_wr:.0f}% réussite{clv_str})\n",
        "🧠 Classement Moteurs IA :",
    ]

    for idx, (roi, prof, n_b, wr, clv_m, n_clv, pin_m, mot) in enumerate(ranked):
        ico = medals[idx] if idx < 3 else "•"
        m_clv = []
        if clv_m is not None:
            m_clv.append(f"CLV {clv_m:+.1f}%")
        if pin_m is not None:
            m_clv.append(f"Pin {pin_m:+.1f}%")
        clv_tag = f" • {' | '.join(m_clv)}" if m_clv else ""
        lines.append(f"{ico} {mot} : {roi:+.1f}% ROI ({prof:+.2f} € | {n_b}p • {wr:.0f}%{clv_tag})")

    best_roi, _, _, _, _, _, _, best_mot = ranked[0]
    if best_roi > 0:
        lines.append(f"\n🏆 Leader : {best_mot} ({best_roi:+.1f}% ROI)")

    worst_roi, _, worst_n, _, worst_clv, worst_n_clv, worst_pin, worst_mot = ranked[-1]
    if len(ranked) > 1 and worst_n >= 15 and worst_roi <= -8.0:
        pin_note = f" (Pin {worst_pin:+.1f}%)" if worst_pin is not None else ""
        if worst_clv is not None and worst_clv > -1.0:
            lines.append(
                f"🛡️ Variance sur {worst_mot} : ROI {worst_roi:+.1f}% mais CLV {worst_clv:+.1f}%{pin_note} > -1% → Maintien."
            )
        elif worst_clv is not None and worst_n_clv >= 15 and worst_clv <= -1.0:
            lines.append(
                f"🚨 Règle Unique {worst_mot} : ROI {worst_roi:+.1f}% & CLV {worst_clv:+.1f}%{pin_note} ({worst_n_clv}p) → Recalibrage auto activé cette nuit."
            )

    title = f"📊 SMARTSTAKE • RAPPORT HEBDO IA ({week_key})"
    ok = send_alert("\n".join(lines).strip(), title=title)
    if ok and not force:
        _mark_week_sent(week_key)
    return (True, f"Rapport {week_key} envoyé") if ok else (False, "Échec envoi Telegram")


if __name__ == "__main__":
    ok, msg = run_weekly_telegram_report(days=7, force=False)
    print(f"[SmartStake Weekly] ok={ok} | {msg}")


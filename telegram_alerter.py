import hashlib
from database import HTTP_SESS, SUPABASE_URL, _sb_headers
from notifier import send_alert

_SB_ALERT_UID = "_telegram_sent_alerts"

def _load_sent_cache() -> dict:
    try:
        r = HTTP_SESS.get(
            f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq.{_SB_ALERT_UID}&select=v4_meta",
            headers=_sb_headers(),
            timeout=6,
        )
        if r.status_code == 200 and r.json():
            meta = (r.json()[0] or {}).get("v4_meta")
            return meta if isinstance(meta, dict) else {}
    except Exception:
        pass
    return {}

def _save_sent_cache(cache: dict):
    try:
        trimmed = dict(list(cache.items())[-120:])
        hdrs = dict(_sb_headers())
        hdrs["Prefer"] = "resolution=merge-duplicates,return=minimal"
        HTTP_SESS.post(
            f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id",
            headers=hdrs,
            json={"user_id": _SB_ALERT_UID, "v4_meta": trimmed},
            timeout=6,
        )
    except Exception:
        pass

def send_panier_top_telegram(scored: list[dict], fr: bool = True, force: bool = True, min_edge: float = 5.0) -> tuple[bool, str]:
    picks = [s for s in scored if float(s.get("score", 0)) > 0 and float(s.get("edge", 0)) >= (0.0 if force else min_edge)][:5]
    if not picks:
        return False, ("Aucune sélection rentable" if fr else "No value selection")
    cache = {} if force else _load_sent_cache()
    to_send = []
    for s in picks:
        sig = hashlib.sha1(f"{s.get('match')}|{s.get('prono')}".encode()).hexdigest()[:12]
        if force or float(s.get("edge", 0)) >= float(cache.get(sig, -999.0)) + 3.0:
            to_send.append((sig, s))
    if not to_send:
        return True, "Déjà notifié"

    medals = ("🥇", "🥈", "🥉", "4️⃣", "5️⃣")
    lines = []
    for idx, (sig, s) in enumerate(to_send):
        m_clean = str(s.get("match", "")).split(" (")[0]
        pr_clean = str(s.get("prono", ""))
        steam_txt = f" ⚡STEAM -{float(s.get('steam_pct', 0)):.1f}%" if s.get("has_steam") else ""
        pin_txt = f" • PinFair {float(s.get('pin_fair', 0)):.2f}" if float(s.get("pin_fair", 0)) > 1.0 else ""
        lines.append(
            f"{medals[idx]} {m_clean}{steam_txt}\n"
            f"👉 {pr_clean} @ {float(s.get('cote', 0)):.2f}{pin_txt} "
            f"(IA {float(s.get('proba', 0)):.1f}% • Edge {float(s.get('edge', 0)):+.1f}% • Ind. {float(s.get('score', 0)):.2f})\n"
        )
        cache[sig] = round(float(s.get("edge", 0)), 2)

    title = "💎 SMARTSTAKE • ALERTE VALUE BET PANIER" if fr else "💎 SMARTSTAKE • BET SLIP VALUE ALERT"
    ok = send_alert("\n".join(lines).strip(), title=title)
    if ok and not force:
        _save_sent_cache(cache)
    return (True, "OK") if ok else (False, "Échec envoi (vérifie TELEGRAM_BOT_TOKEN dans Secrets Streamlit)")

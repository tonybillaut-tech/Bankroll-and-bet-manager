import hashlib, html, os
import streamlit as st
from database import HTTP_SESS, SUPABASE_URL, _sb_headers

_SB_ALERT_UID = "_telegram_sent_alerts"

def _get_tg_creds() -> tuple[str, str]:
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    cid = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not tok or not cid:
        try:
            tok = tok or str(st.secrets.get("TELEGRAM_BOT_TOKEN", ""))
            cid = cid or str(st.secrets.get("TELEGRAM_CHAT_ID", ""))
        except Exception:
            pass
    return tok.strip(), cid.strip()

def _load_sent_cache() -> dict:
    try:
        r = HTTP_SESS.get(f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq.{_SB_ALERT_UID}&select=v4_meta", headers=_sb_headers(), timeout=6)
        if r.status_code == 200 and r.json():
            meta = (r.json()[0] or {}).get("v4_meta")
            return meta if isinstance(meta, dict) else {}
    except Exception:
        pass
    return {}

def _save_sent_cache(cache: dict):
    try:
        trimmed = dict(list(cache.items())[-120:])
        HTTP_SESS.post(f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id", headers=_sb_headers(), json={"user_id": _SB_ALERT_UID, "v4_meta": trimmed}, timeout=6)
    except Exception:
        pass

def send_telegram_html(text: str) -> tuple[bool, str]:
    tok, cid = _get_tg_creds()
    if not tok or not cid:
        return False, "Secrets TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID manquants"
    try:
        r = HTTP_SESS.post(f"https://telegram.org{tok}/sendMessage", json={"chat_id": cid, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=10)
        if r.status_code == 200 and r.json().get("ok"):
            return True, "OK"
        return False, f"Telegram HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)

def send_panier_top_telegram(scored: list[dict], fr: bool = True, force: bool = True, min_edge: float = 3.0) -> tuple[bool, str]:
    picks = [s for s in scored if float(s.get("score", 0)) > 0 and float(s.get("edge", 0)) >= (0.0 if force else min_edge)][:5]
    if not picks:
        return False, ("Aucune sélection rentable à envoyer" if fr else "No value selection to send")

    cache = {} if force else _load_sent_cache()
    to_send = []
    for s in picks:
        sig = hashlib.sha1(f"{s.get('match')}|{s.get('prono')}".encode()).hexdigest()[:12]
        prev_edge = float(cache.get(sig, -999.0))
        if force or float(s.get("edge", 0)) >= prev_edge + 3.0:
            to_send.append((sig, s))

    if not to_send:
        return True, ("Déjà notifié (aucune hausse de cote significative)" if fr else "Already notified")

    medals = ("🥇", "🥈", "🥉", "4️⃣", "5️⃣")
    lines = ["💎 <b>SMARTSTAKE • TOP OPPORTUNITÉS PANIER</b>\n" if fr else "💎 <b>SMARTSTAKE • TOP BET SLIP PICKS</b>\n"]
    for idx, (sig, s) in enumerate(to_send):
        m_clean = html.escape(str(s.get("match", "")).split(" (")[0])
        pr_clean = html.escape(str(s.get("prono", "")))
        lines.append(
            f"{medals[idx]} <b>{m_clean}</b>\n"
            f"👉 <code>{pr_clean}</code> @ <b>{float(s.get('cote', 0)):.2f}</b>\n"
            f"📊 IA : <b>{float(s.get('proba', 0)):.1f}%</b> • Edge : <b>{float(s.get('edge', 0)):+.1f}%</b> • Ind. : <b>{float(s.get('score', 0)):.2f}</b>\n"
        )
        cache[sig] = round(float(s.get("edge", 0)), 2)

    ok, msg = send_telegram_html("\n".join(lines).strip())
    if ok and not force:
        _save_sent_cache(cache)
    return ok, msg

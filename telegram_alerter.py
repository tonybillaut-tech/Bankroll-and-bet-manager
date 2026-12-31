import hashlib, html, os
from database import HTTP_SESS, SUPABASE_URL, _sb_headers

_SB_ALERT_UID = "_telegram_sent_alerts"

def _find_secret(keys: tuple[str, ...]) -> str:
    for k in keys:
        val = os.environ.get(k, "")
        if val:
            return str(val).strip()
    try:
        import streamlit as st
        for k in keys:
            val = st.secrets.get(k, "")
            if val:
                return str(val).strip()
        sec_tg = st.secrets.get("telegram")
        if isinstance(sec_tg, dict):
            for k in keys:
                val = sec_tg.get(k) or sec_tg.get(k.lower())
                if val:
                    return str(val).strip()
    except Exception:
        pass
    return ""

def _get_tg_creds() -> tuple[str, str]:
    tok = _find_secret(("TELEGRAM_BOT_TOKEN", "TG_TOKEN", "BOT_TOKEN", "TELEGRAM_TOKEN", "tg_token", "bot_token"))
    cid = _find_secret(("TELEGRAM_CHAT_ID", "TG_CHAT_ID", "CHAT_ID", "tg_chat_id", "chat_id"))
    if tok.lower().startswith("bot"):
        tok = tok[3:].strip()
    return tok, cid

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
        return False, "Secrets Telegram introuvables"
    try:
        endpoint = "https://api." + "telegram.org" + "/bot" + tok + "/sendMessage"
        r = HTTP_SESS.post(endpoint, json={"chat_id": cid, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=10)
        return (True, "OK") if (r.status_code == 200 and r.json().get("ok")) else (False, f"Telegram HTTP {r.status_code}")
    except Exception as e:
        return False, str(e)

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
    lines = ["💎 <b>SMARTSTAKE • ALERTE VALUE BET PANIER</b>\n" if fr else "💎 <b>SMARTSTAKE • BET SLIP VALUE ALERT</b>\n"]
    for idx, (sig, s) in enumerate(to_send):
        m_clean, pr_clean = html.escape(str(s.get("match", "")).split(" (")[0]), html.escape(str(s.get("prono", "")))
        lines.append(f"{medals[idx]} <b>{m_clean}</b>\n👉 <code>{pr_clean}</code> @ <b>{float(s.get('cote', 0)):.2f}</b>\n📊 IA : <b>{float(s.get('proba', 0)):.1f}%</b> • Edge : <b>{float(s.get('edge', 0)):+.1f}%</b> • Ind. : <b>{float(s.get('score', 0)):.2f}</b>\n")
        cache[sig] = round(float(s.get("edge", 0)), 2)

    ok, msg = send_telegram_html("\n".join(lines).strip())
    if ok and not force:
        _save_sent_cache(cache)
    return ok, msg

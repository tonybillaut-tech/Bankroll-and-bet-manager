import hashlib
import json
import os
import time
import urllib.request
from typing import Optional

_RECENT_HC: dict[str, float] = {}
_SB_HC_UID = "_telegram_hc_alerts"

def _get_secret(key: str) -> str:
    val = os.environ.get(key, "").strip()
    if val:
        return val
    try:
        import streamlit as st
        return str(st.secrets.get(key, "")).strip()
    except Exception:
        return ""

def _post_json(url: str, payload: dict, timeout: float = 8.0, extra_headers: Optional[dict] = None) -> tuple[bool, str]:
    try:
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "User-Agent": "SmartStake-Bot/1.0"}
        if extra_headers:
            headers.update(extra_headers)
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return (200 <= resp.status < 300), f"HTTP {resp.status}"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"

def _sb_hc_headers() -> Optional[dict]:
    sb_key = _get_secret("SUPABASE_KEY")
    if not sb_key:
        return None
    return {
        "apikey": sb_key,
        "Authorization": f"Bearer {sb_key}",
        "Content-Type": "application/json",
    }

def _load_hc_cache() -> dict:
    sb_url = _get_secret("SUPABASE_URL").rstrip("/")
    hdrs = _sb_hc_headers()
    if not sb_url or not hdrs:
        return {}
    try:
        req = urllib.request.Request(
            f"{sb_url}/rest/v1/smartstake_users?user_id=eq.{_SB_HC_UID}&select=v4_meta",
            headers=hdrs,
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            if 200 <= resp.status < 300:
                rows = json.loads(resp.read().decode("utf-8"))
                if rows and isinstance(rows[0].get("v4_meta"), dict):
                    return rows[0]["v4_meta"]
    except Exception:
        pass
    return {}

def _save_hc_cache(cache: dict):
    sb_url = _get_secret("SUPABASE_URL").rstrip("/")
    hdrs = _sb_hc_headers()
    if not sb_url or not hdrs:
        return
    hdrs["Prefer"] = "resolution=merge-duplicates,return=minimal"
    trimmed = dict(list(cache.items())[-150:])
    _post_json(
        f"{sb_url}/rest/v1/smartstake_users?on_conflict=user_id",
        {"user_id": _SB_HC_UID, "v4_meta": trimmed},
        timeout=5.0,
        extra_headers=hdrs,
    )

def send_alert(text: str, title: Optional[str] = None) -> bool:
    if not text or not str(text).strip():
        return False

    safe_title = str(title or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    safe_text = str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    full_msg = f"<b>{safe_title}</b>\n{safe_text}" if safe_title else safe_text
    sent_any = False

    tg_token = _get_secret("TELEGRAM_BOT_TOKEN")
    tg_chat = _get_secret("TELEGRAM_CHAT_ID")
    if tg_token and tg_chat:
        host = "api." + "telegram.org"
        tg_url = f"https://{host}/bot{tg_token}/sendMessage"
        ok_tg, info_tg = _post_json(tg_url, {"chat_id": tg_chat, "text": full_msg, "parse_mode": "HTML"})
        print(f"📲 Telegram : {info_tg}", flush=True)
        sent_any = sent_any or ok_tg
    else:
        print("⚠️ Telegram : secrets manquants (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID)", flush=True)

    dc_url = _get_secret("DISCORD_WEBHOOK_URL")
    if dc_url:
        dc_msg = f"**{title}**\n{text}" if title else str(text)
        ok_dc, info_dc = _post_json(dc_url, {"content": dc_msg[:1950]})
        print(f"📲 Discord : {info_dc}", flush=True)
        sent_any = sent_any or ok_dc

    return sent_any

def notify_nightly_report(
    dur_min: float,
    ligues_ok: int,
    records: int,
    top_txt: str,
    clv_line: str = "",
) -> bool:
    lines = [
        f"⏱️ Durée : {dur_min} min | 🌍 Ligues : {ligues_ok} | 🏆 Records : {records}",
        f"🥇 Top : {top_txt}",
    ]
    if clv_line:
        lines.append(f"📊 CLV : {clv_line}")
    return send_alert("\n".join(lines), title="🤖 SmartStake — Bilan Auto-Train")

def notify_high_confidence_pick(
    ligue: str,
    match: str,
    pronostic: str,
    cote: float,
    edge_pct: float,
    moteur: str,
) -> bool:
    m_clean = str(match).split(" (")[0].strip().lower()
    raw_key = f"{m_clean}|{str(pronostic).strip().lower()}|{str(moteur).strip().lower()}"
    sig = hashlib.sha1(raw_key.encode("utf-8")).hexdigest()[:14]

    now_ts = time.time()
    if (now_ts - _RECENT_HC.get(sig, 0.0)) < 300:
        return True

    cache = _load_hc_cache()
    prev_cote = float(cache.get(sig, 0.0) or 0.0)
    if prev_cote > 0.0 and float(cote) < (prev_cote + 0.10):
        _RECENT_HC[sig] = now_ts
        return True

    msg = (
        f"🏆 {ligue} — {match}\n"
        f"🎯 Issue : {pronostic} @ {cote:.2f} (Edge {edge_pct:+.1f}%)\n"
        f"🧠 Moteur : {moteur}"
    )
    ok = send_alert(msg, title="🚨 Signal Haute Confiance SmartStake")
    if ok:
        _RECENT_HC[sig] = now_ts
        cache[sig] = round(float(cote), 2)
        _save_hc_cache(cache)
    return ok


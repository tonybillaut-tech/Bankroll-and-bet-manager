import json
import os
import urllib.request
from typing import Optional

def _get_secret(key: str) -> str:
    """Récupère un secret depuis les variables d'environnement ou st.secrets."""
    val = os.environ.get(key, "").strip()
    if val:
        return val
    try:
        import streamlit as st
        return str(st.secrets.get(key, "")).strip()
    except Exception:
        return ""

def _post_json(url: str, payload: dict, timeout: float = 6.0) -> bool:
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "SmartStake-Bot/1.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False

def send_alert(text: str, title: Optional[str] = None) -> bool:
    """
    Envoie une notification sur Telegram et/ou Discord si les clés sont configurées.
    Ne lève jamais d'exception pour ne pas interrompre le pipeline ou l'UI.
    """
    if not text or not str(text).strip():
        return False

    full_msg = f"*{title}*\n{text}" if title else str(text)
    sent_any = False

    # 1. Telegram (TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID)
    tg_token = _get_secret("TELEGRAM_BOT_TOKEN")
    tg_chat = _get_secret("TELEGRAM_CHAT_ID")
    if tg_token and tg_chat:
        tg_url = f"https://telegram.org{tg_token}/sendMessage"
        ok_tg = _post_json(tg_url, {"chat_id": tg_chat, "text": full_msg, "parse_mode": "Markdown"})
        sent_any = sent_any or ok_tg

    # 2. Discord (DISCORD_WEBHOOK_URL)
    dc_url = _get_secret("DISCORD_WEBHOOK_URL")
    if dc_url:
        dc_msg = f"**{title}**\n{text}" if title else str(text)
        ok_dc = _post_json(dc_url, {"content": dc_msg[:1950]})
        sent_any = sent_any or ok_dc

    return sent_any

def notify_nightly_report(
    dur_min: float,
    ligues_ok: int,
    records: int,
    top_txt: str,
    clv_line: str = "",
) -> bool:
    """Envoie le résumé du cycle nocturne auto_train.py."""
    lines = [
        f"⏱️ Durée : `{dur_min} min` | 🌍 Ligues : `{ligues_ok}` | 🏆 Records : `{records}`",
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
    """Envoie une alerte sniper lorsqu'un signal haute confiance est détecté."""
    msg = (
        f"🏆 {ligue} — **{match}**\n"
        f"🎯 Issue : `{pronostic}` @ **{cote:.2f}** (Edge `{edge_pct:+.1f}%`)\n"
        f"🧠 Moteur : `{moteur}`"
    )
    return send_alert(msg, title="🚨 Signal Haute Confiance SmartStake")

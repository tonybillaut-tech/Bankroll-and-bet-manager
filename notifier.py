import json
import os
import urllib.request
from typing import Optional

def _get_secret(key: str) -> str:
    val = os.environ.get(key, "").strip()
    if val:
        return val
    try:
        import streamlit as st
        return str(st.secrets.get(key, "")).strip()
    except Exception:
        return ""

def _post_json(url: str, payload: dict, timeout: float = 8.0) -> tuple[bool, str]:
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "SmartStake-Bot/1.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return (200 <= resp.status < 300), f"HTTP {resp.status}"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"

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
    msg = (
        f"🏆 {ligue} — {match}\n"
        f"🎯 Issue : {pronostic} @ {cote:.2f} (Edge {edge_pct:+.1f}%)\n"
        f"🧠 Moteur : {moteur}"
    )
    return send_alert(msg, title="🚨 Signal Haute Confiance SmartStake")

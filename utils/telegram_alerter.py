import os
import traceback
import requests
from datetime import datetime

def envoyer_alerte_telegram(titre: str, message: str, niveau: str = "INFO") -> bool:
    """Envoie une notification formatée sur Telegram via l'API Bot."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print(f"[Telegram Alerter] Variables manquantes. ({niveau}) {titre}")
        return False

    icones = {"INFO": "✅", "WARNING": "⚠️", "ERROR": "🚨"}
    icone = icones.get(niveau.upper(), "ℹ️")
    horodatage = datetime.now().strftime("%d/%m %H:%M")

    texte = (
        f"{icone} *SmartStake — {titre}*\n"
        f"🕒 `{horodatage}`\n\n"
        f"{message}"
    )

    url = f"https://telegram.org{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": texte[:4000],  # Limite stricte de l'API Telegram
        "parse_mode": "Markdown"
    }

    try:
        resp = requests.post(url, json=payload, timeout=10)
        return resp.status_code == 200
    except Exception as e:
        print(f"[Telegram Alerter] Échec d'envoi : {e}")
        return False

def notifier_crash(nom_script: str, erreur: Exception) -> None:
    """Formate proprement le traceback d'une exception et l'envoie."""
    tb = "".join(traceback.format_exception(type(erreur), erreur, erreur.__traceback__))
    extrait_tb = tb[-1500:]  # Garde la fin du traceback (la plus utile)
    msg = f"Crash détecté dans `{nom_script}` :\n```python\n{extrait_tb}\n```"
    envoyer_alerte_telegram(f"Erreur Critique ({nom_script})", msg, niveau="ERROR")

import json
import os
from datetime import datetime, timezone
import requests

V9_KEYS = ("genesis_genes", "genesis_roi", "genesis_paris")

def _get_creds() -> tuple[str, str]:
    url, key = os.getenv("SUPABASE_URL", ""), os.getenv("SUPABASE_KEY", "")
    if not url or not key:
        try:
            import streamlit as st
            url = url or st.secrets.get("SUPABASE_URL", "")
            key = key or st.secrets.get("SUPABASE_KEY", "")
        except Exception:
            pass
    if not url or not key:
        raise RuntimeError("SUPABASE_URL et SUPABASE_KEY introuvables (env ou .streamlit/secrets.toml).")
    return url.rstrip("/"), key

def run_reset(force_retrain: bool = True, backup_file: str = "backup_v9_genes.json"):
    url, key = _get_creds()
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    endpoint = f"{url}/rest/v1/smartstake_db?id=eq.1"

    resp = requests.get(endpoint, headers=headers, timeout=15)
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise RuntimeError("Aucune donnée trouvée dans smartstake_db (id=1).")

    db = rows[0].get("data") or {}
    backup = {"timestamp": datetime.now(timezone.utc).isoformat(), "migrants": db.get("_v9_migrants", []), "leagues": {}}
    purged = 0

    for k, val in db.items():
        if not isinstance(val, dict) or k.startswith("_"):
            continue
        if any(vk in val for vk in V9_KEYS):
            backup["leagues"][k] = {vk: val.get(vk) for vk in V9_KEYS if vk in val}
            for vk in V9_KEYS:
                val.pop(vk, None)
            if force_retrain:
                val.pop("last_trained_sig", None)
            purged += 1

    db["_v9_migrants"] = []
    with open(backup_file, "w", encoding="utf-8") as f:
        json.dump(backup, f, ensure_ascii=False, indent=2)

    patch = requests.patch(endpoint, headers=headers, json={"data": db}, timeout=15)
    patch.raise_for_status()
    print(f"✅ V9 Genesis réinitialisé : {purged} ligues purgées (sauvegarde -> {backup_file}).")

if __name__ == "__main__":
    run_reset(force_retrain=True)

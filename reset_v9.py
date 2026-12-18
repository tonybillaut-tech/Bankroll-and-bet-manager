import json
from datetime import datetime, timezone
from db_io import HTTP_SESS, SUPABASE_URL, sb_headers, upsert_row

V9_KEYS = ("genesis_genes", "genesis_roi", "genesis_paris")

def run_reset(force_retrain: bool = True, backup_file: str = "backup_v9_genes.json"):
    url = f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq._v4_meta&select=v4_meta"
    resp = HTTP_SESS.get(url, headers=sb_headers(prefer="return=representation"), timeout=15)
    resp.raise_for_status()
    rows = resp.json()
    if not rows:
        raise RuntimeError("Ligne _v4_meta introuvable dans smartstake_users.")

    meta = rows[0].get("v4_meta") or {}
    backup = {"timestamp": datetime.now(timezone.utc).isoformat(), "migrants": meta.get("_v9_migrants", []), "leagues": {}}
    purged = 0

    for k, val in meta.items():
        if not isinstance(val, dict) or k.startswith("_"):
            continue
        if any(vk in val for vk in V9_KEYS):
            backup["leagues"][k] = {vk: val.get(vk) for vk in V9_KEYS if vk in val}
            for vk in V9_KEYS:
                val.pop(vk, None)
            if force_retrain:
                val.pop("last_trained_sig", None)
            purged += 1

    meta["_v9_migrants"] = []
    with open(backup_file, "w", encoding="utf-8") as f:
        json.dump(backup, f, ensure_ascii=False, indent=2)

    ok, err = upsert_row({"user_id": "_v4_meta", "v4_meta": meta})
    if not ok:
        raise RuntimeError(f"Échec sauvegarde Supabase : {err}")
    print(f"✅ V9 Genesis réinitialisé : {purged} ligues purgées (sauvegarde -> {backup_file}).")

if __name__ == "__main__":
    run_reset(force_retrain=True)


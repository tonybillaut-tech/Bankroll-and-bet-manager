from datetime import datetime, timezone
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def apply_candidate_with_backup(
    user_id: str,
    workspace: dict[str, Any],
    algo_name: str = "Amy",
) -> tuple[bool, str]:
    """
    Sauvegarde le modèle actif dans previous_dna avant d'appliquer candidate_dna.
    Efface ensuite le drapeau de notification pending_update.
    """
    current_dna = workspace.get("active_dna")
    candidate_dna = workspace.get("candidate_dna")

    if not isinstance(current_dna, dict) or not isinstance(candidate_dna, dict):
        return False, "Configuration active ou candidate introuvable."

    backup_payload = {
        "algo_name": algo_name,
        "saved_at": _now_iso(),
        "formula": current_dna.get("formula"),
        "roi_snapshot": current_dna.get("roi_snapshot"),
        "dna": current_dna,
    }

    next_active_dna = {
        **candidate_dna,
        "updated_at": _now_iso(),
        "source": "nightly_candidate",
    }

    patch_body = {
        "previous_dna": backup_payload,
        "active_dna": next_active_dna,
        "candidate_dna": None,
        "pending_update": False,
        "update_reason": None,
    }

    # Adapte cet appel à ta fonction REST Supabase existante dans state_sync.py
    ok = supabase_patch_workspace(user_id=user_id, payload=patch_body)
    if not ok:
        return False, "Échec de la sauvegarde Supabase."

    return True, f"Modèle {algo_name} mis à jour. Ancienne version conservée."


def rollback_model(
    user_id: str,
    workspace: dict[str, Any],
    algo_name: str = "Amy",
) -> tuple[bool, str]:
    """
    Restaure previous_dna comme modèle actif et conserve l'actuel en secours
    (échange N / N-1 pour éviter toute perte si le clic est accidentel).
    """
    backup = workspace.get("previous_dna")
    current_dna = workspace.get("active_dna")

    if not isinstance(backup, dict) or not isinstance(backup.get("dna"), dict):
        return False, "Aucune version précédente disponible."

    restored_dna = {
        **backup["dna"],
        "restored_at": _now_iso(),
        "source": "rollback",
    }

    new_backup = None
    if isinstance(current_dna, dict):
        new_backup = {
            "algo_name": algo_name,
            "saved_at": _now_iso(),
            "formula": current_dna.get("formula"),
            "roi_snapshot": current_dna.get("roi_snapshot"),
            "dna": current_dna,
        }

    patch_body = {
        "active_dna": restored_dna,
        "previous_dna": new_backup,
        "pending_update": False,
    }

    ok = supabase_patch_workspace(user_id=user_id, payload=patch_body)
    if not ok:
        return False, "Échec de la restauration Supabase."

    return True, f"Version précédente de {algo_name} restaurée."


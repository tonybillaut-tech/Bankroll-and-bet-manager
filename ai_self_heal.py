import json
import os
from datetime import datetime, timezone
from typing import Any
import requests
from ai_diag_csv import DEFAULT_GENES, diagnose_csv_errors, propose_candidate_genes

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def _sb_workspace_endpoint() -> tuple[str | None, dict[str, str]]:
    url = str(os.environ.get("SUPABASE_URL", "")).strip().rstrip("/")
    sb_id = str(os.environ.get("SUPABASE_ID", "")).strip()
    if not url and sb_id:
        url = f"https://{sb_id}.supabase.co"
    key = str(
        os.environ.get("SUPABASE_KEY", "")
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        or os.environ.get("SUPABASE_ANON_KEY", "")
    ).strip()
    if not url or not key:
        return None, {}
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }
    return f"{url}/rest/v1/user_workspace", headers

def _fetch_workspaces() -> tuple[list[dict[str, Any]], str]:
    endpoint, headers = _sb_workspace_endpoint()
    if not endpoint:
        return [], "MISSING_ENV_SUPABASE_ID_OR_KEY"
    try:
        r = requests.get(
            endpoint,
            headers={"apikey": headers["apikey"], "Authorization": headers["Authorization"]},
            params={"select": "workspace_id,draft_state", "limit": 500},
            timeout=10,
        )
        if r.status_code == 200 and isinstance(r.json(), list):
            return r.json(), "OK"
        return [], f"HTTP_{r.status_code}: {r.text[:140]}"
    except Exception as exc:
        return [], f"EXC: {exc}"

def _upsert_workspace_draft(workspace_id: str, draft_state: dict[str, Any]) -> bool:
    endpoint, headers = _sb_workspace_endpoint()
    if not endpoint:
        return False
    try:
        r = requests.post(
            endpoint,
            headers=headers,
            json={"workspace_id": workspace_id, "draft_state": draft_state, "updated_at": _now_iso()},
            timeout=10,
        )
        return r.status_code in (200, 201, 204)
    except Exception:
        return False

def run_self_heal(
    csv_paths: list[str],
    target_algo_name: str = "Amy",
    min_roi_delta: float = 1.5,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Diagnostique les CSV et écrit `_ai_candidate_update` dans Supabase si un gain est trouvé."""
    diag = diagnose_csv_errors(csv_paths)
    workspaces, sb_status = _fetch_workspaces()
    updated_users: list[str] = []

    for row in workspaces:
        ws_id = str(row.get("workspace_id") or "").strip().lower()
        if not ws_id:
            continue
        draft = dict(row.get("draft_state") or {})
        custom_algos = draft.get("custom_algos") if isinstance(draft.get("custom_algos"), dict) else {}

        algo_name = target_algo_name if target_algo_name in custom_algos else next(iter(custom_algos.keys()), target_algo_name)
        current_genes = custom_algos.get(algo_name) if isinstance(custom_algos.get(algo_name), dict) else DEFAULT_GENES

        candidate_genes, roi_delta = propose_candidate_genes(current_genes, diag)
        if candidate_genes == {**DEFAULT_GENES, **current_genes} or roi_delta < min_roi_delta:
            continue

        draft["_ai_candidate_update"] = {
            "pending": True,
            "algo_name": algo_name,
            "reason": diag["reason_fr"],
            "roi_delta": roi_delta,
            "genes": candidate_genes,
            "generated_at": _now_iso(),
        }

        if not dry_run and _upsert_workspace_draft(ws_id, draft):
            updated_users.append(ws_id)

    return {
        "supabase_status": sb_status,
        "diagnostic": diag,
        "workspaces_scanned": len(workspaces),
        "workspaces_updated": updated_users,
    }

if __name__ == "__main__":
    raw_paths = os.environ.get("SELF_HEAL_CSV_PATHS", "")
    paths = [p.strip() for p in raw_paths.split(",") if p.strip()]
    algo = os.environ.get("SELF_HEAL_ALGO_NAME", "Amy")
    dry = os.environ.get("SELF_HEAL_DRY_RUN", "0").strip() in ("1", "true", "yes")
    summary = run_self_heal(paths, target_algo_name=algo, dry_run=dry)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

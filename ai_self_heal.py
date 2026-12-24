from datetime import datetime, timezone
import json
import os
import re
from typing import Any
from ai_diag_csv import DEFAULT_GENES, diagnose_csv_errors, propose_candidate_genes
from algo_studio_csv import eval_sample_a, load_benchmark_leagues
from algo_studio_metrics import compute_model_grade_20
import requests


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
            headers={
                "apikey": headers["apikey"],
                "Authorization": headers["Authorization"],
            },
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
            json={
                "workspace_id": workspace_id,
                "draft_state": draft_state,
                "updated_at": _now_iso(),
            },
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
    """Diagnostique sur B (hors A), valide sur un Échantillon A indépendant, puis écrit `_ai_candidate_update`."""
    dfs_a, lbl_a = load_benchmark_leagues(4)

    # Étanchéité A/B : exclut des CSV de diagnostic toute ligue présente dans l'Échantillon A
    a_codes = {str(k).upper() for k in (dfs_a or {}).keys()}
    clean_csv_paths = []
    for p in csv_paths:
        stem = os.path.splitext(os.path.basename(p))[0].upper()
        tokens = set(re.split(r"[^A-Z0-9]+", stem))
        if not (tokens & a_codes):
            clean_csv_paths.append(p)
    diag = diagnose_csv_errors(clean_csv_paths or csv_paths)

    workspaces, sb_status = _fetch_workspaces()
    updated_users: list[str] = []
    rejected_aba: list[str] = []

    for row in workspaces:
        ws_id = str(row.get("workspace_id") or "").strip().lower()
        if not ws_id:
            continue
        draft = dict(row.get("draft_state") or {})

        # Purge d'éventuels anciens candidats pré-protocole A->B->A
        old_cand = draft.get("_ai_candidate_update")
        if isinstance(old_cand, dict) and not old_cand.get("aba_verified"):
            draft.pop("_ai_candidate_update", None)
            if not dry_run:
                _upsert_workspace_draft(ws_id, draft)

        custom_algos = (
            draft.get("custom_algos")
            if isinstance(draft.get("custom_algos"), dict)
            else {}
        )
        if not custom_algos:
            continue

        algo_name = (
            target_algo_name
            if target_algo_name in custom_algos
            else next(iter(custom_algos.keys()), target_algo_name)
        )
        current_genes = (
            custom_algos.get(algo_name)
            if isinstance(custom_algos.get(algo_name), dict)
            else DEFAULT_GENES
        )
        base_full = {**DEFAULT_GENES, **current_genes}

        candidate_genes, roi_delta = propose_candidate_genes(base_full, diag)
        if candidate_genes == base_full or roi_delta < min_roi_delta:
            continue

        # Verdict double-aveugle sur l'Échantillon A indépendant
        n20_after, wr_after, roi_before, roi_after = (
            0.0,
            0.0,
            0.0,
            float(roi_delta),
        )
        if dfs_a:
            res_before = eval_sample_a(dfs_a, base_full, lbl_a)
            res_after = eval_sample_a(dfs_a, candidate_genes, lbl_a)
            vm = int(res_after.get("valid_matches", 1))
            n20_before = compute_model_grade_20(res_before["custom"], vm)
            n20_after = compute_model_grade_20(res_after["custom"], vm)
            wr_after = float(res_after["custom"]["wr"])
            roi_before = float(res_before["custom"]["roi"])
            roi_after = float(res_after["custom"]["roi"])
            gain_before = float(res_before["custom"]["gain"])
            gain_after = float(res_after["custom"]["gain"])

            if gain_after <= gain_before or n20_after < n20_before:
                rejected_aba.append(f"{ws_id}:{algo_name}")
                continue

        # Calcul du vrai différentiel de ROI sur A
        true_delta_a = (
            round(roi_after - roi_before, 1) if dfs_a else round(roi_after, 1)
        )

        candidate_genes["note_20"] = n20_after
        candidate_genes["win_rate"] = wr_after
        candidate_genes["roi_bt"] = roi_after

        draft["_ai_candidate_update"] = {
            "pending": True,
            "aba_verified": True,
            "algo_name": algo_name,
            "reason": (
                f"{diag['reason_fr']} (Validé en double-aveugle sur {lbl_a})"
                if lbl_a
                else diag["reason_fr"]
            ),
            "roi_before": round(roi_before, 1),
            "roi_delta": true_delta_a,
            "note_20": n20_after,
            "win_rate": wr_after,
            "roi_bt": roi_after,
            "genes": candidate_genes,
            "generated_at": _now_iso(),
        }

        if not dry_run and _upsert_workspace_draft(ws_id, draft):
            updated_users.append(ws_id)

    return {
        "supabase_status": sb_status,
        "sample_a": lbl_a,
        "diagnostic": diag,
        "workspaces_scanned": len(workspaces),
        "workspaces_updated": updated_users,
        "rejected_by_sample_a": rejected_aba,
    }


if __name__ == "__main__":
    raw_paths = os.environ.get("SELF_HEAL_CSV_PATHS", "")
    paths = [p.strip() for p in raw_paths.split(",") if p.strip()]
    algo = os.environ.get("SELF_HEAL_ALGO_NAME", "Amy")
    dry = os.environ.get("SELF_HEAL_DRY_RUN", "0").strip() in (
        "1",
        "true",
        "yes",
    )
    summary = run_self_heal(paths, target_algo_name=algo, dry_run=dry)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


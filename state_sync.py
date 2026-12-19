import requests
import streamlit as st
from datetime import datetime, timezone, timedelta

# Clés légères synchronisées automatiquement dans l'URL
URL_KEYS = ["selected_league", "league", "comp", "selected_match_id"]

# Clés persistantes longues durées conservées dans draft_state (hors expiration 4h du brouillon OCR)
PERSISTENT_STATE_KEYS = ("_ai_candidate_update", "_ai_backup_algos")

def _sb_cfg():
    sb_id = str(st.secrets.get("SUPABASE_ID", "")).strip()
    url = str(st.secrets.get("SUPABASE_URL", "") or (f"https://{sb_id}.supabase.co" if sb_id else "")).rstrip("/")
    key = str(st.secrets.get("SUPABASE_KEY", "")).strip()
    if not url or not key:
        return None, None
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }
    return f"{url}/rest/v1/user_workspace", headers

def _fetch_raw_draft(user: str) -> tuple[dict, datetime | None]:
    endpoint, headers = _sb_cfg()
    if not endpoint or not user:
        return {}, None
    try:
        r = requests.get(
            endpoint,
            headers=headers,
            params={"workspace_id": f"eq.{str(user).lower()}", "select": "draft_state,updated_at"},
            timeout=4,
        )
        if r.status_code == 200 and r.json():
            row = r.json()[0]
            draft = row.get("draft_state") or {}
            updated_at = datetime.fromisoformat(row["updated_at"].replace("Z", "+00:00"))
            return draft, updated_at
    except Exception:
        pass
    return {}, None

def restore_user_workspace(user: str):
    """Restaure l'URL, les notifications IA et le dernier brouillon utilisateur après reconnexion mobile."""
    if not user:
        return

    # 1. Restauration immédiate depuis les paramètres d'URL
    for key in URL_KEYS:
        if key not in st.session_state and key in st.query_params:
            st.session_state[key] = st.query_params[key]

    # 2. Si la session a été réinitialisée par le mobile, recharge depuis Supabase REST
    if not st.session_state.get("_workspace_restored"):
        st.session_state["_workspace_restored"] = True
        draft, updated_at = _fetch_raw_draft(user)
        if not draft:
            save_user_workspace(user, {"_initialized": True})
            return

        # Restauration sans limite de temps des évolutions IA et sauvegardes N-1
        for p_key in PERSISTENT_STATE_KEYS:
            if p_key in draft and p_key not in st.session_state:
                st.session_state[p_key] = draft[p_key]

        # Restauration des brouillons temporaires (< 4h, ex. OCR mobile)
        if updated_at and (datetime.now(timezone.utc) - updated_at < timedelta(hours=4)):
            for k, v in draft.items():
                if k not in PERSISTENT_STATE_KEYS and k not in st.session_state:
                    st.session_state[k] = v

    # 3. Notification discrète si une mise à jour nocturne est en attente
    cand = st.session_state.get("_ai_candidate_update")
    has_pending = isinstance(cand, dict) and bool(cand.get("pending"))
    st.session_state["_ai_has_pending_update"] = has_pending

    if has_pending and not st.session_state.get("_ai_update_toasted"):
        st.session_state["_ai_update_toasted"] = True
        algo_nm = cand.get("algo_name") or "ton modèle"
        st.toast(
            f"💡 Mise à jour IA disponible pour {algo_nm} dans le 🧪 Labo IA !",
            icon="🧬",
        )

def sync_url_params():
    """Maintient l'URL à jour avec la ligue/match en cours."""
    for key in URL_KEYS:
        val = st.session_state.get(key)
        if val is not None and st.query_params.get(key) != str(val):
            st.query_params[key] = str(val)

def save_user_workspace(user: str, draft_dict: dict):
    """Sauvegarde les données lourdes (ex: scan OCR) en préservant les sauvegardes IA existantes."""
    if not user or not draft_dict:
        return
    endpoint, headers = _sb_cfg()
    if not endpoint:
        return

    merged = dict(draft_dict)
    for p_key in PERSISTENT_STATE_KEYS:
        if p_key in st.session_state and p_key not in merged:
            merged[p_key] = st.session_state[p_key]

    try:
        requests.post(
            endpoint,
            headers=headers,
            json={
                "workspace_id": str(user).lower(),
                "draft_state": merged,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            timeout=4,
        )
    except Exception:
        pass

def persist_ai_evolution_state(user: str, candidate_update: dict | None, backups: dict | None):
    """Met à jour uniquement les blocs d'évolution IA (candidate + backup N-1) dans Supabase."""
    if not user:
        return
    endpoint, headers = _sb_cfg()
    if not endpoint:
        return

    current_draft, _ = _fetch_raw_draft(user)
    if candidate_update is None:
        current_draft.pop("_ai_candidate_update", None)
    else:
        current_draft["_ai_candidate_update"] = candidate_update

    if backups is not None:
        current_draft["_ai_backup_algos"] = backups

    try:
        requests.post(
            endpoint,
            headers=headers,
            json={
                "workspace_id": str(user).lower(),
                "draft_state": current_draft,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            timeout=4,
        )
    except Exception:
        pass

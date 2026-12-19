import requests
import streamlit as st
from datetime import datetime, timezone, timedelta

# Clés légères synchronisées automatiquement dans l'URL
URL_KEYS = ["selected_league", "league", "comp", "selected_match_id"]

def _sb_cfg():
    url = str(st.secrets.get("SUPABASE_URL", "")).rstrip("/")
    key = str(st.secrets.get("SUPABASE_KEY", ""))
    if not url or not key:
        return None, None
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }
    return f"{url}/rest/v1/user_workspace", headers

def restore_user_workspace(user: str):
    """Restaure l'URL et le dernier brouillon utilisateur après reconnexion mobile."""
    if not user:
        return

    # 1. Restauration immédiate depuis les paramètres d'URL
    for key in URL_KEYS:
        if key not in st.session_state and key in st.query_params:
            st.session_state[key] = st.query_params[key]

    # 2. Si la session a été réinitialisée par le mobile, recharge depuis Supabase REST
    if not st.session_state.get("_workspace_restored"):
        st.session_state["_workspace_restored"] = True
        endpoint, headers = _sb_cfg()
        if not endpoint:
            return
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
                if datetime.now(timezone.utc) - updated_at < timedelta(hours=4):
                    for k, v in draft.items():
                        if k not in st.session_state:
                            st.session_state[k] = v
        except Exception:
            pass

def sync_url_params():
    """Maintient l'URL à jour avec la ligue/match en cours."""
    for key in URL_KEYS:
        val = st.session_state.get(key)
        if val is not None and st.query_params.get(key) != str(val):
            st.query_params[key] = str(val)

def save_user_workspace(user: str, draft_dict: dict):
    """Sauvegarde les données lourdes (ex: scan OCR) via l'API REST Supabase."""
    if not user or not draft_dict:
        return
    endpoint, headers = _sb_cfg()
    if not endpoint:
        return
    try:
        requests.post(
            endpoint,
            headers=headers,
            json={
                "workspace_id": str(user).lower(),
                "draft_state": draft_dict,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            timeout=4,
        )
    except Exception:
        pass

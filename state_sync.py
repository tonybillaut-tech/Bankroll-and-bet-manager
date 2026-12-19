import streamlit as st
from datetime import datetime, timezone, timedelta
from supabase import create_client

# Clés légères synchronisées dans l'URL
URL_KEYS = ["selected_league", "league", "comp", "selected_match_id"]

@st.cache_resource
def _get_sb():
    url = st.secrets.get("SUPABASE_URL")
    key = st.secrets.get("SUPABASE_KEY")
    if url and key:
        return create_client(url, key)
    return None

def restore_user_workspace(user: str):
    """Restaure l'URL et le dernier brouillon utilisateur après reconnexion mobile."""
    if not user:
        return

    # 1. Restauration immédiate depuis les paramètres d'URL
    for key in URL_KEYS:
        if key not in st.session_state and key in st.query_params:
            st.session_state[key] = st.query_params[key]

    # 2. Si la session a été réinitialisée par le mobile, recharge depuis Supabase
    if not st.session_state.get("_workspace_restored"):
        st.session_state["_workspace_restored"] = True
        sb = _get_sb()
        if not sb:
            return
        try:
            res = (
                sb.table("user_workspace")
                .select("draft_state, updated_at")
                .eq("workspace_id", str(user).lower())
                .maybe_single()
                .execute()
            )
            if res and res.data and res.data.get("draft_state"):
                updated_at = datetime.fromisoformat(res.data["updated_at"].replace("Z", "+00:00"))
                if datetime.now(timezone.utc) - updated_at < timedelta(hours=4):
                    for k, v in res.data["draft_state"].items():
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
    """Sauvegarde les données lourdes (ex: scan OCR) pour cet utilisateur."""
    if not user or not draft_dict:
        return
    sb = _get_sb()
    if not sb:
        return
    try:
        sb.table("user_workspace").upsert({
            "workspace_id": str(user).lower(),
            "draft_state": draft_dict,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }).execute()
    except Exception:
        pass

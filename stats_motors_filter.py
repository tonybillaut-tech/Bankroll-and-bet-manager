import re
import streamlit as st
from database import load_db

_OFFICIAL_TOKENS = {"v4", "v5", "v6", "v7", "v8", "v9", "compromis", "ia", "ai", "darwin", "symbolic", "genesis", "quant", "poisson"}
_AUTH_KEYS = ("_studio_ukey", "user", "user_id", "username", "auth_user", "current_user", "logged_user")


def clean_motor_label(raw: str) -> str:
    s = re.sub(r"\s+", " ", str(raw or "")).strip()
    low = s.lower()
    if "compromis" in low:
        return s
    if "v7" in low:
        return "👑 V7 Symbolic"
    if "v9" in low:
        return "🧬 V9 Genesis"
    if "v6" in low:
        return "⚛️ V6 Quant"
    if "v5" in low:
        return "🦎 V5 Darwin"
    if "v4" in low:
        return "🔮 V4 Meta"
    return s


def get_active_custom_names() -> tuple[bool, set[str]]:
    names, found_user = set(), False
    try:
        db = load_db() or {}
        vu = {k.lower(): k for k in db if k != "_v4_meta" and isinstance(db.get(k), dict)}
        uid = ""
        for k_auth in _AUTH_KEYS:
            val = st.session_state.get(k_auth)
            if isinstance(val, str) and val.strip():
                s = val.strip().lower()
                uid = vu.get(s) or vu.get(f"user_{s}", "")
                if uid:
                    break
        if uid:
            found_user = True
            ca = (db.get(uid) or {}).get("custom_algos")
            if isinstance(ca, dict):
                names.update(str(k).strip().lower() for k in ca if not str(k).startswith("__"))
        loc = st.session_state.get("_local_custom_algos")
        if isinstance(loc, dict):
            found_user = True
            names.update(str(k).strip().lower() for k in loc if not str(k).startswith("__"))
    except Exception:
        pass
    return found_user, names


def is_active_motor(label: str, found_user: bool, active_customs: set[str]) -> bool:
    clean_no_emoji = re.sub(r"^[^\w]+", "", label).strip().lower()
    words = set(re.findall(r"[a-z0-9]+", clean_no_emoji))
    if words & _OFFICIAL_TOKENS:
        return True
    if not found_user:
        return True
    return clean_no_emoji in active_customs

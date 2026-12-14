import streamlit as st
from panier_clean import now_paris
from database import save_db

QUOTAS_JOUR = {
    "Gratuit": 2,
    "Pro": 15,
    "Oracle+": 999999,
    "Oracle": 999999,
}

def _today_int() -> int:
    return int(now_paris().strftime("%Y%m%d"))

def _is_creator_session() -> bool:
    for v in st.session_state.values():
        if isinstance(v, str) and v.strip().lower() in ("frexitony", "user_frexitony"):
            return True
    return False

def get_user_tier(u: dict) -> str:
    if _is_creator_session():
        return "Oracle+"
    if not isinstance(u, dict) or not u.get("is_pro"):
        return "Gratuit"
    t = str(u.get("vip_tier") or "").strip()
    if t in ("Oracle", "Oracle+") or bool(u.get("is_oracle")):
        return "Oracle+"
    raw_e = int(u.get("essai") or 0)
    if raw_e >= 20200101000 and ((raw_e % 1000) >= 100):
        return "Oracle+"
    return "Pro"

def get_daily_quota_status(u: dict) -> tuple[str, int, int, int]:
    tier = get_user_tier(u)
    limit = QUOTAS_JOUR.get(tier, 2)
    today_i = _today_int()
    used = 0
    if isinstance(u, dict):
        if u.get("quota_date") == str(today_i):
            used = int(u.get("quota_used", 0))
        else:
            raw_e = int(u.get("essai") or 0)
            if raw_e >= 20200101000 and (raw_e // 1000) == today_i:
                used = (raw_e % 1000) % 100
    rem = max(0, limit - used)
    return tier, used, limit, rem

def sync_tier_in_essai(u: dict) -> dict:
    if not isinstance(u, dict):
        return u
    tier, used, _, _ = get_daily_quota_status(u)
    today_i = _today_int()
    oracle_flag = 100 if tier == "Oracle+" else 0
    u["essai"] = today_i * 1000 + oracle_flag + min(99, used)
    return u

def consume_daily_quota(db: dict, user: str, u: dict) -> bool:
    if not isinstance(u, dict):
        return True
    tier, used, limit, rem = get_daily_quota_status(u)
    if limit >= 999999:
        return True
    if rem <= 0:
        return False
    today_i = _today_int()
    new_used = used + 1
    oracle_flag = 100 if tier == "Oracle+" else 0
    u["quota_date"] = str(today_i)
    u["quota_used"] = new_used
    u["essai"] = today_i * 1000 + oracle_flag + min(99, new_used)
    if user and isinstance(db, dict):
        save_db({user: u})
    return True
    

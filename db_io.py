import json, math, time, requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import streamlit as st

SUPABASE_ID = "tnvjjzyssyeyvipqltws"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InRudmpqenlzc3lleXZpcHFsdHdzIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTU1Njk4NTYsImV4cCI6MjExMTE0NTg1Nn0.9VXz2mIHj-jcBfZvZWoTBIF0zSsVb3aDXoKP2P0Q7F8"
SUPABASE_URL = "".join(["ht", "tps:", "//", SUPABASE_ID, ".supa", "base.", "co"])

def _build_session() -> requests.Session:
    s = requests.Session()
    ad = HTTPAdapter(max_retries=Retry(total=3, backoff_factor=0.5, status_forcelist=(408, 429, 500, 502, 503, 504), allowed_methods=("GET", "POST", "PATCH")))
    s.mount("https://", ad)
    s.mount("http://", ad)
    return s

HTTP_SESS = _build_session()

def sb_headers(prefer: str = "resolution=merge-duplicates,return=minimal") -> dict:
    return {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Content-Type": "application/json", "Prefer": prefer}

def _sanitize(v):
    if hasattr(v, "item"): v = v.item()
    if isinstance(v, float): return 0.0 if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(v, dict): return {str(k): _sanitize(val) for k, val in v.items()}
    if isinstance(v, (list, tuple)): return [_sanitize(x) for x in v]
    return v if (v is None or isinstance(v, (str, int, bool))) else str(v)

def upsert_row(payload: dict) -> tuple[bool, str]:
    url = f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id"
    clean = json.loads(json.dumps(_sanitize(payload)))
    last_err = ""
    for attempt in range(3):
        try:
            r = HTTP_SESS.post(url, headers=sb_headers(), json=clean, timeout=15)
            if r.status_code in (200, 201, 204):
                return True, ""
            last_err = f"HTTP {r.status_code}: {r.text[:140]}"
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
        if attempt < 2:
            time.sleep(0.4 * (attempt + 1))
    return False, last_err

@st.cache_data(ttl=30, show_spinner=False)
def fetch_db_cached() -> tuple[dict, str]:
    try:
        r = HTTP_SESS.get(f"{SUPABASE_URL}/rest/v1/smartstake_users?select=*", headers=sb_headers(prefer="return=representation"), timeout=15)
        if r.status_code == 200:
            db, meta = {}, {}
            for row in r.json():
                uid = row.get("user_id")
                if not uid: continue
                if uid == "_v4_meta":
                    meta = row.get("v4_meta") or {}
                    db["_v4_meta"] = meta
                else:
                    p_raw = row.get("paris")
                    db[uid] = {
                        "capital_depart": float(row.get("capital_depart") or 20.0),
                        "paris": p_raw if isinstance(p_raw, list) else [],
                        "is_pro": bool(row.get("is_pro", False)),
                        "essai": int(row.get("essai") or 0),
                        "pin_hash": str(row.get("pin_hash") or ""),
                        "is_android": bool(row.get("is_android", False)),
                        "onboarding_version": row.get("onboarding_version"),
                        "onboarding_completed_at": row.get("onboarding_completed_at"),
                    }
            if isinstance(meta, dict):
                for uid, uobj in db.items():
                    if uid != "_v4_meta" and isinstance(uobj, dict) and isinstance(meta.get(f"_custom_algos_{uid}"), dict):
                        uobj["custom_algos"] = meta[f"_custom_algos_{uid}"]
            return db, ""
        return {}, f"Lecture Supabase ({r.status_code}): {r.text[:140]}"
    except Exception as e:
        return {}, f"Erreur lecture Supabase: {e}"

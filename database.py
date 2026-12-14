import json
import math
import time
import hashlib
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import streamlit as st

SUPABASE_ID = "tnvjjzyssyeyvipqltws"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InRudmpqenlzc3lleXZpcHFsdHdzIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTU1Njk4NTYsImV4cCI6MjExMTE0NTg1Nn0.9VXz2mIHj-jcBfZvZWoTBIF0zSsVb3aDXoKP2P0Q7F8"
SUPABASE_URL = "".join(["ht", "tps:", "//", SUPABASE_ID, ".supa", "base.", "co"])

def _get_http_session() -> requests.Session:
    sess = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=0.6,
        status_forcelist=(408, 429, 500, 502, 503, 504),
        allowed_methods=("GET", "POST", "PATCH"),
    )
    adapter = HTTPAdapter(max_retries=retry)
    sess.mount("https://", adapter)
    sess.mount("http://", adapter)
    return sess

_HTTP = _get_http_session()

def hash_pin(pin: str) -> str:
    if not pin:
        return ""
    return hashlib.sha256(f"smartstake_salt_{pin.strip()}".encode("utf-8")).hexdigest()

def _sb_headers(prefer: str = "resolution=merge-duplicates,return=minimal"):
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": prefer,
    }

def _sanitize_value(v):
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return 0.0
        return v
    if isinstance(v, dict):
        return {str(k): _sanitize_value(val) for k, val in v.items()}
    if isinstance(v, (list, tuple)):
        return [_sanitize_value(x) for x in v]
    if v is None or isinstance(v, (str, int, bool)):
        return v
    return str(v)

def _clean_json(obj):
    return json.loads(json.dumps(_sanitize_value(obj)))

def load_db():
    try:
        r = _HTTP.get(
            f"{SUPABASE_URL}/rest/v1/smartstake_users?select=*",
            headers=_sb_headers(prefer="return=representation"),
            timeout=15,
        )
        if r.status_code == 200:
            db = {}
            meta = {}
            for row in r.json():
                uid = row.get("user_id")
                if not uid:
                    continue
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
                    }
            if isinstance(meta, dict):
                for uid, uobj in db.items():
                    if uid != "_v4_meta" and isinstance(uobj, dict):
                        ca = meta.get(f"_custom_algos_{uid}")
                        if isinstance(ca, dict):
                            uobj["custom_algos"] = ca
            st.session_state["last_db_err"] = ""
            return db
        st.session_state["last_db_err"] = f"Lecture Supabase ({r.status_code}): {r.text[:140]}"
    except Exception as e:
        st.session_state["last_db_err"] = f"Erreur lecture Supabase: {e}"
    return {}

def _upsert_row(payload: dict) -> tuple[bool, str]:
    url = f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id"
    clean_payload = _clean_json(payload)
    last_err = ""
    for attempt in range(3):
        try:
            r = _HTTP.post(url, headers=_sb_headers(), json=clean_payload, timeout=15)
            if r.status_code in (200, 201, 204):
                return True, ""
            last_err = f"HTTP {r.status_code}: {r.text[:160]}"
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
        if attempt < 2:
            time.sleep(0.5 * (attempt + 1))
    return False, last_err

def save_db(data):
    if not isinstance(data, dict) or not data:
        st.session_state["last_db_err"] = "Données de sauvegarde vides ou invalides."
        return False

    only_meta = list(data.keys()) == ["_v4_meta"]
    ok_all = True
    errors = []

    for uid, udata in data.items():
        if uid == "_v4_meta":
            if not only_meta:
                continue
            ok, err = _upsert_row({"user_id": "_v4_meta", "v4_meta": udata})
            if not ok:
                ok_all = False
                errors.append(f"_v4_meta -> {err}")
        else:
            if not isinstance(udata, dict):
                continue
            if len(data) > 2:
                active_uid = str(st.session_state.get("user_id") or st.session_state.get("user") or "").strip().lower()
                if active_uid and str(uid).lower() != active_uid:
                    continue
            p_list = udata.get("paris") if isinstance(udata.get("paris"), list) else []
            body = {
                "user_id": str(uid),
                "capital_depart": float(udata.get("capital_depart") or 20.0),
                "paris": p_list,
                "is_pro": bool(udata.get("is_pro", False)),
                "essai": int(udata.get("essai") or 0),
                "pin_hash": str(udata.get("pin_hash") or ""),
            }
            ok, err = _upsert_row(body)
            if not ok:
                ok_all = False
                errors.append(f"{uid} -> {err}")

            if isinstance(udata.get("custom_algos"), dict):
                cur_db = load_db() or {}
                meta_d = cur_db.get("_v4_meta") if isinstance(cur_db.get("_v4_meta"), dict) else {}
                meta_d[f"_custom_algos_{uid}"] = udata["custom_algos"]
                _upsert_row({"user_id": "_v4_meta", "v4_meta": meta_d})

    if ok_all:
        st.session_state["last_db_err"] = ""
    else:
        st.session_state["last_db_err"] = " | ".join(errors) if errors else "Échec inconnu lors de l'envoi."
    return ok_all

def redeem_vip_code(code: str, user_id: str) -> bool:
    c_clean = code.strip().upper()
    if not c_clean:
        return False
    sb_base = f"{SUPABASE_URL}/rest/v1/vip_codes"
    try:
        r = _HTTP.get(
            f"{sb_base}?code=eq.{c_clean}&select=*",
            headers=_sb_headers(prefer="return=representation"),
            timeout=10,
        )
        if r.status_code == 200:
            item = next(iter(r.json()), None)
            if item and not item.get("is_used", False):
                up = _HTTP.patch(
                    f"{sb_base}?code=eq.{c_clean}",
                    headers=_sb_headers(),
                    json={"is_used": True, "used_by": user_id},
                    timeout=10,
                )
                return up.status_code in (200, 204)
            elif item and item.get("is_used", False):
                st.warning("Ce code a déjà été utilisé.")
            else:
                st.warning(f"Code '{c_clean}' introuvable.")
    except Exception as e:
        st.warning(f"Détail : {e}")
    return False
    

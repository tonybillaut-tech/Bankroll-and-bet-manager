import copy, hashlib
import streamlit as st
from db_io import SUPABASE_ID, SUPABASE_KEY, SUPABASE_URL, HTTP_SESS, sb_headers as _sb_headers, upsert_row, fetch_db_cached

def hash_pin(pin: str) -> str:
    return hashlib.sha256(f"smartstake_salt_{pin.strip()}".encode("utf-8")).hexdigest() if pin else ""

def load_db():
    db, err = fetch_db_cached()
    try:
        st.session_state["last_db_err"] = err
    except Exception:
        pass
    out = copy.deepcopy(db)
    if isinstance(out, dict):
        for uid, udata in out.items():
            if uid != "_v4_meta" and isinstance(udata, dict):
                ca = udata.get("custom_algos")
                if isinstance(ca, dict):
                    if "__draft__" in ca:
                        udata["_studio_draft"] = ca.pop("__draft__")
                    if "__ana_draft__" in ca:
                        udata["_ana_draft"] = ca.pop("__ana_draft__")
    return out

def save_db(data):
    if not isinstance(data, dict) or not data:
        st.session_state["last_db_err"] = "Données de sauvegarde vides ou invalides."
        return False

    only_meta = list(data.keys()) == ["_v4_meta"]
    ok_all, errors = True, []

    for uid, udata in data.items():
        if uid == "_v4_meta":
            if not only_meta: continue
            ok, err = upsert_row({"user_id": "_v4_meta", "v4_meta": udata})
            if not ok: ok_all = False; errors.append(f"_v4_meta -> {err}")
        else:
            if not isinstance(udata, dict): continue
            if len(data) > 2:
                active_uid = str(st.session_state.get("user_id") or st.session_state.get("user") or "").strip().lower()
                if active_uid and str(uid).lower() != active_uid: continue
            body = {
                "user_id": str(uid),
                "capital_depart": float(udata.get("capital_depart") or 20.0),
                "paris": udata.get("paris") if isinstance(udata.get("paris"), list) else [],
                "is_pro": bool(udata.get("is_pro", False)),
                "essai": int(udata.get("essai") or 0),
                "pin_hash": str(udata.get("pin_hash") or ""),
                "is_android": bool(udata.get("is_android", False)),
                "onboarding_version": udata.get("onboarding_version") or None,
                "onboarding_completed_at": udata.get("onboarding_completed_at") or None,
            }
            ok, err = upsert_row(body)
            if not ok: ok_all = False; errors.append(f"{uid} -> {err}")
            has_ca = isinstance(udata.get("custom_algos"), dict)
            has_draft = "_studio_draft" in udata
            has_ana = "_ana_draft" in udata
            if has_ca or has_draft or has_ana:
                cur_db = load_db() or {}
                meta_d = cur_db.get("_v4_meta") if isinstance(cur_db.get("_v4_meta"), dict) else {}
                ca_to_save = dict(udata["custom_algos"]) if has_ca else dict((cur_db.get(uid) or {}).get("custom_algos") or {})
                ca_to_save.pop("__draft__", None)
                ca_to_save.pop("__ana_draft__", None)
                draft_val = udata.get("_studio_draft") if has_draft else (cur_db.get(uid) or {}).get("_studio_draft")
                if isinstance(draft_val, dict) and draft_val:
                    ca_to_save["__draft__"] = draft_val
                ana_val = udata.get("_ana_draft") if has_ana else (cur_db.get(uid) or {}).get("_ana_draft")
                if isinstance(ana_val, dict) and ana_val:
                    ca_to_save["__ana_draft__"] = ana_val
                meta_d[f"_custom_algos_{uid}"] = ca_to_save
                upsert_row({"user_id": "_v4_meta", "v4_meta": meta_d})

    fetch_db_cached.clear()
    st.session_state["last_db_err"] = "" if ok_all else (" | ".join(errors) or "Échec inconnu lors de l'envoi.")
    return ok_all

def redeem_vip_code(code: str, user_id: str) -> bool:
    c_clean = code.strip().upper()
    if not c_clean: return False
    sb_base = f"{SUPABASE_URL}/rest/v1/vip_codes"
    try:
        r = HTTP_SESS.get(f"{sb_base}?code=eq.{c_clean}&select=*", headers=_sb_headers(prefer="return=representation"), timeout=10)
        if r.status_code == 200:
            item = next(iter(r.json()), None)
            if item and not item.get("is_used", False):
                up = HTTP_SESS.patch(f"{sb_base}?code=eq.{c_clean}", headers=_sb_headers(), json={"is_used": True, "used_by": user_id}, timeout=10)
                return up.status_code in (200, 204)
            st.warning("Ce code a déjà été utilisé." if (item and item.get("is_used")) else f"Code '{c_clean}' introuvable.")
    except Exception as e:
        st.warning(f"Détail : {e}")
    return False

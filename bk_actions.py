import streamlit as st
from database import load_db, save_db
from moteur import CHAMPIONNATS

_CODE_TO_FLAG = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}

def resolve_uid_bk(fresh: dict, fallback: str = "") -> str:
    vu = {k.lower(): k for k in fresh if k != "_v4_meta"} if isinstance(fresh, dict) else {}
    if fallback and fallback.strip().lower() in vu:
        return vu[fallback.strip().lower()]
    for k in ("user_id", "user", "username", "pseudo", "login"):
        val = st.session_state.get(k)
        if isinstance(val, str) and val.strip().lower() in vu:
            return vu[val.strip().lower()]
    for val in st.session_state.values():
        if isinstance(val, str):
            s = val.strip().lower()
            if s in vu:
                return vu[s]
            if f"user_{s}" in vu:
                return vu[f"user_{s}"]
    if len(vu) == 1:
        return next(iter(vu.values()))
    if fallback and fallback.strip():
        return fallback.strip()
    for k in ("user_id", "user", "username", "pseudo", "login"):
        val = st.session_state.get(k)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""

def fmt_source(val, fr: bool = True) -> str:
    s = str(val or "").strip()
    if "Manuel" in s or "Humain" in s:
        return "👤 Humain" if fr else "👤 Manual"
    if not s or s in ("—", "-", "None", "nan"):
        return "🤖 IA" if fr else "🤖 AI"
    return s

def fmt_code(val, fr: bool = True) -> str:
    s = str(val or "").strip()
    if s == "CUP":
        return "🏆 Coupe" if fr else "🏆 Cup"
    if s == "MIX":
        return "🎫 Mixte" if fr else "🎫 Mix"
    return _CODE_TO_FLAG.get(s, s)

def net_gain(row) -> float:
    st_p = str(row.get("Statut", ""))
    m = float(row.get("Mise (€)", row.get("Mise", 0.0)) or 0.0)
    c = float(row.get("Cote", 1.0) or 1.0)
    if "✅" in st_p or "Gagné" in st_p:
        return round(m * (c - 1.0), 2)
    if "❌" in st_p or "Perdu" in st_p:
        return round(-m, 2)
    return 0.0

def fmt_pin_cell(p: dict) -> str:
    if not isinstance(p, dict):
        return "—"
    parts = []
    if p.get("steam_move_alert"):
        sp = abs(float(p.get("steam_move_pct") or 0.0))
        parts.append(f"⚡-{sp:.1f}%")
    pin_clv = p.get("pinnacle_clv_percent")
    if pin_clv not in (None, ""):
        try:
            parts.append(f"{float(pin_clv):+.1f}%")
        except (TypeError, ValueError):
            pass
    return " ".join(parts) if parts else "—"

def find_bet_index(p_list: list, idx_hint: int, bet_obj: dict) -> int:
    if 0 <= idx_hint < len(p_list):
        cand = p_list[idx_hint]
        if isinstance(cand, dict) and cand.get("Match") == bet_obj.get("Match") and ("⏳" in str(cand.get("Statut", "")) or "cours" in str(cand.get("Statut", ""))):
            return idx_hint
    for i, cand in enumerate(p_list):
        if isinstance(cand, dict) and cand.get("Match") == bet_obj.get("Match") and str(cand.get("Kickoff", "")) == str(bet_obj.get("Kickoff", "")) and ("⏳" in str(cand.get("Statut", "")) or "cours" in str(cand.get("Statut", ""))):
            return i
    for i, cand in enumerate(p_list):
        if isinstance(cand, dict) and cand.get("Match") == bet_obj.get("Match") and ("⏳" in str(cand.get("Statut", "")) or "cours" in str(cand.get("Statut", ""))):
            return i
    return idx_hint if 0 <= idx_hint < len(p_list) else -1

def apply_bet_action(fresh_db, uid, u_fresh, paris, idx_p, bet_obj, new_status, is_delete, msg_ok, fr):
    net_db = load_db()
    base_db = net_db if (isinstance(net_db, dict) and len(net_db) > 0) else (dict(fresh_db) if isinstance(fresh_db, dict) else {})
    real_uid = resolve_uid_bk(base_db, uid)

    if not real_uid:
        st.session_state["flash_msg"] = "⚠️ Identifiant utilisateur introuvable pour la sauvegarde." if fr else "⚠️ User ID not found for saving."
        return

    target_u = dict(base_db.get(real_uid)) if isinstance(base_db.get(real_uid), dict) else dict(u_fresh or {})
    p_list = list(target_u.get("paris")) if isinstance(target_u.get("paris"), list) else list(paris)
    real_idx = find_bet_index(p_list, idx_p, bet_obj)

    if real_idx != -1:
        if is_delete:
            p_list.pop(real_idx)
        else:
            updated_bet = dict(p_list[real_idx])
            updated_bet["Statut"] = new_status
            p_list[real_idx] = updated_bet

    target_u["paris"] = p_list
    base_db[real_uid] = target_u
    ok = save_db({real_uid: target_u})

    if isinstance(st.session_state.get("db"), dict):
        st.session_state["db"][real_uid] = target_u

    if not ok:
        err_d = str(st.session_state.get("last_db_err") or "Réponse Supabase invalide")
        st.session_state["flash_msg"] = f"⚠️ {'Échec sauvegarde' if fr else 'Save failed'} ({real_uid}) : {err_d}"
        return

    try:
        st.cache_data.clear()
    except Exception:
        pass
    st.session_state["flash_msg"] = msg_ok

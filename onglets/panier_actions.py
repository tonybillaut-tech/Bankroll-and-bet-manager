import streamlit as st
from database import load_db, save_db

TAGS = ("🛒", "Panier", "📝", "Brouillon")

def is_p(p):
    return isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in TAGS)

def get_uid(db):
    if isinstance(db, dict):
        vu = {k.lower().strip(): k for k in db if k != "_v4_meta"}
        vals = [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login", "current_user")] + list(st.session_state.values())
        for v in vals:
            if isinstance(v, str):
                s = v.strip().lower()
                for c in (s, f"user_{s}", s[5:] if s.startswith("user_") else ""):
                    if c in vu:
                        return vu[c]
    return str(st.session_state.get("user_id") or st.session_state.get("user") or "").strip()

def dd_factor(u):
    if not st.session_state.get("anti_drawdown", u.get("anti_drawdown", False)):
        return 1.0
    losses = 0
    for p in reversed(u.get("paris") or []):
        if not isinstance(p, dict):
            continue
        s = str(p.get("Statut", ""))
        if "❌" in s or "Perdu" in s:
            losses += 1
        elif "✅" in s or "Gagné" in s:
            break
    return 0.5 if losses >= 3 else 1.0

def del_panier_item(uid: str, idx: int, m_name: str, prono: str, fr: bool):
    db = load_db()
    if not isinstance(db, dict):
        return
    t_uid = uid if uid in db else get_uid(db)
    plist = (db.get(t_uid) or {}).get("paris")
    if not isinstance(plist, list):
        return
    if 0 <= idx < len(plist) and isinstance(plist[idx], dict) and plist[idx].get("Match") == m_name:
        plist.pop(idx)
    else:
        for i, p in enumerate(plist):
            if is_p(p) and p.get("Match") == m_name and (p.get("Pronostic") or "") == prono:
                plist.pop(i)
                break
        else:
            return
    db[t_uid]["paris"] = plist
    save_db(db)
    st.session_state["flash_msg"] = f"🗑️ Retiré : {m_name}" if fr else f"🗑️ Removed: {m_name}"

def clear_all_panier(uid: str, fr: bool):
    db = load_db()
    if not isinstance(db, dict):
        return
    t_uid = uid if uid in db else get_uid(db)
    if isinstance(db.get(t_uid), dict):
        db[t_uid]["paris"] = [p for p in (db[t_uid].get("paris") or []) if not is_p(p)]
        save_db(db)
        st.session_state["flash_msg"] = "🧹 Panier vidé !" if fr else "🧹 Bet slip cleared!"

def render_panier_actions(*args):
    pass
    

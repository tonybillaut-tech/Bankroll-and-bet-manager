import streamlit as st
from database import load_db, save_db

PANIER_TAGS = ("🛒", "Panier")
BROUILLON_TAGS = ("📝", "Brouillon")


def is_p(p):
    return isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in PANIER_TAGS)


def is_brouillon(p):
    return isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in BROUILLON_TAGS)


def get_uid(db):
    if not isinstance(db, dict):
        return ""
    raw = str(st.session_state.get("user") or st.session_state.get("user_id") or "").strip()
    if raw in db:
        return raw
    low = raw.lower()
    for k in db:
        if k != "_v4_meta" and k.lower().strip() in (low, f"user_{low}", low.removeprefix("user_")):
            return k
    return raw


def dd_factor(u):
    if not st.session_state.get("anti_drawdown", u.get("anti_drawdown", False)):
        return 1.0
    losses = 0
    for p in reversed(u.get("paris") or []):
        if isinstance(p, dict):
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

    m_target = m_name.strip()
    p_target = prono.strip()

    if (
        0 <= idx < len(plist)
        and isinstance(plist[idx], dict)
        and is_p(plist[idx])
        and str(plist[idx].get("Match", "")).strip() == m_target
        and str(plist[idx].get("Pronostic", "")).strip() == p_target
    ):
        plist.pop(idx)
    else:
        for i, p in enumerate(plist):
            if (
                is_p(p)
                and str(p.get("Match", "")).strip() == m_target
                and str(p.get("Pronostic", "")).strip() == p_target
            ):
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
    

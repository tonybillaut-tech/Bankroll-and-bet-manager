import re
import streamlit as st
from database import load_db, save_db
from i18n import get_lang

def resolve_uid(fresh: dict, fallback: str = "") -> str:
    if fallback and fallback in fresh and fallback != "_v4_meta":
        return fallback
    vu = {k.lower(): k for k in fresh if k != "_v4_meta"}
    for val in st.session_state.values():
        if isinstance(val, str):
            s = val.strip().lower()
            if s in vu:
                return vu[s]
            if f"user_{s}" in vu:
                return vu[f"user_{s}"]
    if len(vu) == 1:
        return next(iter(vu.values()))
    return fallback

def _norm_match(m: str) -> str:
    return re.sub(r"\s*\([^)]*\)\s*$", "", str(m or "")).strip().lower()

def sync_clv_on_plist(plist: list, entry: dict) -> bool:
    m_new = _norm_match(entry.get("Match", ""))
    pr_new = str(entry.get("Pronostic", "")).strip().lower()
    c_new = float(entry.get("Cote") or 0.0)
    if not m_new or not pr_new or c_new <= 1.0:
        return False

    updated = False
    for p in plist:
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        if any(k in st_p for k in ("✅", "❌", "Gagné", "Perdu", "Remboursé", "Annulé")):
            continue
        if _norm_match(p.get("Match", "")) == m_new and str(p.get("Pronostic", "")).strip().lower() == pr_new:
            c_taken = float(p.get("Cote_init") or p.get("Cote") or c_new)
            p["Cote_init"] = round(c_taken, 2)
            p["Cote_close"] = round(c_new, 2)
            p["clv_percent"] = round(((c_taken / c_new) - 1.0) * 100.0, 2)
            if "Panier" in st_p or "🛒" in st_p:
                p["Cote"] = round(c_new, 2)
                for k in ("Cotes3", "Proba", "Edge", "HorsCadre", "CupCfg"):
                    if k in entry:
                        p[k] = entry[k]
                if float(entry.get("Mise (€)") or 0) > 0:
                    p["Mise (€)"] = entry["Mise (€)"]
                if entry.get("Statut") == "⏳ En cours":
                    p["Statut"] = "⏳ En cours"
            updated = True
    return updated

def do_add_bet(db, user, u, entry, msg, stake_key: str = ""):
    fr = (get_lang() == "fr")
    entry = dict(entry)
    if stake_key and stake_key in st.session_state:
        try:
            live_m = round(float(st.session_state[stake_key]), 2)
            if live_m > 0:
                entry["Mise (€)"] = live_m
        except Exception:
            pass
    c_val = round(float(entry.get("Cote") or 0.0), 2)
    if c_val > 1.0:
        entry.setdefault("Cote_init", c_val)
        entry["Cote_close"] = c_val
        entry["clv_percent"] = round(((float(entry["Cote_init"]) / c_val) - 1.0) * 100.0, 2)

    fresh = load_db()
    if not isinstance(fresh, dict) or not fresh:
        fresh = db if isinstance(db, dict) else {}

    uid = resolve_uid(fresh, user)
    if not uid:
        for k in ("user_id", "user", "username", "pseudo", "login", "current_user"):
            val = st.session_state.get(k)
            if isinstance(val, str) and val.strip():
                uid = val.strip()
                break

    if not uid:
        st.session_state["flash_msg"] = "⚠️ Utilisateur non identifié : impossible d'enregistrer le pari."
        return

    target = fresh[uid] if (uid and isinstance(fresh.get(uid), dict)) else (u if isinstance(u, dict) else {})
    plist = target.setdefault("paris", [])

    if sync_clv_on_plist(plist, entry):
        c_init_ref = next((p["Cote_init"] for p in plist if _norm_match(p.get("Match", "")) == _norm_match(entry.get("Match", "")) and str(p.get("Pronostic", "")).strip().lower() == str(entry.get("Pronostic", "")).strip().lower()), c_val)
        clv_val = round(((float(c_init_ref) / max(1.01, c_val)) - 1.0) * 100.0, 1)
        msg = (
            f"📈 Évolution de cote mise à jour : {c_init_ref:.2f} → {c_val:.2f} ({clv_val:+.1f}%)"
            if fr else
            f"📈 CLV updated: {c_init_ref:.2f} → {c_val:.2f} ({clv_val:+.1f}%)"
        )
    else:
        plist.append(entry)

    if save_db({uid: target}):
        st.session_state["flash_msg"] = msg
    else:
        db_err = st.session_state.pop("last_db_err", "") or "erreur inconnue"
        st.session_state["flash_msg"] = f"⚠️ Échec sauvegarde ({db_err})"

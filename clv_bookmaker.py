import re
import streamlit as st
from database import load_db, save_db

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

_AUTH_KEYS = ("_studio_ukey", "user", "username", "auth_user", "current_user", "logged_user")
_SETTLED_MARKERS = ("✅", "❌", "Gagné", "Perdu", "Remboursé", "Annulé")

def _resolve_uid(db: dict) -> str:
    vu = {k.lower(): k for k in db if k != "_v4_meta" and isinstance(db.get(k), dict)}
    if not vu:
        return ""
    for k_auth in _AUTH_KEYS:
        val = st.session_state.get(k_auth)
        if isinstance(val, str) and val.strip():
            s = val.strip().lower()
            if s in vu:
                return vu[s]
            if f"user_{s}" in vu:
                return vu[f"user_{s}"]
    return ""

def _synth_close_odd(pr: str, c1: float, cn: float, c2: float) -> float:
    p = pr.strip()
    if "DNB" in p:
        if "(1)" in p or p.startswith("1 "):
            return round(c1 * (cn - 1.0) / cn, 2)
        if "(2)" in p or p.startswith("2 "):
            return round(c2 * (cn - 1.0) / cn, 2)
        return 0.0
    if "1X" in p or "(1N)" in p:
        return round(1.0 / ((1.0 / c1) + (1.0 / cn)), 2)
    if "X2" in p or "(N2)" in p:
        return round(1.0 / ((1.0 / cn) + (1.0 / c2)), 2)
    if "12" in p or "(12)" in p:
        return round(1.0 / ((1.0 / c1) + (1.0 / c2)), 2)
    if "(1)" in p:
        return c1
    if "(N)" in p:
        return cn
    if "(2)" in p:
        return c2
    return 0.0

def auto_update_clv_from_ocr(res_ocr: dict) -> str:
    h_raw = str(res_ocr.get("home_raw") or "").strip()
    a_raw = str(res_ocr.get("away_raw") or "").strip()
    try:
        c1, cn, c2 = float(res_ocr.get("c1") or 0), float(res_ocr.get("cn") or 0), float(res_ocr.get("c2") or 0)
    except (ValueError, TypeError):
        return ""
    if not (h_raw and a_raw and c1 > 1.01 and cn > 1.01 and c2 > 1.01):
        return ""

    db = load_db()
    if not isinstance(db, dict):
        return ""
    uid = _resolve_uid(db)
    if not uid:
        return ""
    plist = db[uid].get("paris")
    if not isinstance(plist, list):
        return ""

    inv_sum = (1.0 / c1) + (1.0 / cn) + (1.0 / c2)
    updates = []
    for p in plist:
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        if any(k in st_p for k in _SETTLED_MARKERS):
            continue
        m_clean = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
        if " vs " not in m_clean:
            continue
        eq_h, eq_a = [x.strip() for x in m_clean.split(" vs ", 1)]
        if not (_best_match(h_raw, [eq_h], 0.68) and _best_match(a_raw, [eq_a], 0.68)):
            continue

        pr = str(p.get("Pronostic", ""))
        c_close = _synth_close_odd(pr, c1, cn, c2)
        if c_close > 1.01:
            c_init = float(p.get("Cote_init") or p.get("Cote") or c_close)
            clv = round(((c_init / c_close) - 1.0) * 100.0, 2)
            c_fair = c_close * inv_sum if 0.98 <= inv_sum <= 1.25 else c_close
            clv_fair = round(((c_init / c_fair) - 1.0) * 100.0, 2)

            p["Cote_init"] = round(c_init, 2)
            p["Cote_close"] = round(c_close, 2)
            p["clv_percent"] = clv
            p["clv_fair_percent"] = clv_fair
            if "Panier" in st_p or "🛒" in st_p:
                p["Cote"] = round(c_close, 2)
                p["Cotes3"] = [round(c1, 2), round(cn, 2), round(c2, 2)]
            updates.append(f"{eq_h} vs {eq_a} ({pr}) : {c_init:.2f} → {c_close:.2f} (CLV {clv:+.1f}%)")

    if updates:
        save_db({uid: db[uid]})
        return " | ".join(updates)
    return ""


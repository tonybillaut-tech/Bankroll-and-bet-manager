import re
import streamlit as st
from database import load_db, save_db

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

def auto_update_clv_from_ocr(res_ocr: dict) -> str:
    h_raw = str(res_ocr.get("home_raw") or "").strip()
    a_raw = str(res_ocr.get("away_raw") or "").strip()
    c1, cn, c2 = float(res_ocr.get("c1") or 0), float(res_ocr.get("cn") or 0), float(res_ocr.get("c2") or 0)
    if not (h_raw and a_raw and c1 > 1.0 and cn > 1.0 and c2 > 1.0):
        return ""
    db = load_db()
    if not isinstance(db, dict):
        return ""
    uid = ""
    vu = {k.lower(): k for k in db if k != "_v4_meta"}
    for val in st.session_state.values():
        if isinstance(val, str):
            s = val.strip().lower()
            if s in vu:
                uid = vu[s]
                break
            if f"user_{s}" in vu:
                uid = vu[f"user_{s}"]
                break
    if not uid or not isinstance(db.get(uid), dict):
        return ""
    plist = db[uid].get("paris")
    if not isinstance(plist, list):
        return ""
    updates = []
    for p in plist:
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        if any(k in st_p for k in ("✅", "❌", "Gagné", "Perdu", "Remboursé", "Annulé")):
            continue
        m_clean = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
        if " vs " not in m_clean:
            continue
        eq_h, eq_a = [x.strip() for x in m_clean.split(" vs ", 1)]
        if not (_best_match(h_raw, [eq_h], 0.58) and _best_match(a_raw, [eq_a], 0.58)):
            continue
        pr = str(p.get("Pronostic", ""))
        c_close = 0.0
        if "DNB" in pr:
            if "(1)" in pr or pr.startswith("1 "):
                c_close = round(c1 * (cn - 1.0) / cn, 2)
            elif "(2)" in pr or pr.startswith("2 "):
                c_close = round(c2 * (cn - 1.0) / cn, 2)
        elif "(1)" in pr:
            c_close = c1
        elif "(N)" in pr:
            c_close = cn
        elif "(2)" in pr:
            c_close = c2
        if c_close > 1.0:
            c_init = float(p.get("Cote_init") or p.get("Cote") or c_close)
            clv = round(((c_init / c_close) - 1.0) * 100.0, 2)
            p["Cote_init"] = round(c_init, 2)
            p["Cote_close"] = round(c_close, 2)
            p["clv_percent"] = clv
            if "Panier" in st_p or "🛒" in st_p:
                p["Cote"] = round(c_close, 2)
                p["Cotes3"] = [c1, cn, c2]
            updates.append(f"{eq_h} vs {eq_a} ({pr}) : {c_init:.2f} → {c_close:.2f} (CLV {clv:+.1f}%)")
    if updates:
        save_db(db)
        return " | ".join(updates)
    return ""

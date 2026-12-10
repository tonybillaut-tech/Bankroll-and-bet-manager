import re
from datetime import datetime
import streamlit as st
from database import save_db
from ana_view import calc_weighted_kelly


def match_key(pb):
    mid = str(pb.get("MatchId") or "").strip()
    if mid:
        return mid
    m = re.sub(r"\s*\([^)]*\)\s*$", "", str(pb.get("Match") or "")).strip().lower()
    ko = str(pb.get("Kickoff") or "").strip()
    return f"{m}|{ko}"


def valid_proba(pb):
    try:
        pr = float(pb.get("Proba"))
    except (TypeError, ValueError):
        return None
    return pr if 0.0 < pr < 100.0 else None


def calc_combo_kelly(sel_cb, c_tot, cap, r_cur, dd_m):
    if cap <= 0 or c_tot <= 1.01:
        return 0.0, 0.0, 0.0
    p_prod = 1.0
    for _, pb, _, _ in sel_cb:
        pr = valid_proba(pb)
        if pr is None:
            return 0.0, 0.0, 0.0
        p_prod *= max(0.01, min(0.99, pr / 100.0))
    c_th = 1.0 / max(0.0001, p_prod)
    edge = ((c_tot / c_th) - 1.0) * 100.0
    if edge < 5.0:
        return 0.0, round(edge, 1), round(min(1.0, c_th / max(1.01, c_tot)) * 100.0, 0)
    mise, mkt_ratio, _ = calc_weighted_kelly(cap, r_cur, dd_m, p_prod * 100.0, c_th, c_tot, edge, False)
    return min(float(cap), mise), round(edge, 1), round(mkt_ratio * 100.0, 0)


def commit_combo(sel_cb, c_calc, c_tot, m_cb, paris, db, uid, u, fr):
    legs = [
        {
            "Match": pb.get("Match", ""),
            "Pronostic": pb.get("Pronostic", ""),
            "Code": str(pb.get("Code") or "").strip(),
            "Moteur": str(pb.get("Moteur") or "").strip(),
            "Proba": valid_proba(pb),
            "Cote": c_cur,
        }
        for _, pb, c_cur, _ in sel_cb
    ]
    codes = sorted({leg["Code"] for leg in legs if leg["Code"]})
    sources = sorted({"humain" if "Humain" in leg["Moteur"] else "ia" for leg in legs})
    if sources == ["humain"]:
        mot = "👤 Humain"
    elif sources == ["ia"]:
        mot = "🎫 Combiné"
    else:
        mot = "🎫 Mix IA+Humain"

    paris.append(
        {
            "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "Code": codes[0] if len(codes) == 1 else ("MIX" if codes else ""),
            "Codes": codes,
            "Sources": sources,
            "Moteur": mot,
            "Match": " + ".join(leg["Match"] for leg in legs),
            "Pronostic": " | ".join(leg["Pronostic"] for leg in legs),
            "Legs": legs,
            "Cote_init": c_calc,
            "Cote": c_tot,
            "Mise (€)": round(float(m_cb), 2),
            "Statut": "⏳ En cours",
        }
    )
    for idx_rm in sorted((idx for idx, _, _, _ in sel_cb), reverse=True):
        if 0 <= idx_rm < len(paris):
            paris.pop(idx_rm)
    u["paris"] = paris
    if uid:
        db[uid] = u
        save_db(db)
    st.session_state["flash_msg"] = (
        f"📥 Combiné validé ({len(legs)}) @ {c_tot:.2f}"
        if fr
        else f"📥 Accumulator placed ({len(legs)}) @ {c_tot:.2f}"
    )
    st.rerun()


def render_panier_combo(*args):
    pass
    

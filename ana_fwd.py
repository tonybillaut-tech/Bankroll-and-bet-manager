from datetime import datetime
from zoneinfo import ZoneInfo
import streamlit as st
from forward_tracker import log_forward_pick
from onglets.panier.calculs import now_paris

def ko_to_utc_and_date(ko_str: str) -> tuple[str, str]:
    s = str(ko_str or "").strip()
    paris_tz = ZoneInfo("Europe/Paris")
    for fmt in ("%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%y %H:%M"):
        try:
            dt_loc = datetime.strptime(s[:16], fmt).replace(tzinfo=paris_tz)
            dt_utc = dt_loc.astimezone(ZoneInfo("UTC"))
            return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), dt_loc.strftime("%Y-%m-%d")
        except Exception:
            continue
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            dt_d = datetime.strptime(s[:10], fmt)
            return "", dt_d.strftime("%Y-%m-%d")
        except Exception:
            continue
    return "", now_paris().strftime("%Y-%m-%d")

def auto_log_forward(db, code_val: str, eq1: str, eq2: str, ko: str, moteur: str, t1: float, tn: float, t2: float, c1: float, cn: float, c2: float, dnb: bool) -> bool:
    code_clean = str(code_val or "").strip().upper()
    if dnb or not code_clean or code_clean in ("CUSTOM", "CUP", "MIX") or not eq1 or not eq2:
        return False
    side, prob_pct, odd_val = max(
        [("H", float(t1), float(c1)), ("D", float(tn), float(cn)), ("A", float(t2), float(c2))],
        key=lambda x: x[1],
    )
    ko_utc, m_date = ko_to_utc_and_date(ko)
    cache_k = f"_fwd_logged_{code_clean}_{m_date}_{eq1}_{eq2}_{moteur}_{side}"
    if st.session_state.get(cache_k):
        return True
    ok, _ = log_forward_pick(
        db=db,
        league_code=code_clean,
        match_date=m_date,
        home=eq1,
        away=eq2,
        engine=str(moteur or "IA"),
        side=side,
        prob_pct=prob_pct,
        odds_taken=odd_val,
        stake=1.0,
        kickoff_utc=ko_utc,
        sync_cloud=True,
    )
    if ok:
        st.session_state[cache_k] = True
    return ok or bool(st.session_state.get(cache_k))

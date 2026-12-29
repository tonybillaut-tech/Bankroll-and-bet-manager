import streamlit as st
from notifier import notify_high_confidence_pick

EDGE_ALERT_THRESHOLD = 8.0

def maybe_notify_sniper_pick(
    ligue: str,
    home: str,
    away: str,
    pronostic: str,
    cote: float,
    edge_pct: float,
    moteur: str,
    threshold: float = EDGE_ALERT_THRESHOLD,
) -> bool:
    """
    Déclenche une alerte Telegram unique sur mobile si l'Edge dépasse le seuil
    et qu'une issue valide (1, N ou 2) est sélectionnée.
    """
    side = str(pronostic or "").strip()
    if side not in ("1", "N", "2") or float(edge_pct or 0.0) < float(threshold):
        return False

    sent_cache = st.session_state.setdefault("_tg_sent_picks", set())
    sig = f"{ligue}|{home}|{away}|{side}|{round(float(cote), 2)}"
    if sig in sent_cache:
        return False

    ok = notify_high_confidence_pick(
        ligue=str(ligue),
        match=f"{home} vs {away}",
        pronostic=side,
        cote=float(cote),
        edge_pct=float(edge_pct),
        moteur=str(moteur),
    )
    if ok:
        sent_cache.add(sig)
    return ok

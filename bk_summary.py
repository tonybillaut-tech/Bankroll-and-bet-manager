import streamlit as st

def count_recent_losses(paris: list) -> int:
    streak = 0
    for p in reversed(paris or []):
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        if "❌" in st_p or "Perdu" in st_p:
            streak += 1
        elif "✅" in st_p or "Gagné" in st_p:
            break
    return streak

def render_clv_summary(paris: list, fr: bool = True, min_bets: int = 20):
    clvs, pin_clvs, steam_cnt = [], [], 0

    for p in paris:
        if not isinstance(p, dict):
            continue
        if p.get("steam_move_alert"):
            steam_cnt += 1
        raw_pin = p.get("pinnacle_clv_percent")
        if raw_pin not in (None, ""):
            try:
                pin_clvs.append(float(raw_pin))
            except (TypeError, ValueError):
                pass

        raw_clv = p.get("clv_percent")
        if raw_clv not in (None, ""):
            try:
                clvs.append(float(raw_clv))
                continue
            except (TypeError, ValueError):
                pass
        c_prise = float(p.get("Cote_init") or p.get("Cote") or 0.0)
        c_clot = float(p.get("Cote_close") or p.get("Cote_cloture") or p.get("CLV_close") or 0.0)
        if c_prise > 1.0 and c_clot > 1.0:
            clvs.append(((c_prise / c_clot) - 1.0) * 100.0)

    n = len(clvs)
    if n == 0 and not pin_clvs and steam_cnt == 0:
        return

    pin_extra = ""
    if pin_clvs:
        avg_pin = sum(pin_clvs) / len(pin_clvs)
        pin_extra += f" • CLV Pin : **{avg_pin:+.1f}%** ({len(pin_clvs)}p)"
    if steam_cnt > 0:
        pin_extra += f" • ⚡ **{steam_cnt}**"

    beaten = sum(1 for x in clvs if x > 0)
    if n < min_bets:
        base_txt = (
            f"📉 Cote de clôture battue : **{beaten}/{n}** (bilan complet dès {min_bets} paris)"
            if fr else
            f"📉 Closing odds beaten: **{beaten}/{n}** (full view at {min_bets} bets)"
        ) if n > 0 else ("📉 Signaux marché Pinnacle" if fr else "📉 Pinnacle market signals")
        st.caption(f"{base_txt}{pin_extra}")
        return

    avg_clv = sum(clvs) / n
    with st.expander(f"📉 {'Bilan marché' if fr else 'Market check'} • {beaten}/{n}{pin_extra}", expanded=False):
        cols = st.columns(2 if pin_clvs else 1)
        cols[0].metric("Écart moyen à la clôture (Book)" if fr else "Avg closing edge (Book)", f"{avg_clv:+.1f} %")
        if pin_clvs:
            cols[1].metric("CLV Pinnacle moyen (Fair)" if fr else "Avg Pinnacle CLV (Fair)", f"{(sum(pin_clvs) / len(pin_clvs)):+.1f} %")
        st.caption(
            "Mesure si la cote a baissé après ta prise face au marché mondial (Pinnacle). Utile sur la durée, pas sur un match."
            if fr else
            "Tracks whether odds dropped after your entry against the global market (Pinnacle). Useful over volume, not one match."
        )

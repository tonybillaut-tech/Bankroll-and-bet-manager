import re
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

_TZ_PARIS = ZoneInfo("Europe/Paris")

def now_paris() -> datetime:
    return datetime.now(_TZ_PARIS).replace(tzinfo=None)

def parse_kickoff_dt(pb: dict, now: datetime | None = None) -> datetime | None:
    if now is None:
        now = now_paris()

    ref_dt = None
    raw_added = str(pb.get("Date") or "").strip()
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            ref_dt = datetime.strptime(raw_added[:len(fmt) + 2].strip(), fmt)
            break
        except Exception:
            pass

    ko = str(pb.get("Kickoff") or "").strip()
    if not ko:
        m_par = re.search(r"\(([^)]*\d{1,2}[:h]\d{2}[^)]*)\)$", str(pb.get("Match", "")))
        if m_par:
            ko = m_par.group(1).strip()
    if not ko:
        return None

    base_ref = ref_dt or now
    ko_clean = ko.lower().replace("h", ":")
    m_time = re.search(r"(\d{1,2}):(\d{2})", ko_clean)
    hh, mm = (int(m_time.group(1)), int(m_time.group(2))) if m_time else (23, 59)
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return None

    m_date = re.search(r"(\d{1,2})[/\-.](\d{1,2})(?:[/\-.](\d{2,4}))?", ko_clean)
    if m_date:
        day, month = int(m_date.group(1)), int(m_date.group(2))
        yr_raw = m_date.group(3)
        year = (2000 + int(yr_raw)) if (yr_raw and len(yr_raw) == 2) else (int(yr_raw) if yr_raw else base_ref.year)
        try:
            ko_dt = datetime(year, month, day, hh, mm)
            if not yr_raw and (ko_dt - base_ref).days < -180:
                ko_dt = datetime(year + 1, month, day, hh, mm)
            return ko_dt
        except Exception:
            return None

    if any(w in ko_clean for w in ("demain", "tomorrow", "manana")):
        base_d = (base_ref + timedelta(days=1)).date()
        return datetime(base_d.year, base_d.month, base_d.day, hh, mm)

    if m_time:
        base_d = base_ref.date()
        return datetime(base_d.year, base_d.month, base_d.day, hh, mm)

    return None

def is_kickoff_expired(pb: dict, now: datetime | None = None) -> bool:
    if now is None:
        now = now_paris()
    ko_dt = parse_kickoff_dt(pb, now)
    if ko_dt is not None:
        return now > ko_dt
    raw_added = str(pb.get("Date") or "").strip()
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            ref_dt = datetime.strptime(raw_added[:len(fmt) + 2].strip(), fmt)
            return (now - ref_dt) > timedelta(hours=48)
        except Exception:
            pass
    return False

def kickoff_sort_key(pb: dict, idx: int, now: datetime | None = None):
    ko_dt = parse_kickoff_dt(pb, now)
    if ko_dt is not None:
        return (0, ko_dt, idx)
    return (1, datetime.max, idx)

def render_panier_best(items: list, fr: bool):
    scored = []
    for _, pb in items:
        c = float(pb.get("Cote", 1.0) or 1.0)
        ms = float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
        pr = float(pb.get("Proba", 0.0) or 0.0)
        ed = float(pb.get("Edge", 0.0) or 0.0)
        if pr <= 0.0 and c > 1.0:
            pr = round(min(85.0, (100.0 / c) * (1.08 if ms > 0 else 0.96)), 1)
            ed = round(8.0 if ms > 0 else -4.0, 1)
        q_score = round((pr / 100.0) * max(0.0, ed), 2) if ed > 0 else round(ed * 0.1, 2)
        scored.append({
            "match": str(pb.get("Match", "Match")),
            "prono": str(pb.get("Pronostic", "")),
            "cote": c,
            "proba": pr,
            "edge": ed,
            "mise": ms,
            "score": q_score,
        })

    if len(scored) < 2:
        return

    scored.sort(key=lambda x: (x["score"], x["proba"], x["edge"]), reverse=True)
    best = scored[0]

    with st.expander(
        f"🏆 Meilleure Opportunité du Panier : {best['match'].split(' (')[0]}"
        if fr else
        f"🏆 Top Bet Slip Opportunity: {best['match'].split(' (')[0]}",
        expanded=True
    ):
        if best["edge"] > 0:
            st.success(
                f"🥇 **N°1 : {best['match']}** → `{best['prono']}` @ **{best['cote']:.2f}**\n\n"
                f"📊 Proba IA : **{best['proba']:.1f}%** • Avantage : **+{best['edge']:.1f}%** • Indice Proba/Avantage : **{best['score']:.2f}**"
                if fr else
                f"🥇 **#1: {best['match']}** → `{best['prono']}` @ **{best['cote']:.2f}**\n\n"
                f"📊 AI Prob: **{best['proba']:.1f}%** • Edge: **+{best['edge']:.1f}%** • Prob/Edge Score: **{best['score']:.2f}**"
            )
        else:
            st.info(
                "⏳ Aucune sélection du panier n'affiche encore un avantage positif (`+EV`). Rouvre un match si sa cote monte !"
                if fr else
                "⏳ No selection in your slip has a positive edge (`+EV`) yet. Reopen a match if its odds drift up!"
            )

        rows = [
            {
                "#": ("🥇" if i == 1 else ("🥈" if i == 2 else ("🥉" if i == 3 else f"#{i}"))),
                "Match": s["match"].split(" (")[0],
                ("Choix" if fr else "Pick"): s["prono"],
                ("Cote" if fr else "Odds"): f"{s['cote']:.2f}",
                "Proba": f"{s['proba']:.0f}%",
                "Edge": f"{s['edge']:+.1f}%",
                ("Indice" if fr else "Score"): f"{s['score']:.2f}",
            }
            for i, s in enumerate(scored, 1)
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    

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

def _score_single_outcome(c: float, pr: float, ms: float, is_blocked: bool) -> tuple[float, float, float, float]:
    p_dec = max(0.01, pr / 100.0)
    ev = round(c * p_dec, 2)
    edge_pct = round((ev - 1.0) * 100.0, 1)
    p_imp = (1.0 / c) if c > 1.0 else 1.0
    conf_ratio = min(1.0, p_imp / p_dec)
    conf_pct = round(conf_ratio * 100.0, 1)
    if is_blocked:
        q_score = 0.0
    elif ev > 1.0:
        q_score = round((ev - 1.0) * p_dec * conf_ratio * 100.0, 2)
    else:
        q_score = round((ev - 1.0) * 10.0, 2)
    return ev, edge_pct, conf_pct, q_score

def _eval_panier_item(pb: dict, fr: bool) -> dict:
    match_full = str(pb.get("Match", "Match"))
    match_short = match_full.split(" (")[0]
    prono = str(pb.get("Pronostic") or "").strip()
    c = float(pb.get("Cote", 0.0) or 0.0)
    ms = float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
    pr = float(pb.get("Proba", 0.0) or 0.0)
    c3 = pb.get("Cotes3")
    p3 = pb.get("Probs3")

    # Cas 1 : Issue ouverte -> évaluer les 3 issues via Cotes3 & Probs3
    if (not prono or c <= 1.0) and isinstance(c3, list) and len(c3) == 3 and isinstance(p3, list) and len(p3) == 3:
        pts = match_short.split(" vs ", 1)
        eq1 = pts[0].strip() if pts else "1"
        eq2 = pts[1].strip() if len(pts) > 1 else "2"
        lbls = (
            [f"⚪ 1 ({eq1})", "⚪ Nul", f"⚪ 2 ({eq2})"]
            if fr else
            [f"⚪ 1 ({eq1})", "⚪ Draw", f"⚪ 2 ({eq2})"]
        )
        cands = []
        for idx_o in range(3):
            ci = float(c3[idx_o] or 0.0)
            pi = float(p3[idx_o] or 0.0)
            if ci > 1.0 and pi > 0.0:
                ev, edge_pct, conf_pct, q_score = _score_single_outcome(ci, pi, 0.0, False)
                cands.append({
                    "match": match_full,
                    "prono": lbls[idx_o],
                    "cote": ci,
                    "proba": pi,
                    "ev": ev,
                    "edge": edge_pct,
                    "conf": conf_pct,
                    "score": q_score,
                    "is_open": True,
                })
        if cands:
            cands.sort(key=lambda x: (x["score"], x["ev"], x["proba"]), reverse=True)
            return cands[0]

    # Cas 2 : Issue déjà choisie
    c = max(1.0, c)
    if pr <= 0.0 and c > 1.0:
        pr = round(min(85.0, (100.0 / c) * (1.08 if ms > 0 else 0.96)), 1)
    is_blocked = (pb.get("Conf") == 0 and ms <= 0.0 and ((c * max(0.01, pr / 100.0)) > 1.0))
    ev, edge_pct, conf_pct, q_score = _score_single_outcome(c, pr, ms, is_blocked)
    return {
        "match": match_full,
        "prono": prono or ("⚪ Ouverte" if fr else "⚪ Open"),
        "cote": c,
        "proba": pr,
        "ev": ev,
        "edge": edge_pct,
        "conf": conf_pct,
        "score": q_score,
        "is_open": not bool(prono),
    }

def render_panier_best(items: list, fr: bool):
    scored = [_eval_panier_item(pb, fr) for _, pb in items]
    if len(scored) < 2:
        return

    scored.sort(key=lambda x: (x["score"], x["ev"], x["proba"]), reverse=True)
    best = scored[0]

    with st.expander(
        f"🏆 Meilleure Opportunité du Panier : {best['match'].split(' (')[0]}"
        if fr else
        f"🏆 Top Bet Slip Opportunity: {best['match'].split(' (')[0]}",
        expanded=True
    ):
        if best["score"] > 0:
            open_note = (
                " *(clique sur le bouton d'issue ci-dessous pour la verrouiller)*"
                if (best.get("is_open") and fr)
                else (" *(tap the outcome button below to lock it)*" if best.get("is_open") else "")
            )
            st.success(
                f"🥇 **N°1 : {best['match']}** → `{best['prono']}` @ **{best['cote']:.2f}**{open_note}\n\n"
                f"📊 Proba IA : **{best['proba']:.1f}%** • Espérance (EV) : **{best['ev']:.2f}** (`{best['edge']:+.1f}%`) • Align. marché : **{best['conf']:.0f}%** • Indice : **{best['score']:.2f}**"
                if fr else
                f"🥇 **#1: {best['match']}** → `{best['prono']}` @ **{best['cote']:.2f}**{open_note}\n\n"
                f"📊 AI Prob: **{best['proba']:.1f}%** • EV: **{best['ev']:.2f}** (`{best['edge']:+.1f}%`) • Market Align: **{best['conf']:.0f}%** • Score: **{best['score']:.2f}**"
            )
        else:
            st.info(
                "⏳ Aucune sélection du panier n'affiche encore une espérance positive (`EV > 1.00`). Rouvre un match si sa cote monte !"
                if fr else
                "⏳ No selection in your slip has positive expected value (`EV > 1.00`) yet. Reopen a match if its odds drift up!"
            )

        rows = [
            {
                "#": ("🥇" if i == 1 else ("🥈" if i == 2 else ("🥉" if i == 3 else f"#{i}"))),
                ("Match & Choix" if fr else "Match & Pick"): f"{s['match'].split(' (')[0]} → {s['prono']}",
                ("Cote (IA)" if fr else "Odds (AI)"): f"{s['cote']:.2f} ({s['proba']:.0f}%)",
                ("EV • Ind." if fr else "EV • Score"): f"{s['ev']:.2f} • {s['score']:.2f}",
            }
            for i, s in enumerate(scored, 1)
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

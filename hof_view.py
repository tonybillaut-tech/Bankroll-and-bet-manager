import re
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from stats_perso import _source_kind

try:
    from onglets.panier_clean import now_paris
except ImportError:
    from panier_clean import now_paris

_HOF_CSS = """
<style>
.ss-hof-wrap { overflow-x: auto; margin: 8px 0 6px 0; border-radius: 10px; border: 1px solid rgba(148,163,184,0.18); background: rgba(15,23,42,0.45); }
.ss-hof-wrap table { width: 100%; border-collapse: collapse; font-size: 13px; color: #e2e8f0; }
.ss-hof-wrap th { background: rgba(30,41,59,0.85); color: #94a3b8; font-weight: 600; text-align: left; padding: 8px 10px; border-bottom: 1px solid rgba(148,163,184,0.2); white-space: nowrap; }
.ss-hof-wrap td { padding: 7px 10px; border-bottom: 1px solid rgba(148,163,184,0.1); white-space: nowrap; }
.ss-hof-wrap tr:last-child td { border-bottom: none; }
</style>
"""

def _clean_uid(u: str) -> str:
    return re.sub(r"^user_", "", str(u or "").strip(), flags=re.I)

def _parse_dt(raw_d):
    s = str(raw_d or "").strip().replace("T", " ")
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:len(fmt) + 2].strip(), fmt)
        except Exception:
            pass
    return None

def render_hall_of_fame(fresh_db: dict, current_uid: str, fr: bool):
    st.markdown(_HOF_CSS, unsafe_allow_html=True)
    now = now_paris().replace(tzinfo=None)
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    sunday = monday + timedelta(days=6, hours=23, minutes=59, seconds=59)
    period_str = f"{monday.strftime('%d/%m')} → {sunday.strftime('%d/%m')}"
    me_clean = _clean_uid(current_uid).lower()
    qualified, qualifying = [], []

    for uname, udata in (fresh_db or {}).items():
        if uname == "_v4_meta" or not isinstance(udata, dict):
            continue
        disp_name = _clean_uid(uname)
        plist = udata.get("paris") if isinstance(udata.get("paris"), list) else []
        wb = [
            p for p in plist
            if isinstance(p, dict)
            and not bool(p.get("HorsCadre"))
            and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))
            and (dt := _parse_dt(p.get("Date"))) and monday <= dt <= sunday
        ]
        if not wb:
            continue
        wins = sum(1 for p in wb if "✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", "")))
        losses = len(wb) - wins
        staked = sum(float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in wb)
        profit = sum(
            (float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) * (float(p.get("Cote", 1.0) or 1.0) - 1.0))
            if ("✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", "")))
            else -float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
            for p in wb
        )
        roi = round((profit / staked * 100.0), 1) if staked > 0 else 0.0
        kinds = {_source_kind(p) for p in wb}
        if kinds == {"humain"}:
            style = "👤 Humain" if fr else "👤 Manual"
        elif kinds == {"ia"}:
            style = "🤖 IA" if fr else "🤖 AI"
        else:
            style = "⚡ Mixte" if fr else "⚡ Mixed"
        entry = {"user": disp_name, "roi": roi, "wins": wins, "losses": losses, "total": len(wb), "style": style}
        (qualified if len(wb) >= 3 else qualifying).append(entry)

    qualified.sort(key=lambda x: (x["roi"], x["wins"], x["total"]), reverse=True)
    qualifying.sort(key=lambda x: (x["total"], x["roi"]), reverse=True)

    with st.container(border=True):
        st.markdown(f"### 🏆 Classement Hebdo ({period_str})" if fr else f"### 🏆 Weekly Hall of Fame ({period_str})")
        st.caption(
            "Classement de la semaine (Lundi → Dimanche) au **rendement %** • **3 paris terminés min.** (hors cadre exclu)."
            if fr else
            "Weekly leaderboard (Monday → Sunday) ranked by **ROI %** • **Min. 3 settled bets** (excl. out-of-framework)."
        )
        if not qualified and not qualifying:
            st.info(
                "🏟️ **Aucun pari terminé cette semaine.** Valide au moins **3 paris** pour entrer au classement !"
                if fr else
                "🏟️ **No settled bets this week yet.** Settle at least **3 bets** to enter the leaderboard!"
            )
            return

        if qualified:
            medals = ["🥇", "🥈", "🥉"]
            for idx_p, (col_p, pl) in enumerate(zip(st.columns(min(3, len(qualified))), qualified[:3])):
                me_tag = " ⭐" if (me_clean and pl["user"].lower() == me_clean) else ""
                col_p.metric(f"{medals[idx_p]} {pl['user']}{me_tag}", f"{pl['roi']:+.1f}%", f"{pl['wins']}{'G' if fr else 'W'}/{pl['losses']}{'P' if fr else 'L'} ({pl['style']})")
            rows_h = [
                {
                    ("Rang" if fr else "Rank"): (medals[r - 1] if r <= 3 else f"#{r}"),
                    ("Joueur" if fr else "Player"): f"{pl['user']}{(' (Toi)' if fr else ' (You)') if (me_clean and pl['user'].lower() == me_clean) else ''}",
                    ("Rend. %" if fr else "ROI"): f"{pl['roi']:+.1f}%",
                    ("Bilan" if fr else "Record"): f"{pl['wins']}{'G' if fr else 'W'}-{pl['losses']}{'P' if fr else 'L'}",
                    "Style": pl["style"],
                }
                for r, pl in enumerate(qualified, 1)
            ]
            html_tbl = pd.DataFrame(rows_h).to_html(index=False, border=0)
            st.markdown(f'<div class="ss-hof-wrap">{html_tbl}</div>', unsafe_allow_html=True)
        else:
            st.caption("⏳ Aucun joueur n'a encore atteint **3 paris terminés** cette semaine." if fr else "⏳ No player has reached **3 settled bets** this week yet.")

        if qualifying:
            q_str = ", ".join(f"**{q['user']}** ({q['total']}/3)" for q in qualifying)
            st.caption(f"🏃 **En qualification (1–2/3) :** {q_str}" if fr else f"🏃 **Qualifying (1–2/3):** {q_str}")

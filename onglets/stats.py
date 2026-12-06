import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from database import load_db
from moteur import CHAMPIONNATS
from i18n import get_lang

_CODE_TO_LIGUE = {str(next(iter(v))): str(k) for k, v in CHAMPIONNATS.items() if v}

def _get_uid(db):
    if isinstance(db, dict):
        v_users = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in v_users:
                return v_users[v.strip().lower()]
    return st.session_state.get("user_id", "")

def _is_human(p: dict) -> bool:
    m = str(p.get("Moteur") or p.get("Algo") or "")
    return ("Humain" in m) or ("Manuel" in m)

def _parse_bet_date(raw_d) -> datetime | None:
    s = str(raw_d or "").strip()
    if not s: return None
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:len(fmt) + 2].strip(), fmt)
        except Exception:
            pass
    try:
        return datetime.strptime(s.split()[0], "%d/%m/%Y")
    except Exception:
        return None

def _render_hall_of_fame(fresh_db: dict, current_uid: str, fr: bool):
    now = datetime.now()
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    sunday = monday + timedelta(days=6, hours=23, minutes=59, seconds=59)
    period_str = f"{monday.strftime('%d/%m')} → {sunday.strftime('%d/%m')}"

    qualified = []
    qualifying = []

    if isinstance(fresh_db, dict):
        for uname, udata in fresh_db.items():
            if uname == "_v4_meta" or not isinstance(udata, dict):
                continue
            plist = udata.get("paris") if isinstance(udata.get("paris"), list) else []
            w_bets = []
            for p in plist:
                if not isinstance(p, dict): continue
                st_p = str(p.get("Statut", ""))
                if not any(k in st_p for k in ("✅", "Gagné", "❌", "Perdu")):
                    continue
                dt_p = _parse_bet_date(p.get("Date"))
                if dt_p and monday <= dt_p <= sunday:
                    w_bets.append(p)

            if not w_bets:
                continue

            wins = sum(1 for p in w_bets if "✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", "")))
            losses = len(w_bets) - wins
            staked = sum(float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in w_bets)
            profit = sum(
                (float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) * (float(p.get("Cote", 1.0) or 1.0) - 1.0))
                if ("✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", "")))
                else -float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
                for p in w_bets
            )
            roi = round((profit / staked * 100.0), 1) if staked > 0 else 0.0
            n_hu = sum(1 for p in w_bets if _is_human(p))
            style = ("👤 Humain" if fr else "👤 Manual") if n_hu == len(w_bets) else (("🤖 IA" if fr else "🤖 AI") if n_hu == 0 else ("⚡ Mixte" if fr else "⚡ Mixed"))

            entry = {
                "user": uname,
                "roi": roi,
                "wins": wins,
                "losses": losses,
                "total": len(w_bets),
                "style": style,
            }
            if len(w_bets) >= 3:
                qualified.append(entry)
            else:
                qualifying.append(entry)

    qualified.sort(key=lambda x: (x["roi"], x["wins"], x["total"]), reverse=True)
    qualifying.sort(key=lambda x: (x["total"], x["roi"]), reverse=True)

    with st.container(border=True):
        st.markdown(
            f"### 🏆 Hall of Fame Hebdo ({period_str})"
            if fr else
            f"### 🏆 Weekly Hall of Fame ({period_str})"
        )
        st.caption(
            "Classement de la semaine (Lundi → Dimanche) au **ROI %** • **3 paris terminés minimum** (IA + Humain)."
            if fr else
            "Weekly leaderboard (Monday → Sunday) ranked by **ROI %** • **Minimum 3 settled bets** (AI + Manual)."
        )

        if not qualified and not qualifying:
            st.info(
                "🏟️ **Aucun pari terminé cette semaine.** Valide au moins **3 paris** dans `⚽ Analyse` puis règle leur résultat dans `📜 Bankroll` pour entrer au classement !"
                if fr else
                "🏟️ **No settled bets this week yet.** Place and settle at least **3 bets** to enter the weekly leaderboard!"
            )
            return

        if qualified:
            medals = ["🥇", "🥈", "🥉"]
            cols_p = st.columns(min(3, len(qualified)))
            for idx_p, (col_p, pl) in enumerate(zip(cols_p, qualified[:3])):
                me_tag = " ⭐" if pl["user"].lower() == current_uid.lower() else ""
                col_p.metric(
                    f"{medals[idx_p]} {pl['user']}{me_tag}",
                    f"{pl['roi']:+.1f}% ROI",
                    f"{pl['wins']}{'G' if fr else 'W'} / {pl['losses']}{'P' if fr else 'L'} ({pl['style']})"
                )

            rows_hof = []
            for rank, pl in enumerate(qualified, start=1):
                rk_icon = medals[rank - 1] if rank <= 3 else f"#{rank}"
                me_suffix = (" (Toi)" if fr else " (You)") if pl["user"].lower() == current_uid.lower() else ""
                rows_hof.append({
                    ("Rang" if fr else "Rank"): rk_icon,
                    ("Joueur" if fr else "Player"): f"{pl['user']}{me_suffix}",
                    "ROI": f"{pl['roi']:+.1f}%",
                    ("Bilan" if fr else "Record"): f"{pl['wins']}{'G' if fr else 'W'} - {pl['losses']}{'P' if fr else 'L'}",
                    ("Style" if fr else "Style"): pl["style"],
                })
            st.dataframe(pd.DataFrame(rows_hof), use_container_width=True, hide_index=True)
        else:
            st.caption(
                "⏳ Aucun joueur n'a encore atteint les **3 paris terminés** cette semaine pour débloquer le podium officiel."
                if fr else
                "⏳ No player has reached **3 settled bets** this week yet to unlock the official podium."
            )

        if qualifying:
            q_list = ", ".join(f"**{q['user']}** ({q['total']}/3)" for q in qualifying)
            st.caption(
                f"🏃 **En qualification (1–2/3 paris) :** {q_list}"
                if fr else
                f"🏃 **Qualifying (1–2/3 bets):** {q_list}"
            )

def _render_duel_10(paris_hu: list, paris_ia: list, fr: bool):
    done_h = [p for p in paris_hu if any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))][-10:]
    done_ia = [p for p in paris_ia if any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))][-10:]
    with st.container(border=True):
        st.markdown("### 🥊 Défi 10 Derniers Matchs : Homme vs Machine" if fr else "### 🥊 Last 10 Matches Challenge: Human vs Machine")
        st.caption(
            "Comparaison automatique sur les **10 derniers paris terminés** de chaque camp (1 pt par victoire, départage au ROI)."
            if fr else
            "Automatic comparison over the **last 10 settled bets** of each side (1 pt per win, ROI tie-breaker)."
        )
        if not done_h and not done_ia:
            st.info(
                "Valide quelques paris **`👤 Humain`** et **`🤖 IA`** pour lancer le duel automatique sur 10 matchs !"
                if fr else
                "Settle a few **`👤 Manual`** and **`🤖 AI`** bets to start the automatic 10-match duel!"
            )
            return

        def _calc_10(lst):
            pts = sum(1 for p in lst if "✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", "")))
            mis = sum(float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in lst)
            prof = sum((float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) * (float(p.get("Cote", 1.0) or 1.0) - 1.0)) if ("✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", ""))) else -float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in lst)
            roi = (prof / mis * 100.0) if mis > 0 else 0.0
            return pts, round(prof, 2), round(roi, 1), len(lst)

        ph, prh, roih, nh = _calc_10(done_h)
        pia, pria, roiia, nia = _calc_10(done_ia)
        d1, d2 = st.columns(2)
        d1.metric(f"👤 {'Toi' if fr else 'You'} ({nh}/10)", f"{ph} pt(s)", f"{roih:+.1f}% ({prh:+.2f} €)")
        d2.metric(f"🤖 Machine ({nia}/10)", f"{pia} pt(s)", f"{roiia:+.1f}% ({pria:+.2f} €)")

        if nh == 0 or nia == 0:
            st.caption(
                f"⏳ En attente de paris terminés des deux côtés pour proclamer le vainqueur *(Toi : {nh}/10 • IA : {nia}/10)*."
                if fr else
                f"⏳ Waiting for settled bets on both sides to declare a winner *(You: {nh}/10 • AI: {nia}/10)*."
            )
        elif (ph, roih) > (pia, roiia):
            st.success(f"🏆 **{'L\'Homme mène' if fr else 'Human leads'} ({ph} - {pia})** • ROI **{roih:+.1f}%** vs **{roiia:+.1f}%** !")
        elif (pia, roiia) > (ph, roih):
            st.warning(f"🤖 **{'La Machine mène' if fr else 'Machine leads'} ({pia} - {ph})** • ROI **{roiia:+.1f}%** vs **{roih:+.1f}%** !")
        else:
            st.info(f"🤝 **{'Égalité parfaite' if fr else 'Exact tie'} ({ph} - {pia})** !")

def _render_block(title: str, plist: list, cap_dep: float, show_motors: bool, fr: bool):
    st.markdown(f"### {title}")
    if not plist:
        st.caption("Aucun pari enregistré dans cette catégorie pour le moment." if fr else "No bets recorded in this category yet.")
        return

    gagnes = perdus = remb = encours = 0
    mise_totale = profit_net = meilleur_gain = 0.0
    cotes_gagnantes = []
    serie_cur = serie_max = 0
    

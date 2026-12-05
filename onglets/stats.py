import streamlit as st
import pandas as pd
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
    courbe, cap_run = [cap_dep], cap_dep
    par_ligue, par_moteur = {}, {}
    cup_lbl = "🏆 Coupe" if fr else "🏆 Cup"

    for p in plist:
        if not isinstance(p, dict): continue
        st_p = str(p.get("Statut", ""))
        mise = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
        cote = float(p.get("Cote", 1.0) or 1.0)
        code = str(p.get("Code") or ("Autre" if fr else "Other"))
        lig = cup_lbl if code == "CUP" else str(_CODE_TO_LIGUE.get(code, code))
        mot = str(p.get("Moteur") or p.get("Algo") or ("🤖 IA" if fr else "🤖 AI"))
        if mot in ("—", "-", "None", "nan", ""): mot = "🤖 IA" if fr else "🤖 AI"

        if "✅" in st_p or "Gagné" in st_p:
            gagnes += 1
            gain_p = mise * (cote - 1.0)
            mise_totale += mise; profit_net += gain_p; cap_run += gain_p
            courbe.append(round(cap_run, 2)); cotes_gagnantes.append(cote)
            serie_cur += 1; serie_max = max(serie_max, serie_cur); meilleur_gain = max(meilleur_gain, gain_p)
            for d_grp, key_g in ((par_ligue, lig), (par_moteur, mot)):
                d_grp.setdefault(key_g, {"Paris": 0, "Gagnés": 0, "Bilan (€)": 0.0})
                d_grp[key_g]["Paris"] += 1; d_grp[key_g]["Gagnés"] += 1; d_grp[key_g]["Bilan (€)"] += gain_p
        elif "❌" in st_p or "Perdu" in st_p:
            perdus += 1
            mise_totale += mise; profit_net -= mise; cap_run -= mise
            courbe.append(round(cap_run, 2)); serie_cur = 0
            for d_grp, key_g in ((par_ligue, lig), (par_moteur, mot)):
                d_grp.setdefault(key_g, {"Paris": 0, "Gagnés": 0, "Bilan (€)": 0.0})
                d_grp[key_g]["Paris"] += 1; d_grp[key_g]["Bilan (€)"] -= mise
        elif "🔄" in st_p or "Remboursé" in st_p: remb += 1
        else: encours += 1

    termines = gagnes + perdus
    winrate = (gagnes / termines * 100.0) if termines > 0 else 0.0
    roi = (profit_net / mise_totale * 100.0) if mise_totale > 0 else 0.0
    cote_moy = (sum(cotes_gagnantes) / len(cotes_gagnantes)) if cotes_gagnantes else 0.0

    r1_c1, r1_c2 = st.columns(2)
    r1_c1.metric(
        "🎯 Réussite" if fr else "🎯 Win Rate",
        f"{winrate:.1f}%",
        f"{gagnes}G / {perdus}P ({remb} remb.)" if fr else f"{gagnes}W / {perdus}L ({remb} void)"
    )
    r1_c2.metric("📊 ROI", f"{roi:+.1f}%", f"{profit_net:+.2f} € net")

    r2_c1, r2_c2 = st.columns(2)
    r2_c1.metric("💎 Cote moy." if fr else "💎 Avg Odds", f"{cote_moy:.2f}" if cote_moy > 0 else "—", f"Max : +{meilleur_gain:.2f} €")
    r2_c2.metric(
        "🔥 Série max" if fr else "🔥 Best Streak",
        f"{serie_max} victoire(s)" if fr else f"{serie_max} win(s)",
        f"{encours} en cours" if fr else f"{encours} pending"
    )

    if len(courbe) > 1:
        st.line_chart(pd.DataFrame({"Bankroll (€)": [float(x) for x in courbe]}), use_container_width=True)

    if par_ligue:
        rows = [
            {
                ("Ligue" if fr else "League"): str(k),
                ("Paris" if fr else "Bets"): int(v["Paris"]),
                ("Réussite" if fr else "Win Rate"): f"{(v['Gagnés']/max(1,v['Paris'])*100):.0f}%",
                ("Bilan (€)" if fr else "Profit (€)"): round(float(v["Bilan (€)"]), 2),
            }
            for k, v in sorted(par_ligue.items(), key=lambda x: float(x[1]["Bilan (€)"]), reverse=True)
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    if show_motors and par_moteur:
        rows_m = [
            {
                ("Moteur" if fr else "Engine"): str(k),
                ("Paris" if fr else "Bets"): int(v["Paris"]),
                ("Réussite" if fr else "Win Rate"): f"{(v['Gagnés']/max(1,v['Paris'])*100):.0f}%",
                ("Bilan (€)" if fr else "Profit (€)"): round(float(v["Bilan (€)"]), 2),
            }
            for k, v in sorted(par_moteur.items(), key=lambda x: float(x[1]["Bilan (€)"]), reverse=True)
        ]
        st.dataframe(pd.DataFrame(rows_m), use_container_width=True, hide_index=True)

def render_stats(user_data, db, capital_actuel):
    fr = (get_lang() == "fr")
    st.subheader("📈 Statistiques & Duel IA vs Humain" if fr else "📈 Statistics & AI vs Human Duel")
    st.markdown("<style>div[data-testid='stVegaLiteChart']{pointer-events:none!important;touch-action:pan-y!important;}</style>", unsafe_allow_html=True)
    fresh_db = load_db() or db
    uid = _get_uid(fresh_db)
    u = fresh_db.get(uid, user_data) if uid else user_data
    cap_dep = float(u.get("capital_depart") or 20.0)
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []

    if not paris:
        st.info(
            "Aucun pari enregistré pour le moment. Tes statistiques apparaîtront dès ton premier pari dans ⚽ Analyse."
            if fr else
            "No bets recorded yet. Your stats will appear as soon as you place your first bet in ⚽ Analysis."
        )
        return

    paris_ia = [p for p in paris if isinstance(p, dict) and not _is_human(p)]
    paris_hu = [p for p in paris if isinstance(p, dict) and _is_human(p)]

    _render_duel_10(paris_hu, paris_ia, fr)
    st.divider()
    _render_block("🤖 Performance des Algorithmes IA" if fr else "🤖 AI Algorithms Performance", paris_ia, cap_dep, show_motors=True, fr=fr)
    st.divider()
    _render_block("👤 Performance des Paris Humains" if fr else "👤 Manual Bets Performance", paris_hu, cap_dep, show_motors=False, fr=fr)
            

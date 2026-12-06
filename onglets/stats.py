import streamlit as st
import pandas as pd
from database import load_db
from moteur import CHAMPIONNATS
from i18n import get_lang
from hof_view import render_hall_of_fame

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
        if not done_h and not done_ia:
            st.info("Valide quelques paris **`👤 Humain`** et **`🤖 IA`** pour lancer le duel !" if fr else "Settle **`👤 Manual`** and **`🤖 AI`** bets to start the duel!")
            return
        def _calc_10(lst):
            pts = sum(1 for p in lst if "✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", "")))
            mis = sum(float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in lst)
            prof = sum((float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) * (float(p.get("Cote", 1.0) or 1.0) - 1.0)) if ("✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", ""))) else -float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in lst)
            return pts, round(prof, 2), round((prof / mis * 100.0) if mis > 0 else 0.0, 1), len(lst)
        ph, prh, roih, nh = _calc_10(done_h)
        pia, pria, roiia, nia = _calc_10(done_ia)
        d1, d2 = st.columns(2)
        d1.metric(f"👤 {'Toi' if fr else 'You'} ({nh}/10)", f"{ph} pt(s)", f"{roih:+.1f}% ({prh:+.2f} €)")
        d2.metric(f"🤖 Machine ({nia}/10)", f"{pia} pt(s)", f"{roiia:+.1f}% ({pria:+.2f} €)")
        if nh == 0 or nia == 0: st.caption(f"⏳ Toi : {nh}/10 • IA : {nia}/10" if fr else f"⏳ You: {nh}/10 • AI: {nia}/10")
        elif (ph, roih) > (pia, roiia): st.success(f"🏆 **{'L\'Homme mène' if fr else 'Human leads'} ({ph} - {pia})**")
        elif (pia, roiia) > (ph, roih): st.warning(f"🤖 **{'La Machine mène' if fr else 'Machine leads'} ({pia} - {ph})**")
        else: st.info(f"🤝 **{'Égalité' if fr else 'Tie'} ({ph} - {pia})**")

def _render_block(title: str, plist: list, cap_dep: float, show_motors: bool, fr: bool):
    st.markdown(f"### {title}")
    if not plist:
        st.caption("Aucun pari enregistré." if fr else "No bets recorded.")
        return
    gagnes = perdus = remb = encours = 0
    mise_tot = profit_net = best_g = 0.0
    cotes_g, serie_cur, serie_max = [], 0, 0
    courbe, cap_run = [cap_dep], cap_dep
    par_ligue, par_moteur = {}, {}
    for p in plist:
        if not isinstance(p, dict): continue
        st_p = str(p.get("Statut", ""))
        mise = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
        cote = float(p.get("Cote", 1.0) or 1.0)
        code = str(p.get("Code") or "Autre")
        lig = ("🏆 Coupe" if fr else "🏆 Cup") if code == "CUP" else str(_CODE_TO_LIGUE.get(code, code))
        mot = str(p.get("Moteur") or p.get("Algo") or ("🤖 IA" if fr else "🤖 AI"))
        if mot in ("—", "-", "None", "nan", ""): mot = "🤖 IA" if fr else "🤖 AI"
        if "✅" in st_p or "Gagné" in st_p:
            gagnes += 1; gp = mise * (cote - 1.0); mise_tot += mise; profit_net += gp; cap_run += gp
            courbe.append(round(cap_run, 2)); cotes_g.append(cote); serie_cur += 1; serie_max = max(serie_max, serie_cur); best_g = max(best_g, gp)
            for dg, kg in ((par_ligue, lig), (par_moteur, mot)):
                dg.setdefault(kg, {"P": 0, "G": 0, "B": 0.0}); dg[kg]["P"] += 1; dg[kg]["G"] += 1; dg[kg]["B"] += gp
        elif "❌" in st_p or "Perdu" in st_p:
            perdus += 1; mise_tot += mise; profit_net -= mise; cap_run -= mise; courbe.append(round(cap_run, 2)); serie_cur = 0
            for dg, kg in ((par_ligue, lig), (par_moteur, mot)):
                dg.setdefault(kg, {"P": 0, "G": 0, "B": 0.0}); dg[kg]["P"] += 1; dg[kg]["B"] -= mise
        elif "🔄" in st_p or "Remboursé" in st_p: remb += 1
        else: encours += 1
    term = gagnes + perdus
    wr = (gagnes / term * 100.0) if term > 0 else 0.0
    roi = (profit_net / mise_tot * 100.0) if mise_tot > 0 else 0.0
    cm = (sum(cotes_g) / len(cotes_g)) if cotes_g else 0.0
    r1, r2 = st.columns(2)
    r1.metric("🎯 Réussite" if fr else "🎯 Win Rate", f"{wr:.1f}%", f"{gagnes}{'G' if fr else 'W'}/{perdus}{'P' if fr else 'L'} ({remb})")
    r2.metric("📊 ROI", f"{roi:+.1f}%", f"{profit_net:+.2f} €")
    r3, r4 = st.columns(2)
    r3.metric("💎 Cote moy." if fr else "💎 Avg Odds", f"{cm:.2f}" if cm > 0 else "—", f"Max +{best_g:.2f} €")
    r4.metric("🔥 Série max" if fr else "🔥 Best Streak", f"{serie_max}", f"{encours} {'en cours' if fr else 'pending'}")
    if len(courbe) > 1: st.line_chart(pd.DataFrame({"Bankroll (€)": [float(x) for x in courbe]}), use_container_width=True)
    if par_ligue:
        st.dataframe(pd.DataFrame([{("Ligue" if fr else "League"): k, ("Paris" if fr else "Bets"): v["P"], "%": f"{v['G']/max(1,v['P'])*100:.0f}%", "€": round(v["B"], 2)} for k, v in sorted(par_ligue.items(), key=lambda x: x[1]["B"], reverse=True)]), use_container_width=True, hide_index=True)
    if show_motors and par_moteur:
        st.dataframe(pd.DataFrame([{("Moteur" if fr else "Engine"): k, ("Paris" if fr else "Bets"): v["P"], "%": f"{v['G']/max(1,v['P'])*100:.0f}%", "€": round(v["B"], 2)} for k, v in sorted(par_moteur.items(), key=lambda x: x[1]["B"], reverse=True)]), use_container_width=True, hide_index=True)

def render_stats(user_data, db, capital_actuel):
    fr = (get_lang() == "fr")
    st.subheader("📈 Statistiques, Hall of Fame & Duel IA" if fr else "📈 Stats, Hall of Fame & AI Duel")
    st.markdown("<style>div[data-testid='stVegaLiteChart']{pointer-events:none!important;touch-action:pan-y!important;}</style>", unsafe_allow_html=True)
    fresh_db = load_db() or db
    uid = _get_uid(fresh_db)
    u = fresh_db.get(uid, user_data) if uid else user_data
    cap_dep = float(u.get("capital_depart") or 20.0)
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []
    render_hall_of_fame(fresh_db, uid, fr)
    st.divider()
    if not paris:
        st.info("Aucun pari enregistré pour ton compte." if fr else "No bets recorded on your account yet.")
        return
    paris_ia = [p for p in paris if isinstance(p, dict) and not _is_human(p)]
    paris_hu = [p for p in paris if isinstance(p, dict) and _is_human(p)]
    _render_duel_10(paris_hu, paris_ia, fr)
    st.divider()
    _render_block("🤖 Performance des Algorithmes IA" if fr else "🤖 AI Algorithms Performance", paris_ia, cap_dep, show_motors=True, fr=fr)
    st.divider()
    _render_block("👤 Performance des Paris Humains" if fr else "👤 Manual Bets Performance", paris_hu, cap_dep, show_motors=False, fr=fr)
        

import streamlit as st
import pandas as pd
from database import load_db
from moteur import CHAMPIONNATS

_CODE_TO_LIGUE = {next(iter(v)): k for k, v in CHAMPIONNATS.items()}

def _get_uid(db):
    if isinstance(db, dict):
        v_users = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in v_users:
                return v_users[v.strip().lower()]
    return st.session_state.get("user_id", "")

def _render_svg_chart(courbe, cap_dep):
    w, h, pad = 600, 210, 28
    mn, mx = min(min(courbe), cap_dep), max(max(courbe), cap_dep)
    span = max(0.5, mx - mn)
    n = len(courbe)
    pts = []
    for i, val in enumerate(courbe):
        x = pad + (i / max(1, n - 1)) * (w - 2 * pad)
        y = h - pad - ((val - mn) / span) * (h - 2 * pad)
        pts.append((round(x, 1), round(y, 1), val))
    y_ref = round(h - pad - ((cap_dep - mn) / span) * (h - 2 * pad), 1)
    col = "#00d48a" if courbe[-1] >= cap_dep else "#ff5c5c"
    poly = " ".join(f"{x},{y}" for x, y, _ in pts)
    area = f"{pts[0][0]},{h - pad} {poly} {pts[-1][0]},{h - pad}"
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="4.2" fill="{col}" stroke="#0e1117" stroke-width="1.5"/>' for x, y, _ in pts)
    svg = f"""
    <svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;background:#161b22;border-radius:10px;border:1px solid #2b313a;">
      <line x1="{pad}" y1="{y_ref}" x2="{w - pad}" y2="{y_ref}" stroke="#6e7681" stroke-dasharray="5,4" stroke-width="1.2"/>
      <polygon points="{area}" fill="{col}" fill-opacity="0.14"/>
      <polyline fill="none" stroke="{col}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" points="{poly}"/>
      {dots}
      <text x="{pad}" y="18" fill="#8b949e" font-size="13" font-family="sans-serif">Départ : {cap_dep:.2f} € • Max : {max(courbe):.2f} € • Actuel : {courbe[-1]:.2f} €</text>
    </svg>"""
    st.markdown(svg, unsafe_allow_html=True)

def render_stats(user_data, db, capital_actuel):
    st.subheader("📈 Statistiques & Performance")
    fresh_db = load_db() or db
    uid = _get_uid(fresh_db)
    u = fresh_db.get(uid, user_data) if uid else user_data
    cap_dep = float(u.get("capital_depart") or 20.0)
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []

    if not paris:
        st.info("Aucun pari enregistré pour le moment. Tes statistiques apparaîtront dès ton premier pari dans ⚽ Analyse.")
        return

    gagnes = perdus = remb = encours = 0
    mise_totale = profit_net = meilleur_gain = 0.0
    cotes_gagnantes = []
    serie_cur = serie_max = 0
    courbe, cap_run = [cap_dep], cap_dep
    par_ligue, par_moteur = {}, {}

    for p in paris:
        st_p = str(p.get("Statut", ""))
        mise = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
        cote = float(p.get("Cote", 1.0) or 1.0)
        code = str(p.get("Code") or "Autre")
        lig = _CODE_TO_LIGUE.get(code, code)
        mot = str(p.get("Moteur") or p.get("Algo") or "—")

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
    r1_c1.metric("🎯 Taux de réussite", f"{winrate:.1f}%", f"{gagnes}G / {perdus}P ({remb} remb.)")
    r1_c2.metric("📊 ROI Global", f"{roi:+.1f}%", f"{profit_net:+.2f} € net")

    r2_c1, r2_c2 = st.columns(2)
    r2_c1.metric("💎 Cote moy. gagnante", f"{cote_moy:.2f}" if cote_moy > 0 else "—", f"Max : +{meilleur_gain:.2f} €")
    r2_c2.metric("🔥 Meilleure série", f"{serie_max} victoire(s)", f"{encours} en cours")

    if len(courbe) > 1:
        st.markdown("#### 📈 Évolution de la Bankroll (€)")
        _render_svg_chart(courbe, cap_dep)

    if par_ligue:
        st.markdown("#### 🏟️ Bilan par Compétition")
        rows = [{"Ligue": k, "Paris": v["Paris"], "Réussite": f"{(v['Gagnés']/v['Paris']*100):.0f}%", "Bilan (€)": round(v["Bilan (€)"], 2)} for k, v in sorted(par_ligue.items(), key=lambda x: x[1]["Bilan (€)"], reverse=True)]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    mots_connus = {k: v for k, v in par_moteur.items() if k != "—"}
    if mots_connus:
        st.markdown("#### 🧠 Bilan par Moteur IA")
        rows_m = [{"Moteur": k, "Paris": v["Paris"], "Réussite": f"{(v['Gagnés']/v['Paris']*100):.0f}%", "Bilan (€)": round(v["Bilan (€)"], 2)} for k, v in sorted(mots_connus.items(), key=lambda x: x[1]["Bilan (€)"], reverse=True)]
        st.dataframe(pd.DataFrame(rows_m), use_container_width=True, hide_index=True)
    

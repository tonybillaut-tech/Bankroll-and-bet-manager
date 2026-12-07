import random
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, get_v4_params
from bt_core import fetch_odds_df, simuler_duel_rapide

L_EU = ["🇫🇷 Ligue 1", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🇪🇸 La Liga", "🇮🇹 Serie A", "🇩🇪 Bundesliga", "🇵🇹 Primeira Liga", "🇳🇱 Eredivisie", "🇧🇪 Jupiler Pro League"]
L_MONDE = ["🇧🇷 Brasileirão", "🇦🇷 Argentine Primera", "🇺🇸 MLS", "🇯🇵 Japon J1 League", "🇲🇽 Mexique Liga MX", "🇸🇪 Suède Allsvenskan", "🇳🇴 Norvège Eliteserien", "🇵🇱 Pologne Ekstraklasa"]
MOTEURS_T = [
    ("V5", "🦖 V5 Darwin"),
    ("V6", "⚛️ V6 Quant"),
    ("V7", "👑 V7 Apex"),
    ("V8", "🌌 V8 Oracle"),
    ("V9", "🧬 V9 Genesis"),
]

def _show_tournoi_res(tr):
    nb_j = len(tr.get("journees", [])) or 8
    st.caption(f"💾 Dernier tournoi enregistré : **{tr.get('zone', '🇪🇺 Europe')}** le **{tr.get('date', '—')}** *(DNB : {'Oui' if tr.get('dnb') else 'Non'})*")
    st.markdown(f"### 🏆 Classement Final ({nb_j} Journées)")
    for rk, r in enumerate(tr.get("classement", []), 1):
        med = "🥇" if rk == 1 else ("🥈" if rk == 2 else ("🥉" if rk == 3 else f"{rk}️⃣"))
        st.markdown(f"{med} **{r['nom']}** — **{r['pts']} pts** *(Capital cumulé : **{r['cap']} €** • ROI moy : **{r['roi']:+.1f}%** • {r['paris']} paris)*")
    with st.expander(f"📋 Détail des {nb_j} journées", expanded=False):
        for j_txt in tr.get("journees", []):
            st.write(j_txt)

def render_tournoi(*args):
    st.subheader("🏟️ Tournoi des Champions")
    st.caption("Les moteurs sélectionnés s'affrontent aux points selon leur classement à chaque journée.")

    db = next((a for a in args if isinstance(a, dict)), None) or load_db() or {}
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    last_tr = meta.get("_last_tournoi") if isinstance(meta, dict) else None

    map_moteurs = {n: (k, n) for k, n in MOTEURS_T}
    defaut_noms = ["🧬 V9 Genesis", "🌌 V8 Oracle", "⚛️ V6 Quant"]
    choix_noms = st.multiselect(
        "Participants du tournoi (minimum 2)",
        options=list(map_moteurs.keys()),
        default=defaut_noms,
        key="tr_moteurs",
    )
    moteurs_actifs = [map_moteurs[n] for n in choix_noms]
    codes_actifs = tuple(k for k, _ in moteurs_actifs)

    options_zone = ["🇪🇺 Europe (8)", "🌎 Monde (8)", "🎲 Aléatoire (5)"]
    if isinstance(last_tr, dict) and last_tr.get("ligues"):
        options_zone.append("🔁 Rejouer les mêmes ligues")

    zone = st.radio("Format du Tournoi", options_zone, horizontal=True, key="tr_zone")
    t_dnb = st.toggle("🔄 Remboursé si Nul (DNB) sur le tournoi", True, key="tr_dnb")

    if st.button(f"🚀 Lancer le Tournoi {zone}", type="primary", use_container_width=True, disabled=len(moteurs_actifs) < 2):
        if "Rejouer" in zone and isinstance(last_tr, dict) and last_tr.get("ligues"):
            ligs = last_tr["ligues"]
        elif "Aléatoire" in zone:
            pool = [k for k, v in CHAMPIONNATS.items() if next(iter(v)) not in ("CL", "WC")]
            ligs = random.sample(pool, min(5, len(pool)))
        elif "Monde" in zone:
            ligs = L_MONDE
        else:
            ligs = L_EU

        scores = {k: {"nom": n, "pts": 0, "cap": 0.0, "rois": [], "paris": 0} for k, n in moteurs_actifs}
        journees_txt = []
        ligues_jouees = []
        tot_j = len(ligs)
        nb_m = len(moteurs_actifs)
        pts_bar = [nb_m - 1 - i for i in range(nb_m)]
        prog = st.progress(0.0, text="Initialisation du tournoi...")

        for idx, lg in enumerate(ligs):
            prog.progress((idx + 0.5) / tot_j, text=f"Journée {idx+1}/{tot_j} : {lg}...")
            fd = CHAMPIONNATS.get(lg)
            if not fd:
                continue
            dfw = fetch_odds_df(fd)
            if len(dfw) < 65:
                continue
            ligues_jouees.append(lg)
            v4c = get_v4_params(db, fd)
            v4c["_v9_migrants"] = meta.get("_v9_migrants", [])
            sim_out = simuler_duel_rapide(dfw, 100.0, 10.0, t_dnb, codes_actifs, v4c)
            res_j = [(sim_out[k][0], sim_out[k][1], sim_out[k][2], k, nom.split()[0]) for k, nom in moteurs_actifs]
            res_j.sort(key=lambda x: (x[0], x[1]), reverse=True)
            ligne_j = []
            for pos, (c_f, roi_f, nb_p, k, emo) in enumerate(res_j):
                scores[k]["pts"] += pts_bar[pos]
                scores[k]["cap"] = round(scores[k]["cap"] + c_f, 2)
                scores[k]["rois"].append(roi_f)
                scores[k]["paris"] += nb_p
                ligne_j.append(f"{emo} {k} **{c_f:.1f}€** (+{pts_bar[pos]}pt)")
            journees_txt.append(f"**J{idx+1} • {lg}** : " + " | ".join(ligne_j))

        prog.empty()
        cl = []
        for k, d in scores.items():
            rm = round(sum(d["rois"]) / max(1, len(d["rois"])), 1)
            cl.append({"nom": d["nom"], "pts": d["pts"], "cap": round(d["cap"], 2), "roi": rm, "paris": d["paris"]})
        cl.sort(key=lambda x: (x["pts"], x["cap"]), reverse=True)
        tr_snap = {
            "zone": zone,
            "date": datetime.now().strftime("%d/%m/%Y à %H:%M"),
            "dnb": t_dnb,
            "ligues": ligues_jouees,
            "classement": cl,
            "journees": journees_txt,
        }
        if isinstance(db, dict):
            if "_v4_meta" not in db or not isinstance(db["_v4_meta"], dict):
                db["_v4_meta"] = {}
            db["_v4_meta"]["_last_tournoi"] = tr_snap
            save_db(db)
        st.balloons()
        _show_tournoi_res(tr_snap)
    elif isinstance(last_tr, dict) and last_tr.get("classement"):
        _show_tournoi_res(last_tr)
            

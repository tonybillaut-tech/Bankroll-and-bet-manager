import random
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from moteur import CHAMPIONNATS, get_v4_params
from bt_core import fetch_odds_df, simuler_duel_rapide

L_EU = ["🇫🇷 Ligue 1", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🇪🇸 La Liga", "🇮🇹 Serie A", "🇩🇪 Bundesliga", "🇵🇹 Primeira Liga", "🇳🇱 Eredivisie", "🇧🇪 Jupiler Pro League"]
L_MONDE = ["🇧🇷 Brasileirão", "🇦🇷 Argentine Primera", "🇺🇸 États-Unis MLS", "🇯🇵 Japon J1 League", "🇲🇽 Mexique Liga MX", "🇸🇪 Suède Allsvenskan", "🇳🇴 Norvège Eliteserien", "🇵🇱 Pologne Ekstraklasa"]
MOTEURS_T = [
    ("V2", "⚡ V2 Poisson", "⚡ V2"),
    ("V3", "🧬 V3 Dixon", "🧬 V3"),
    ("V4", "🤖 V4 Méta-IA", "🤖 V4"),
    ("V5", "🦖 V5 Darwin", "🦖 V5"),
    ("V6", "⚛️ V6 Quant", "⚛️ V6"),
    ("V7", "👑 V7 Apex", "👑 V7"),
    ("V8", "🌌 V8 Oracle", "🌌 V8"),
    ("V9", "🧬 V9 Genesis", "🧬 V9"),
    ("TONY", "📐 Tony (v1)", "📐 T1"),
    ("TONY2", "🧬 Tony (v2)", "🧬 T2"),
]

def _show_tournoi_res(tr):
    nb_j = len(tr.get("journees", [])) or 1
    with st.container(border=True):
        st.markdown(f"**🏆 Classement Final ({nb_j} {'ligue' if nb_j == 1 else 'ligues'})**")
        st.caption(f"💾 Dernière simulation : **{tr.get('zone', '🇪🇺 Europe')}** le **{tr.get('date', '—')}** *(Remboursé si nul : {'Oui' if tr.get('dnb') else 'Non'})*")
        for rk, r in enumerate(tr.get("classement", []), 1):
            med = "🥇" if rk == 1 else ("🥈" if rk == 2 else ("🥉" if rk == 3 else f"{rk}️⃣"))
            st.markdown(f"{med} **{r['nom']}** — **{r['pts']} pts** *(Capital : **{r['cap']} €** • Rendement moy. : **{r['roi']:+.1f}%** • {r['paris']} paris)*")
        with st.expander(f"📋 Détail par championnat ({nb_j})", expanded=(nb_j == 1)):
            for j_txt in tr.get("journees", []):
                st.write(j_txt)

@st.fragment
def _tournoi_controls_fragment(last_tr):
    all_codes = [c for c, _, _ in MOTEURS_T]
    if "tr_sel" not in st.session_state:
        st.session_state["tr_sel"] = ["V3", "V4", "V9", "TONY", "TONY2"]
    st.session_state["tr_sel"] = [c for c in st.session_state["tr_sel"] if c in all_codes]

    st.markdown("**1. Choisir les modèles (minimum 2)**")
    qa1, qa2 = st.columns(2)
    if qa1.button("✅ Tous les 10", key="tr_all_on", use_container_width=True):
        st.session_state["tr_sel"] = list(all_codes)
        st.rerun(scope="fragment")
    if qa2.button("🔄 Podium (V3/V4/V9/Tony)", key="tr_reset_sel", use_container_width=True):
        st.session_state["tr_sel"] = ["V3", "V4", "V9", "TONY", "TONY2"]
        st.rerun(scope="fragment")

    for row_m in (MOTEURS_T[:5], MOTEURS_T[5:]):
        p_cols = st.columns(5)
        for i, (code, _, short_lbl) in enumerate(row_m):
            actif = code in st.session_state["tr_sel"]
            if p_cols[i].button(short_lbl, key=f"tr_p_{code}", type="primary" if actif else "secondary", use_container_width=True):
                if actif:
                    st.session_state["tr_sel"].remove(code)
                else:
                    st.session_state["tr_sel"].append(code)
                st.rerun(scope="fragment")

    moteurs_actifs = [(k, n, s) for k, n, s in MOTEURS_T if k in st.session_state["tr_sel"]]

    options_zone = [
        "🎯 1 Ligue au choix",
        "📋 Plusieurs ligues",
        "🎲 Aléatoire",
        "🇪🇺 Europe (8)",
        "🌎 Monde (8)",
    ] + (["🔁 Mêmes ligues"] if isinstance(last_tr, dict) and last_tr.get("ligues") else [])

    if st.session_state.get("tr_zone") not in options_zone:
        st.session_state["tr_zone"] = options_zone[0]

    st.markdown("**2. Choisir les ligues**")
    c1, c2 = st.columns(2)
    for i, opt in enumerate(options_zone):
        col = c1 if i % 2 == 0 else c2
        if col.button(opt, key=f"tr_z_{i}", type="primary" if st.session_state["tr_zone"] == opt else "secondary", use_container_width=True):
            st.session_state["tr_zone"] = opt
            st.rerun(scope="fragment")
    zone = st.session_state["tr_zone"]

    all_ligs = [k for k, v in CHAMPIONNATS.items() if next(iter(v)) not in ("CL", "WC")]
    if zone == "🎯 1 Ligue au choix":
        st.selectbox("Championnat", all_ligs, key="tr_single_lig")
    elif zone == "📋 Plusieurs ligues":
        st.multiselect("Sélectionne tes championnats", all_ligs, default=st.session_state.get("tr_multi_ligs", ["🇫🇷 Ligue 1", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🇪🇸 La Liga"]), key="tr_multi_ligs")
    elif zone == "🎲 Aléatoire":
        st.number_input("Nombre de ligues tirées au sort", 1, 15, int(st.session_state.get("tr_rand_n", 5)), step=1, key="tr_rand_n")

    t_dnb = st.toggle("🔄 Remboursé si Nul", value=st.session_state.get("tr_dnb_val", False), key="tr_dnb_w")
    st.session_state["tr_dnb_val"] = t_dnb

    can_run = len(moteurs_actifs) >= 2 and (zone != "📋 Plusieurs ligues" or len(st.session_state.get("tr_multi_ligs", [])) >= 1)
    if st.button(f"🚀 Lancer la Simulation ({len(moteurs_actifs)} modèles)", type="primary", use_container_width=True, disabled=not can_run, key="tr_go_btn"):
        st.session_state["_tr_run_now"] = True
        st.rerun()

def render_tournoi(*args):
    db = next((a for a in args if isinstance(a, dict)), None) or load_db() or {}
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    last_tr = meta.get("_last_tournoi") if isinstance(meta, dict) else None

    with st.container(border=True):
        st.markdown("**🏟️ Simulation Multi-Modèles**")
        st.caption("Choisis tes modèles et tes championnats (1 ligue, sélection libre ou tirage aléatoire).")
        _tournoi_controls_fragment(last_tr)

    if st.session_state.pop("_tr_run_now", False):
        moteurs_actifs = [(k, n, s) for k, n, s in MOTEURS_T if k in st.session_state.get("tr_sel", [])]
        codes_actifs = tuple(k for k, _, _ in moteurs_actifs)
        zone = st.session_state.get("tr_zone", "🎯 1 Ligue au choix")
        t_dnb = bool(st.session_state.get("tr_dnb_val", False))
        pool = [k for k, v in CHAMPIONNATS.items() if next(iter(v)) not in ("CL", "WC")]

        if len(moteurs_actifs) >= 2:
            if "Mêmes" in zone and isinstance(last_tr, dict) and last_tr.get("ligues"):
                ligs = last_tr["ligues"]
                zone_lbl = f"🔁 Mêmes ligues ({len(ligs)})"
            elif zone == "🎯 1 Ligue au choix":
                lig_1 = st.session_state.get("tr_single_lig", pool[0])
                ligs = [lig_1]
                zone_lbl = lig_1
            elif zone == "📋 Plusieurs ligues":
                ligs = list(st.session_state.get("tr_multi_ligs", []))
                zone_lbl = f"📋 Sélection ({len(ligs)} ligues)"
            elif zone == "🎲 Aléatoire":
                n_r = int(st.session_state.get("tr_rand_n", 5))
                ligs = random.sample(pool, min(n_r, len(pool)))
                zone_lbl = f"🎲 Aléatoire ({len(ligs)} ligues)"
            elif "Monde" in zone:
                ligs = L_MONDE
                zone_lbl = "🌎 Monde (8)"
            else:
                ligs = L_EU
                zone_lbl = "🇪🇺 Europe (8)"

            scores = {k: {"nom": n, "pts": 0, "cap": 0.0, "rois": [], "paris": 0} for k, n, _ in moteurs_actifs}
            journees_txt, ligues_jouees = [], []
            tot_j, nb_m = max(1, len(ligs)), len(moteurs_actifs)
            pts_bar = [nb_m - 1 - i for i in range(nb_m)]
            prog = st.progress(0.0, text="Initialisation de la simulation...")

            for idx, lg in enumerate(ligs):
                prog.progress((idx + 0.5) / tot_j, text=f"Simulation {idx+1}/{tot_j} : {lg}...")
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
                res_j = sorted([(sim_out[k][0], sim_out[k][1], sim_out[k][2], k, sh) for k, _, sh in moteurs_actifs], key=lambda x: (x[0], x[1]), reverse=True)
                ligne_j = []
                for pos, (c_f, roi_f, nb_p, k, sh) in enumerate(res_j):
                    scores[k]["pts"] += pts_bar[pos]
                    scores[k]["cap"] = round(scores[k]["cap"] + c_f, 2)
                    scores[k]["rois"].append(roi_f)
                    scores[k]["paris"] += nb_p
                    ligne_j.append(f"{sh} **{c_f:.1f}€** (+{pts_bar[pos]}pt)")
                journees_txt.append(f"**{idx+1}. {lg}** : " + " | ".join(ligne_j))

            prog.empty()
            cl = sorted([{"nom": d["nom"], "pts": d["pts"], "cap": round(d["cap"], 2), "roi": round(sum(d["rois"]) / max(1, len(d["rois"])), 1), "paris": d["paris"]} for d in scores.values()], key=lambda x: (x["pts"], x["cap"]), reverse=True)
            tr_snap = {"zone": zone_lbl, "date": datetime.now().strftime("%d/%m/%Y à %H:%M"), "dnb": t_dnb, "ligues": ligues_jouees, "classement": cl, "journees": journees_txt}
            if isinstance(db, dict):
                db.setdefault("_v4_meta", {})["_last_tournoi"] = tr_snap
                save_db(db)
            st.balloons()
            _show_tournoi_res(tr_snap)
    elif isinstance(last_tr, dict) and last_tr.get("classement"):
        _show_tournoi_res(last_tr)
                 

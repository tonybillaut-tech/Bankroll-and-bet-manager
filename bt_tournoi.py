import random
import threading
import streamlit as st
from database import load_db
from moteur import CHAMPIONNATS
from bt_tournoi_bg import show_tournoi_res, run_tournoi_worker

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

@st.fragment(run_every=1.5)
def _poll_tournoi_bg(jobs: dict):
    cur_j = jobs.get("active_tournoi")
    if isinstance(cur_j, dict) and cur_j.get("run"):
        pct = max(5, int(cur_j.get("pct", 5)))
        st.progress(pct, text=f"⏳ En arrière-plan • {pct}% • {cur_j.get('msg', 'Calcul...')}")
    else:
        st.rerun()

@st.fragment
def _tournoi_controls_fragment(last_tr, is_running: bool):
    all_codes = [c for c, _, _ in MOTEURS_T]
    if "tr_sel" not in st.session_state:
        st.session_state["tr_sel"] = ["V3", "V4", "V9", "TONY", "TONY2"]
    st.session_state["tr_sel"] = [c for c in st.session_state["tr_sel"] if c in all_codes]

    st.markdown("**1. Choisir les modèles (minimum 2)**")
    qa1, qa2 = st.columns(2)
    if qa1.button("✅ Tous les 10", key="tr_all_on", use_container_width=True, disabled=is_running):
        st.session_state["tr_sel"] = list(all_codes)
        st.rerun(scope="fragment")
    if qa2.button("🔄 Podium (V3/V4/V9/Tony)", key="tr_reset_sel", use_container_width=True, disabled=is_running):
        st.session_state["tr_sel"] = ["V3", "V4", "V9", "TONY", "TONY2"]
        st.rerun(scope="fragment")

    for row_m in (MOTEURS_T[:5], MOTEURS_T[5:]):
        p_cols = st.columns(5)
        for i, (code, _, short_lbl) in enumerate(row_m):
            actif = code in st.session_state["tr_sel"]
            if p_cols[i].button(short_lbl, key=f"tr_p_{code}", type="primary" if actif else "secondary", use_container_width=True, disabled=is_running):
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
        if col.button(opt, key=f"tr_z_{i}", type="primary" if st.session_state["tr_zone"] == opt else "secondary", use_container_width=True, disabled=is_running):
            st.session_state["tr_zone"] = opt
            st.rerun(scope="fragment")
    zone = st.session_state["tr_zone"]

    all_ligs = [k for k, v in CHAMPIONNATS.items() if next(iter(v)) not in ("CL", "WC")]
    if zone == "🎯 1 Ligue au choix":
        st.selectbox("Championnat", all_ligs, key="tr_single_lig", disabled=is_running)
    elif zone == "📋 Plusieurs ligues":
        st.multiselect("Sélectionne tes championnats", all_ligs, default=st.session_state.get("tr_multi_ligs", ["🇫🇷 Ligue 1", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🇪🇸 La Liga"]), key="tr_multi_ligs", disabled=is_running)
    elif zone == "🎲 Aléatoire":
        st.number_input("Nombre de ligues tirées au sort", 1, 15, int(st.session_state.get("tr_rand_n", 5)), step=1, key="tr_rand_n", disabled=is_running)

    t_dnb = st.toggle("🔄 Remboursé si Nul", value=st.session_state.get("tr_dnb_val", False), key="tr_dnb_w", disabled=is_running)
    st.session_state["tr_dnb_val"] = t_dnb

    can_run = (not is_running) and len(moteurs_actifs) >= 2 and (zone != "📋 Plusieurs ligues" or len(st.session_state.get("tr_multi_ligs", [])) >= 1)
    if st.button(f"🚀 Lancer en arrière-plan ({len(moteurs_actifs)} modèles)", type="primary", use_container_width=True, disabled=not can_run, key="tr_go_btn"):
        st.session_state["_tr_run_now"] = True
        st.rerun()

def render_tournoi(*args):
    db = next((a for a in args if isinstance(a, dict) and "_v4_meta" in a), None) or load_db() or {}
    jobs = next((a for a in args if isinstance(a, dict) and "_v4_meta" not in a), None)
    if jobs is None:
        jobs = st.session_state.setdefault("_fallback_bg_jobs", {})

    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    last_tr = meta.get("_last_tournoi") if isinstance(meta, dict) else None
    cur_j = jobs.get("active_tournoi")
    is_running = isinstance(cur_j, dict) and bool(cur_j.get("run"))

    with st.container(border=True):
        st.markdown("**🏟️ Simulation Multi-Modèles**")
        st.caption("Tourne en arrière-plan : tu peux naviguer librement pendant le calcul.")
        _tournoi_controls_fragment(last_tr, is_running)

        if is_running:
            _poll_tournoi_bg(jobs)
            if st.button("⏹️ Arrêter la simulation", use_container_width=True, key="tr_stop_bg"):
                cur_j["stop"] = True
                cur_j["run"] = False
                st.rerun()

    if st.session_state.pop("_tr_run_now", False) and not is_running:
        moteurs_actifs = [(k, n, s) for k, n, s in MOTEURS_T if k in st.session_state.get("tr_sel", [])]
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

            job_obj = {"run": True, "stop": False, "pct": 5, "msg": "Démarrage...", "res": None, "err": ""}
            jobs["active_tournoi"] = job_obj
            th = threading.Thread(target=run_tournoi_worker, args=(job_obj, dict(db), moteurs_actifs, ligs, zone_lbl, t_dnb), daemon=True)
            th.start()
            st.rerun()

    if isinstance(cur_j, dict) and cur_j.get("err"):
        st.error(f"⚠️ Erreur Simulation : {cur_j['err']}")

    res_to_show = cur_j.get("res") if (isinstance(cur_j, dict) and isinstance(cur_j.get("res"), dict)) else last_tr
    if isinstance(res_to_show, dict) and res_to_show.get("classement"):
        show_tournoi_res(res_to_show)
    

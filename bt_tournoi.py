import random
import threading
import streamlit as st
from moteur import CHAMPIONNATS
from bt_core import LIGUES_EU
from bt_tournoi_bg import run_tournoi_worker, show_tournoi_res

@st.fragment(run_every=1.5)
def _poll_tournoi_progress(jobs: dict):
    cur_t = jobs.get("active_tournoi")
    if isinstance(cur_t, dict) and cur_t.get("run"):
        pct = max(5, int(cur_t.get("pct", 5)))
        st.progress(pct, text=f"⏳ {cur_t.get('msg', 'Calcul en cours...')} ({pct}%)")
        if isinstance(cur_t.get("res"), dict):
            show_tournoi_res(cur_t["res"])
    else:
        st.rerun()

def render_tournoi(db: dict, jobs: dict):
    all_moteurs = [
        ("V9", "🧬 V9 Genesis", "🧬V9"),
        ("V8", "🌌 V8 Oracle", "🌌V8"),
        ("V7", "👑 V7 Apex", "👑V7"),
        ("V6", "⚛️ V6 Quant", "⚛️V6"),
        ("V5", "🦖 V5 Darwin", "🦖V5"),
        ("V4", "🤖 V4 Méta-IA", "🤖V4"),
        ("TONY2", "🧬 Tony (v2)", "🧬Tv2"),
        ("TONY", "📐 Tony (v1)", "📐Tv1"),
    ]
    noms_dispo = [n for _, n, _ in all_moteurs]

    with st.container(border=True):
        st.markdown("**🏟️ Tournoi Multi-IA**")

        zone = st.selectbox(
            "🌍 Compétition",
            ["🇪🇺 Europe (Top 17)", "🌍 Monde (37 ligues)", "🎲 Aléatoire"],
            key="t_zone_sel",
        )

        c1, c2 = st.columns([2, 1])
        nb_l = c1.slider("🏟️ Ligues", 1, 15, 5, key="t_nbl")
        t_dnb = c2.toggle("🔄 DNB", False, key="t_dnb")

        with st.expander("🤖 Choisir les participants (5 actifs)", expanded=False):
            sel_noms = st.pills(
                "Participants",
                noms_dispo,
                default=["🧬 V9 Genesis", "🌌 V8 Oracle", "👑 V7 Apex", "🦖 V5 Darwin", "🧬 Tony (v2)"],
                selection_mode="multi",
                label_visibility="collapsed",
                key="t_pills_moteurs",
            ) or []

        moteurs_actifs = [(k, n, sh) for k, n, sh in all_moteurs if n in sel_noms]

        cur_t = jobs.get("active_tournoi")
        if isinstance(cur_t, dict) and cur_t.get("run"):
            _poll_tournoi_progress(jobs)
            if st.button("⏹️ Arrêter", use_container_width=True, key="stop_tournoi"):
                cur_t["stop"] = True
                cur_t["run"] = False
                st.rerun()
            return

        if st.button("🚀 Lancer le Tournoi", type="primary", use_container_width=True, key="btn_start_tournoi"):
            if len(moteurs_actifs) < 2:
                st.warning("Sélectionne au moins 2 participants.")
                return
            pool = list(LIGUES_EU) if zone.startswith("🇪🇺") else list(CHAMPIONNATS.keys())
            if zone.startswith("🎲"):
                ligs = random.sample(pool, min(nb_l, len(pool)))
            else:
                ligs = pool[:min(nb_l, len(pool))]

            zone_lbl = f"{zone.split(' (')[0]} ({len(ligs)})"
            job_obj = {"run": True, "stop": False, "pct": 5, "msg": "Initialisation...", "res": None, "err": ""}
            jobs["active_tournoi"] = job_obj
            th = threading.Thread(
                target=run_tournoi_worker,
                args=(job_obj, dict(db), moteurs_actifs, ligs, zone_lbl, t_dnb),
                daemon=False,
            )
            th.start()
            st.rerun()

    if isinstance(cur_t, dict) and cur_t.get("err"):
        st.error(f"⚠️ Erreur Tournoi : {cur_t['err']}")
    if isinstance(cur_t, dict) and isinstance(cur_t.get("res"), dict):
        st.session_state["last_tournoi_res"] = cur_t["res"]

    last_tr = st.session_state.get("last_tournoi_res") or (db.get("_v4_meta", {}).get("_last_tournoi") if isinstance(db.get("_v4_meta"), dict) else None)
    if isinstance(last_tr, dict) and last_tr.get("classement"):
        show_tournoi_res(last_tr)
                

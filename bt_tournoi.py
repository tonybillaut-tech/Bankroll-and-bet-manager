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
    moteurs_actifs = [
        ("V9", "🧬 V9 Genesis", "🧬V9"),
        ("V8", "🌌 V8 Oracle", "🌌V8"),
        ("V7", "👑 V7 Apex", "👑V7"),
        ("V6", "⚛️ V6 Quant", "⚛️V6"),
        ("V5", "🦖 V5 Darwin", "🦖V5"),
        ("TONY2", "🧬 Tony (v2)", "🧬Tv2"),
        ("TONY", "📐 Tony (v1)", "📐Tv1"),
    ]

    with st.container(border=True):
        st.markdown("**🏟️ Tournoi Multi-IA**")

        zone = st.selectbox(
            "🌍 Compétition",
            ["🇪🇺 Europe (5 ligues)", "🌍 Monde (5 ligues)", "🎲 Aléatoire (5 ligues)"],
            label_visibility="collapsed",
            key="t_zone_clean",
        )

        cur_t = jobs.get("active_tournoi")
        if isinstance(cur_t, dict) and cur_t.get("run"):
            _poll_tournoi_progress(jobs)
            if st.button("⏹️ Arrêter", use_container_width=True, key="stop_tournoi"):
                cur_t["stop"] = True
                cur_t["run"] = False
                st.rerun()
            return

        if st.button("🚀 Lancer le Tournoi", type="primary", use_container_width=True, key="btn_start_tournoi"):
            pool = list(LIGUES_EU) if zone.startswith("🇪🇺") else list(CHAMPIONNATS.keys())
            ligs = random.sample(pool, min(5, len(pool))) if zone.startswith("🎲") else pool[:5]

            job_obj = {"run": True, "stop": False, "pct": 5, "msg": "Initialisation...", "res": None, "err": ""}
            jobs["active_tournoi"] = job_obj
            th = threading.Thread(
                target=run_tournoi_worker,
                args=(job_obj, dict(db), moteurs_actifs, ligs, zone, False),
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
        

import time
import threading
import streamlit as st
from moteur import CHAMPIONNATS
from bt_bench_worker import _run_bench_bg_worker
from bt_bench_ui import _render_bench_results

@st.fragment(run_every=2.0)
def _poll_running_progress(jobs: dict):
    job = jobs.get("genesis_ab_bench")
    if isinstance(job, dict) and job.get("status") == "running":
        st.progress(int(job.get("pct", 5)), text=job.get("txt", "⏳ En cours..."))
    else:
        st.rerun()

def render_benchmark(db: dict, cdf, has_c: bool, fr: bool, jobs: dict):
    job = jobs.get("genesis_ab_bench")
    is_running = isinstance(job, dict) and job.get("status") == "running"

    with st.container(border=True):
        st.markdown(f"**{'🧬 Comparatif Genesis : V9.0 vs V9.1 vs V3 (DE+DC)' if fr else '🧬 Genesis Benchmark: V9.0 vs V9.1 vs V3 (DE+DC)'}**")
        with st.expander("ℹ️ Comment lire ce comparatif ?" if fr else "ℹ️ How to read this benchmark?"):
            st.markdown(
                "- **Fitness** : note globale combinant la précision des probabilités et la rentabilité (avec pénalité drawdown sur V3).\n"
                "- **ROI (%)** : rendement historique simulé sur les paris détectés.\n"
                "- **V9.0 vs V9.1 vs V3** : chaque championnat possède ses propres caractéristiques ; l'application sélectionne automatiquement le vainqueur."
                if fr else
                "- **Fitness**: combined score of probability accuracy and profitability (with drawdown penalty on V3).\n"
                "- **ROI (%)**: simulated historical return on detected value bets.\n"
                "- **V9.0 vs V9.1 vs V3**: each league has its own dynamics; the app automatically selects the winner."
            )

        scope_opts = ["🎯 1 Championnat ciblé" if fr else "🎯 1 Target League", f"🌍 Toutes les ligues ({len(CHAMPIONNATS)})" if fr else f"🌍 All Leagues ({len(CHAMPIONNATS)})"]
        scope_sel = st.radio("Périmètre" if fr else "Scope", scope_opts, horizontal=True, key="bench_scope")
        is_all = scope_sel.startswith("🌍")
        lig = ""
        if not is_all:
            c_opt = "📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)"
            opts = ([c_opt] if has_c else []) + list(CHAMPIONNATS.keys())
            with st.expander("🏟️ Championnat cible" if fr else "🏟️ Target League", expanded=True):
                lig = st.pills("🏟️ Championnat cible", opts, default=opts[0], selection_mode="single", label_visibility="collapsed", key="bench_lig") or opts[0]

        c1, c2 = st.columns(2)
        n_pop = c1.slider("👥 Population" if fr else "👥 Population", 20, 60, 35 if is_all else 45, step=5, key="bench_pop")
        n_gen = c2.slider("🔄 Générations" if fr else "🔄 Generations", 15, 50, 25 if is_all else 35, step=5, key="bench_gen")

        if not is_running:
            btn_lbl = "🚀 Lancer le Benchmark en tâche de fond" if fr else "🚀 Run Background Benchmark"
            if st.button(btn_lbl, type="primary", use_container_width=True):
                new_job = {"status": "running", "stop": False, "pct": 2, "txt": "⏳ Initialisation..." if fr else "⏳ Initializing...", "t0": time.time()}
                jobs["genesis_ab_bench"] = new_job
                t_bg = threading.Thread(target=_run_bench_bg_worker, args=(new_job, "all" if is_all else "single", lig, cdf, n_pop, n_gen, dict(db.get("_v4_meta", {}))), daemon=True)
                t_bg.start()
                st.rerun()
        else:
            b1, b2 = st.columns([2, 1])
            b1.button("⏳ Tâche en cours..." if fr else "⏳ Running...", disabled=True, use_container_width=True)
            if b2.button("🛑 Arrêter" if fr else "🛑 Stop", type="secondary", use_container_width=True):
                job["stop"] = True
                job["status"] = "stopped"
                st.rerun()
            _poll_running_progress(jobs)

    if isinstance(job, dict) and not is_running:
        _render_bench_results(fr, job)
            

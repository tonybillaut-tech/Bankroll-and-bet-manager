import time
import threading
import importlib
import streamlit as st
import pandas as pd
from database import load_db
from bt_tournoi import render_tournoi
from bt_core import LIGUES_EU, fetch_odds_df
import bt_top10
from bt_arena import render_arena
from moteur import CHAMPIONNATS
from genesis import run_ab_benchmark
from i18n import get_lang

@st.cache_resource
def _bg_jobs():
    return {}

def _run_bench_bg_worker(job: dict, mode_scope: str, lig: str, cdf, n_pop: int, n_gen: int, meta: dict):
    try:
        migrants = meta.get("_v9_migrants", [])
        if mode_scope == "single":
            job["pct"] = 5
            job["txt"] = f"⏳ Chargement des cotes ({lig})..."
            is_c = lig.startswith("📂")
            df_target = cdf.copy() if is_c else fetch_odds_df(CHAMPIONNATS[lig])
            meta_key = "CUSTOM_CSV" if is_c else lig
            seed_g = meta.get(meta_key, {}).get("genesis_genes")

            def _cb(algo_name, g, tot):
                base = 10 if "V9.0" in algo_name else 55
                job["pct"] = min(98, base + int((g / max(1, tot)) * 42))
                job["txt"] = f"⏳ {algo_name} • Génération {g}/{tot} ({lig})..."

            res = run_ab_benchmark(df_target, seed_genes=seed_g, migrant_pool=migrants, n_pop=n_pop, n_gen=n_gen, progress_cb=_cb)
            job["result"] = {"scope": "single", "lig": lig, "res": res}
        else:
            ligues_list = list(CHAMPIONNATS.items())
            tot_l = len(ligues_list)
            rows = []
            sum_fit_c, sum_fit_a = [], []
            sum_roi_c, sum_roi_a = [], []
            wins_a = wins_c = 0

            for idx, (l_name, l_code) in enumerate(ligues_list, 1):
                job["pct"] = max(2, int(((idx - 1) / tot_l) * 96))
                job["txt"] = f"⏳ [{idx}/{tot_l}] Benchmark {l_name}..."
                df_l = fetch_odds_df(l_code)
                if len(df_l) < 65:
                    continue
                seed_g = meta.get(l_name, {}).get("genesis_genes")
                res = run_ab_benchmark(df_l, seed_genes=seed_g, migrant_pool=migrants, n_pop=n_pop, n_gen=n_gen)
                c_d, a_d = res["Classic (V9.0)"], res["Adaptive (V9.1)"]
                if a_d["Fitness"] >= c_d["Fitness"]:
                    wins_a += 1
                else:
                    wins_c += 1
                sum_fit_c.append(c_d["Fitness"])
                sum_fit_a.append(a_d["Fitness"])
                sum_roi_c.append(c_d["ROI (%)"])
                sum_roi_a.append(a_d["ROI (%)"])
                rows.append({
                    "Ligue": l_name,
                    "Fit V9.0": c_d["Fitness"],
                    "Fit V9.1": a_d["Fitness"],
                    "Δ Fit": round(a_d["Fitness"] - c_d["Fitness"], 4),
                    "ROI V9.0 (%)": c_d["ROI (%)"],
                    "ROI V9.1 (%)": a_d["ROI (%)"],
                    "Δ ROI": round(a_d["ROI (%)"] - c_d["ROI (%)"], 1),
                    "Gagnant": "V9.1" if a_d["Fitness"] >= c_d["Fitness"] else "V9.0",
                })

            job["result"] = {
                "scope": "all",
                "rows": rows,
                "wins_a": wins_a,
                "wins_c": wins_c,
                "avg_fit_c": round(sum(sum_fit_c) / max(1, len(sum_fit_c)), 4),
                "avg_fit_a": round(sum(sum_fit_a) / max(1, len(sum_fit_a)), 4),
                "avg_roi_c": round(sum(sum_roi_c) / max(1, len(sum_roi_c)), 1),
                "avg_roi_a": round(sum(sum_roi_a) / max(1, len(sum_roi_a)), 1),
            }

        job["pct"] = 100
        job["txt"] = "✅ Terminé !"
        job["status"] = "done"
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)

@st.fragment(run_every=1.5)
def _render_bench_live_status(fr: bool, jobs: dict):
    job = jobs.get("genesis_ab_bench")
    if not isinstance(job, dict):
        return

    if job.get("status") == "running":
        st.progress(int(job.get("pct", 5)), text=job.get("txt", "⏳ En cours..."))
    elif job.get("status") == "error":
        st.error(f"⚠️ Erreur benchmark : {job.get('error')}")
    elif job.get("status") == "done" and "result" in job:
        data = job["result"]
        if data.get("scope") == "single":
            res = data["res"]
            c_data = res["Classic (V9.0)"]
            a_data = res["Adaptive (V9.1)"]
            diff_fit = round(a_data["Fitness"] - c_data["Fitness"], 4)
            diff_roi = round(a_data["ROI (%)"] - c_data["ROI (%)"], 1)

            with st.container(border=True):
                winner = "V9.1 Adaptive" if diff_fit >= 0 else "V9.0 Classic"
                st.markdown(f"**🏆 {'Verdict' if fr else 'Winner'} ({data['lig']}) : {winner}** (`{diff_fit:+.4f}` Fitness • `{diff_roi:+.1f}%` ROI)")

                df_comp = pd.DataFrame({
                    "Fitness": [c_data["Fitness"], a_data["Fitness"]],
                    "ROI (%)": [c_data["ROI (%)"], a_data["ROI (%)"]],
                    "Paris" if fr else "Bets": [c_data["Paris"], a_data["Paris"]],
                }, index=["Classic (V9.0)", "Adaptive (V9.1)"])
                st.dataframe(df_comp, use_container_width=True)

                if c_data.get("hist_fit") and a_data.get("hist_fit"):
                    st.caption("📈 Évolution de la Fitness par génération (Courbe)" if fr else "📈 Fitness Evolution per Generation")
                    df_curve_fit = pd.DataFrame({
                        "Classic (V9.0)": c_data["hist_fit"],
                        "Adaptive (V9.1)": a_data["hist_fit"],
                    })
                    df_curve_fit.index = range(1, len(df_curve_fit) + 1)
                    st.line_chart(df_curve_fit)

                    st.caption("💰 Évolution du ROI (%) par génération (Courbe)" if fr else "💰 ROI (%) Evolution per Generation")
                    df_curve_roi = pd.DataFrame({
                        "Classic (V9.0)": c_data["hist_roi"],
                        "Adaptive (V9.1)": a_data["hist_roi"],
                    })
                    df_curve_roi.index = range(1, len(df_curve_roi) + 1)
                    st.line_chart(df_curve_roi)

                with st.expander("🧬 Voir les 11 gènes optimisés" if fr else "🧬 View 11 optimized genes"):
                    st.write("**Classic (V9.0) :**", c_data["Genes"])
                    st.write("**Adaptive (V9.1) :**", a_data["Genes"])
        else:
            rows = data.get("rows", [])
            with st.container(border=True):
                tot_tested = data["wins_a"] + data["wins_c"]
                winner_glob = "V9.1 Adaptive" if data["avg_fit_a"] >= data["avg_fit_c"] else "V9.0 Classic"
                st.markdown(f"**🌍 {'Verdict Global' if fr else 'Global Verdict'} ({tot_tested} ligues) : {winner_glob}**")

                df_glob = pd.DataFrame({
                    "Ligues gagnées" if fr else "Leagues Won": [data["wins_c"], data["wins_a"]],
                    "Fitness Moyenne" if fr else "Avg Fitness": [data["avg_fit_c"], data["avg_fit_a"]],
                    "ROI Moyen (%)" if fr else "Avg ROI (%)": [data["avg_roi_c"], data["avg_roi_a"]],
                }, index=["Classic (V9.0)", "Adaptive (V9.1)"])
                st.dataframe(df_glob, use_container_width=True)

                if rows:
                    df_all = pd.DataFrame(rows)
                    st.caption("📈 Courbe comparative du ROI (%) sur les 37 ligues" if fr else "📈 Comparative ROI (%) Curve across all leagues")
                    st.line_chart(df_all.set_index("Ligue")[["ROI V9.0 (%)", "ROI V9.1 (%)"]])

                    st.caption("📋 Détail complet par championnat" if fr else "📋 Full Breakdown by League")
                    st.dataframe(df_all, use_container_width=True, hide_index=True)

def _render_genesis_benchmark(db: dict, cdf, has_c: bool, fr: bool, jobs: dict):
    job = jobs.get("genesis_ab_bench")

    with st.container(border=True):
        st.markdown(f"**{'🧬 Comparatif Genesis : V9.0 Classic vs V9.1 Adaptive' if fr else '🧬 Genesis Benchmark: V9.0 Classic vs V9.1 Adaptive'}**")
        st.caption("Exécution en tâche de fond avec suivi en temps réel : vous pouvez changer d'onglet pendant le calcul." if fr else "Background execution with live progress: you can switch tabs while running.")

        scope_opts = [
            "🎯 1 Championnat ciblé" if fr else "🎯 1 Target League",
            f"🌍 Toutes les ligues ({len(CHAMPIONNATS)})" if fr else f"🌍 All Leagues ({len(CHAMPIONNATS)})",
        ]
        scope_sel = st.radio("Périmètre" if fr else "Scope", scope_opts, horizontal=True, key="bench_scope")
        is_all = scope_sel.startswith("🌍")

        lig = ""
        if not is_all:
            c_opt = "📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)"
            opts = ([c_opt] if has_c else []) + list(CHAMPIONNATS.keys())
            lig = st.selectbox("🏟️ Championnat cible" if fr else "🏟️ Target League", opts, key="bench_lig")

        c1, c2 = st.columns(2)
        n_pop = c1.slider("👥 Population" if fr else "👥 Population", 20, 60, 35 if is_all else 45, step=5, key="bench_pop")
        n_gen = c2.slider("🔄 Générations" if fr else "🔄 Generations", 15, 50, 25 if is_all else 35, step=5, key="bench_gen")

        is_running = isinstance(job, dict) and job.get("status") == "running"
        btn_lbl = "⏳ Tâche de fond en cours..." if is_running else ("🚀 Lancer le Benchmark en tâche de fond" if fr else "🚀 Run Background Benchmark")

        if st.button(btn_lbl, type="primary", use_container_width=True, disabled=is_running):
            new_job = {"status": "running", "pct": 2, "txt": "⏳ Initialisation du benchmark..." if fr else "⏳ Initializing benchmark...", "t0": time.time()}
            jobs["genesis_ab_bench"] = new_job
            meta_copy = dict(db.get("_v4_meta", {}))
            t_bg = threading.Thread(
                target=_run_bench_bg_worker,
                            args=(new_job, "all" if is_all else "single", lig, cdf, n_pop, n_gen, meta_copy),
                daemon=True,
            )
            t_bg.start()
            st.rerun()

    _render_bench_live_status(fr, jobs)

def render_backtest(user=None):
    fr, db, jobs = (get_lang() == "fr"), load_db(), _bg_jobs()
    is_admin = (str(user).lower() == "frexitony")

    st.subheader("📊 Simulation & Arène IA" if fr else "📊 Backtest & AI Arena")
    st.caption("Comparez les performances historiques et simulez des duels entre moteurs." if fr else "Compare historical performance and simulate AI duels.")

    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65
    m_duel = "⚔️ Duel IA" if fr else "⚔️ AI Duel"
    m_tour = "🏟️ Tournoi" if fr else "🏟️ Tournament"
    m_top = "🏆 Top 10"
    m_bench = "🧬 Benchmark"
    m_csv = "🧠 Données" if fr else "🧠 CSV"

    bt_modes = [m_duel, m_tour, m_top] + ([m_bench] if is_admin else []) + ([m_csv] if has_c else [])

    mode = st.segmented_control("Mode", bt_modes, default=st.session_state.get("bt_mode", m_duel) if st.session_state.get("bt_mode") in bt_modes else m_duel, label_visibility="collapsed", selection_mode="single", width="stretch", key="bt_mode_seg") or m_duel
    st.session_state["bt_mode"] = mode

    if mode == m_top:
        importlib.reload(bt_top10)
        bt_top10.render_top10(db, fr)
        return
    if mode == m_tour:
        render_tournoi(db, jobs)
        return
    if mode == m_bench and is_admin:
        _render_genesis_benchmark(db, cdf, has_c, fr, jobs)
        return
    render_arena(db, jobs, cdf, has_c, mode, m_csv, fr)

def selftest(db: dict, user: str, fr: bool):
    return ("📊 SelfTest Simulation" if fr else "📊 Backtest SelfTest", isinstance(db.get("_v4_meta", {}), dict) and len(LIGUES_EU) >= 8, f"{len(LIGUES_EU)} ligues EU")
    

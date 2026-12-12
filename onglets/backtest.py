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

def _render_genesis_benchmark(db: dict, cdf, has_c: bool, fr: bool):
    with st.container(border=True):
        st.markdown(f"**{'🧬 Comparatif Genesis : V9.0 Classic vs V9.1 Adaptive' if fr else '🧬 Genesis Benchmark: V9.0 Classic vs V9.1 Adaptive'}**")
        st.caption("Teste les deux algorithmes d'évolution sur exactement les mêmes matchs et la même population initiale." if fr else "Tests both evolution algorithms on the exact same matches and initial population.")

        c_opt = "📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)"
        opts = ([c_opt] if has_c else []) + list(CHAMPIONNATS.keys())
        lig = st.selectbox("🏟️ Championnat cible" if fr else "🏟️ Target League", opts, key="bench_lig")

        c1, c2 = st.columns(2)
        n_pop = c1.slider("👥 Population" if fr else "👥 Population", 25, 60, 45, step=5, key="bench_pop")
        n_gen = c2.slider("🔄 Générations" if fr else "🔄 Generations", 15, 50, 35, step=5, key="bench_gen")

        if st.button("🚀 Lancer le Benchmark V9.0 vs V9.1" if fr else "🚀 Run V9.0 vs V9.1 Benchmark", type="primary", use_container_width=True):
            with st.spinner("Évolution comparée en cours..." if fr else "Running comparative evolution..."):
                is_c = lig.startswith("📂")
                df_target = cdf.copy() if is_c else fetch_odds_df(CHAMPIONNATS[lig])
                meta_key = "CUSTOM_CSV" if is_c else lig
                meta = db.get("_v4_meta", {})
                seed_g = meta.get(meta_key, {}).get("genesis_genes")
                migrants = meta.get("_v9_migrants", [])

                res = run_ab_benchmark(df_target, seed_genes=seed_g, migrant_pool=migrants, n_pop=n_pop, n_gen=n_gen)
                st.session_state["last_ab_bench"] = {"lig": lig, "res": res}

    bench = st.session_state.get("last_ab_bench")
    if isinstance(bench, dict) and "res" in bench:
        res = bench["res"]
        c_data = res["Classic (V9.0)"]
        a_data = res["Adaptive (V9.1)"]
        diff_fit = round(a_data["Fitness"] - c_data["Fitness"], 4)
        diff_roi = round(a_data["ROI (%)"] - c_data["ROI (%)"], 1)

        with st.container(border=True):
            winner = "V9.1 Adaptive" if diff_fit >= 0 else "V9.0 Classic"
            st.markdown(f"**🏆 {'Verdict' if fr else 'Winner'} ({bench['lig']}) : {winner}** (`{diff_fit:+.4f}` Fitness • `{diff_roi:+.1f}%` ROI)")

            df_comp = pd.DataFrame({
                "Fitness": [c_data["Fitness"], a_data["Fitness"]],
                "ROI (%)": [c_data["ROI (%)"], a_data["ROI (%)"]],
                "Paris" if fr else "Bets": [c_data["Paris"], a_data["Paris"]],
            }, index=["Classic (V9.0)", "Adaptive (V9.1)"])

            st.dataframe(df_comp, use_container_width=True)

            col1, col2 = st.columns(2)
            with col1:
                st.caption("📈 Score Fitness")
                st.bar_chart(df_comp[["Fitness"]])
            with col2:
                st.caption("💰 ROI (%)")
                st.bar_chart(df_comp[["ROI (%)"]])

            with st.expander("🧬 Voir les 11 gènes optimisés" if fr else "🧬 View 11 optimized genes"):
                st.write("**Classic (V9.0) :**", c_data["Genes"])
                st.write("**Adaptive (V9.1) :**", a_data["Genes"])

def render_backtest():
    fr, db, jobs = (get_lang() == "fr"), load_db(), _bg_jobs()
    st.subheader("📊 Simulation & Arène IA" if fr else "📊 Backtest & AI Arena")
    st.caption("Comparez les performances historiques et simulez des duels entre moteurs." if fr else "Compare historical performance and simulate AI duels.")

    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65
    m_duel = "⚔️ Duel IA" if fr else "⚔️ AI Duel"
    m_tour = "🏟️ Tournoi" if fr else "🏟️ Tournament"
    m_top = "🏆 Top 10"
    m_bench = "🧬 Benchmark"
    m_csv = "🧠 Données" if fr else "🧠 CSV"
    bt_modes = [m_duel, m_tour, m_top, m_bench] + ([m_csv] if has_c else [])

    mode = st.segmented_control("Mode", bt_modes, default=st.session_state.get("bt_mode", m_duel) if st.session_state.get("bt_mode") in bt_modes else m_duel, label_visibility="collapsed", selection_mode="single", width="stretch", key="bt_mode_seg") or m_duel
    st.session_state["bt_mode"] = mode

    if mode == m_top:
        importlib.reload(bt_top10)
        bt_top10.render_top10(db, fr)
        return
    if mode == m_tour:
        render_tournoi(db, jobs)
        return
    if mode == m_bench:
        _render_genesis_benchmark(db, cdf, has_c, fr)
        return
    render_arena(db, jobs, cdf, has_c, mode, m_csv, fr)

def selftest(db: dict, user: str, fr: bool):
    return ("📊 SelfTest Simulation" if fr else "📊 Backtest SelfTest", isinstance(db.get("_v4_meta", {}), dict) and len(LIGUES_EU) >= 8, f"{len(LIGUES_EU)} ligues EU")
    

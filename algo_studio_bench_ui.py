import pandas as pd
import streamlit as st
from algo_studio_csv import load_benchmark_leagues
from algo_studio_engines import ENGINE_CHOICES, eval_system_engine_on_dfs
from algo_studio_steps import pick_no_kb

_BENCH_TBL_CSS = """
<style>
.ss-bench-wrap { width: 100%; overflow-x: auto; margin: 8px 0 4px 0; border-radius: 10px; border: 1px solid rgba(148,163,184,0.2); background: rgba(15,23,42,0.55); }
.ss-bench-wrap table { width: 100%; border-collapse: collapse; font-size: 12px; color: #e2e8f0; }
.ss-bench-wrap th { background: rgba(30,41,59,0.9); color: #94a3b8; font-weight: 600; text-align: left; padding: 7px 8px; border-bottom: 1px solid rgba(148,163,184,0.2); white-space: nowrap; }
.ss-bench-wrap td { padding: 7px 8px; border-bottom: 1px solid rgba(148,163,184,0.1); white-space: nowrap; }
.ss-bench-wrap tr:last-child td { border-bottom: none; }
</style>
"""

def render_engine_bench(db: dict, fr: bool):
    with st.expander("🏟️ Banc d'essai des moteurs IA" if fr else "🏟️ AI Engines Test Bench", expanded=False):
        st.caption(
            "Choisis un algorithme calibré la nuit pour le tester sur le même Échantillon A."
            if fr else
            "Pick a nightly calibrated engine to benchmark on the exact same Sample A."
        )
        lbl_to_key = {v: k for k, v in ENGINE_CHOICES.items()}
        sel_lbl = pick_no_kb("🤖 Moteur à tester" if fr else "🤖 Engine to test", list(lbl_to_key.keys()), "st_bench_engine_sel")
        sel_key = lbl_to_key[sel_lbl]

        c_run, c_clr = st.columns([3, 1])
        run_one = c_run.button(f"🧪 Tester {sel_lbl} sur A" if fr else f"🧪 Test {sel_lbl} on A", key="btn_bench_single", type="primary", use_container_width=True)
        clr_res = c_clr.button("🧹 Vider" if fr else "🧹 Clear", key="btn_bench_clear", use_container_width=True)

        if clr_res:
            st.session_state.pop("_st_engine_bench_res", None)
            st.rerun()

        if run_one:
            prog = st.progress(0.15, text="📥 Chargement de l'Échantillon A..." if fr else "📥 Loading Sample A...")
            keys_a = list(st.session_state.get("st_sample_a_keys") or [])
            dfs_a, lbl_a = load_benchmark_leagues(4, fixed_keys=keys_a if keys_a else None)
            if dfs_a:
                st.session_state["st_sample_a_keys"] = list(dfs_a.keys())
                prog.progress(0.55, text=f"⚙️ Évaluation de {sel_lbl}..." if fr else f"⚙️ Evaluating {sel_lbl}...")
                res_one = eval_system_engine_on_dfs(db, sel_key, dfs_a)
                prog.progress(1.0, text="✅ Terminé !" if fr else "✅ Done!")

                prev = st.session_state.get("_st_engine_bench_res")
                if isinstance(prev, tuple) and prev[0] == lbl_a and isinstance(prev[1], list):
                    merged = [r for r in prev[1] if r.get("kind") != sel_key] + [res_one]
                else:
                    merged = [res_one]
                st.session_state["_st_engine_bench_res"] = (lbl_a, merged)
                prog.empty()
            else:
                prog.empty()
                st.warning("Impossible de charger l'Échantillon A." if fr else "Could not load Sample A.")

        bench_res = st.session_state.get("_st_engine_bench_res")
        if isinstance(bench_res, tuple) and bench_res[1]:
            lbl_a, rows = bench_res
            st.caption(f"🎯 **Terrain A :** {lbl_a}")
            df_b = pd.DataFrame([
                {
                    "Moteur" if fr else "Engine": r["label"],
                    "/20": f"{r['note_20']:.1f}",
                    "Paris" if fr else "Bets": r["paris"],
                    "ROI": f"{r['roi']:+.1f}%",
                    "Gain": f"{r['gain']:+.2f}€",
                }
                for r in sorted(rows, key=lambda x: (x["roi"], x["note_20"]), reverse=True)
            ])
            html_tbl = df_b.to_html(index=False, border=0)
            st.markdown(f"{_BENCH_TBL_CSS}<div class='ss-bench-wrap'>{html_tbl}</div>", unsafe_allow_html=True)

import pandas as pd
import streamlit as st
from algo_studio_csv import load_benchmark_leagues
from algo_studio_engines import ENGINE_CHOICES, eval_system_engine_on_dfs
from algo_studio_metrics import compute_model_grade_20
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

def _my_lab_row(fr: bool) -> dict | None:
    last_bk = st.session_state.get("st_last_bk")
    if not isinstance(last_bk, tuple) or len(last_bk) != 2 or not isinstance(last_bk[1], dict):
        return None
    m_name, bkr = last_bk
    valid_m = int(bkr.get("valid_matches", 0) or 0)
    cu = bkr.get("custom")
    if valid_m <= 0 or not isinstance(cu, dict):
        return None
    note = compute_model_grade_20(cu, valid_m)
    lbl_prefix = "🧬 " if not str(m_name).startswith("🧬") else ""
    return {
        "kind": "__my_lab__",
        "label": f"{lbl_prefix}{m_name}",
        "note_20": float(note),
        "paris": int(cu.get("paris", 0)),
        "wr": float(cu.get("wr", 0.0)),
        "roi": float(cu.get("roi", 0.0)),
        "roi_oos": cu.get("roi_oos"),
        "gain": float(cu.get("gain", 0.0)),
    }

def render_engine_bench(db: dict, fr: bool, expanded: bool = False):
    title = "⚔️ Comparer avec les moteurs de l'app (sur A)" if fr else "⚔️ Compare with App Engines (on A)"
    with st.expander(title, expanded=expanded):
        st.caption(
            "Confronte ton modèle du laboratoire à n'importe quelle IA de l'application sur le **même Échantillon A**."
            if fr else
            "Benchmark your lab model against any app AI engine on the **exact same Sample A**."
        )
        lbl_to_key = {v: k for k, v in ENGINE_CHOICES.items()}
        sel_lbl = pick_no_kb("🤖 Moteur à comparer" if fr else "🤖 Engine to compare", list(lbl_to_key.keys()), "st_bench_engine_sel")
        sel_key = lbl_to_key[sel_lbl]

        c_run, c_clr = st.columns([3, 1])
        run_one = c_run.button(f"⚔️ Comparer {sel_lbl}" if fr else f"⚔️ Compare {sel_lbl}", key="btn_bench_single", type="primary", use_container_width=True)
        clr_res = c_clr.button("🧹 Vider" if fr else "🧹 Clear", key="btn_bench_clear", use_container_width=True)

        if clr_res:
            st.session_state.pop("_st_engine_bench_res", None)
            st.session_state["_st_need_draft_save"] = True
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
                st.session_state["_st_need_draft_save"] = True
                prog.empty()
            else:
                prog.empty()
                st.warning("Impossible de charger l'Échantillon A." if fr else "Could not load Sample A.")

        bench_res = st.session_state.get("_st_engine_bench_res")
        my_row = _my_lab_row(fr)
        if isinstance(bench_res, tuple) and bench_res[1]:
            lbl_a, rows = bench_res
            all_rows = ([my_row] if my_row else []) + [r for r in rows if r.get("kind") != "__my_lab__"]
            st.caption(f"🎯 **Terrain A :** {lbl_a}")
            df_b = pd.DataFrame([
                {
                    "Moteur" if fr else "Engine": r["label"],
                    "/20": f"{r['note_20']:.1f}",
                    "Paris" if fr else "Bets": r["paris"],
                    "%": f"{r.get('wr', 0.0):.0f}%",
                    "ROI": f"{r['roi']:+.1f}%",
                    "OOS": f"{float(r['roi_oos']):+.1f}%" if r.get("roi_oos") is not None else "—",
                    "Gain": f"{r['gain']:+.2f}€",
                }
                for r in sorted(all_rows, key=lambda x: (x["note_20"], x["roi"]), reverse=True)
            ])
            html_tbl = df_b.to_html(index=False, border=0)
            st.markdown(f"{_BENCH_TBL_CSS}<div class='ss-bench-wrap'>{html_tbl}</div>", unsafe_allow_html=True)

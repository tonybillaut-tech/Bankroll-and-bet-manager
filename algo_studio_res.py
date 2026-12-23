import streamlit as st
import pandas as pd
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_csv import load_benchmark_leagues
from algo_studio_engines import ENGINE_CHOICES, eval_system_engine_on_dfs
from algo_studio_io import persist_custom_algos, render_json_box
from algo_studio_evo import archive_version_before_save, render_rollback_box
from algo_studio_metrics import attach_eval_metrics, compute_model_grade_20, render_before_after_table, render_bk_svg_chart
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

def clamp_val(val, lo, hi, default):
    try:
        v = float(val)
        return v if lo <= v <= hi else default
    except (TypeError, ValueError):
        return default

def apply_genes_to_state(g: dict):
    f_code = str(g.get("formula", "hybrid"))
    st.session_state["st_formula"] = f_code if f_code in FORMULA_LABELS else "hybrid"
    st.session_state["st_win"] = int(clamp_val(g.get("window"), 5, 16, 10))
    st.session_state["st_vnd"] = int(clamp_val(round(float(g.get("vnd_weight", 0.6)) * 100), 0, 100, 60))
    st.session_state["st_home"] = clamp_val(g.get("home_boost"), 0.80, 1.50, 1.15)
    st.session_state["st_draw"] = clamp_val(g.get("draw_sens"), 0.70, 1.35, 1.00)
    st.session_state["st_dec"] = clamp_val(g.get("decay"), 0.85, 1.00, 0.94)
    st.session_state["st_minp"] = clamp_val(g.get("min_prob"), 45.0, 65.0, 50.0)

def reset_studio_fields(fr: bool):
    st.session_state["_st_loaded_name"] = ""
    st.session_state["st_algo_name"] = "Mon Modèle #1" if fr else "My Model #1"
    apply_genes_to_state(DEFAULT_GENES)

def _render_engine_bench(db: dict, fr: bool):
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

def render_studio_results_and_actions(db: dict, ukey: str, saved_algos: dict, algo_name: str, genes_cur: dict, sub_save: bool, opt_new: str, fr: bool):
    if isinstance(st.session_state.get("st_last_bk"), tuple):
        m_nm, bkr = st.session_state["st_last_bk"]
        with st.container(border=True):
            valid_m = int((bkr or {}).get("valid_matches", 0) or 0)
            if not bkr or valid_m == 0:
                st.info("Aucun match terminé trouvé pour l'évaluation." if fr else "No settled matches found for evaluation.")
            elif bkr.get("is_sample_a"):
                g_cu = compute_model_grade_20(bkr["custom"], valid_m)
                cu = bkr["custom"]
                st.caption(f"🧪 **Échantillon A ({bkr.get('sample_label', '')})** • {valid_m} matchs évalués")
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Note /20", f"{g_cu:.1f}")
                c2.metric("Paris" if fr else "Bets", f"{cu['paris']}")
                c3.metric("Réussite" if fr else "Win Rate", f"{cu['wr']:.1f}%")
                c4.metric("ROI", f"{cu['roi']:+.1f}%", f"{cu['gain']:+.2f} €")
                render_before_after_table(st.session_state.get("st_bk_baseline"), bkr, valid_m, g_cu, fr)
            else:
                g_cu = compute_model_grade_20(bkr["custom"], valid_m)
                g_t1 = compute_model_grade_20(bkr["tony1"], valid_m)
                g_v4 = compute_model_grade_20(bkr["v4"], valid_m)
                st.caption(f"📋 **{'Duel sur tes' if fr else 'Benchmark on your'} {valid_m} {'derniers matchs réels' if fr else 'latest real matches'}**")
                df_cmp = pd.DataFrame([
                    {"Modèle" if fr else "Model": f"🛠️ {m_nm}", "Note /20" if fr else "Score /20": f"{g_cu:.1f}", "Paris" if fr else "Bets": bkr["custom"]["paris"], "%": f"{bkr['custom']['wr']:.0f}%", "ROI (%)": bkr["custom"]["roi"], "Gain (€)": bkr["custom"]["gain"]},
                    {"Modèle" if fr else "Model": "📐 Tony (v1)", "Note /20" if fr else "Score /20": f"{g_t1:.1f}", "Paris" if fr else "Bets": bkr["tony1"]["paris"], "%": f"{bkr['tony1']['wr']:.0f}%", "ROI (%)": bkr["tony1"]["roi"], "Gain (€)": bkr["tony1"]["gain"]},
                    {"Modèle" if fr else "Model": "🤖 V4 Méta-IA", "Note /20" if fr else "Score /20": f"{g_v4:.1f}", "Paris" if fr else "Bets": bkr["v4"]["paris"], "%": f"{bkr['v4']['wr']:.0f}%", "ROI (%)": bkr["v4"]["roi"], "Gain (€)": bkr["v4"]["gain"]},
                ]).sort_values(by=["Gain (€)", "Note /20" if fr else "Score /20"], ascending=False)
                st.dataframe(df_cmp, use_container_width=True, hide_index=True)
                render_bk_svg_chart(m_nm, bkr)
                render_before_after_table(st.session_state.get("st_bk_baseline"), bkr, valid_m, g_cu, fr)

    _render_engine_bench(db, fr)

    if isinstance(st.session_state.get("st_last_bt"), tuple):
        lg_b, rb = st.session_state["st_last_bt"]
        with st.container(border=True):
            st.caption(f"📊 **{'Résultat entraînement' if fr else 'Training result'} : {lg_b}**")
            m1, m2, m3 = st.columns(3)
            m1.metric("Paris" if fr else "Bets", f"{rb['paris']}")
            m2.metric("Réussite" if fr else "Win Rate", f"{rb['wr']:.1f}%")
            m3.metric("ROI / Gain" if fr else "ROI / Profit", f"{rb['roi']:+.1f}%", f"{rb['gain']:+.2f} €")

    if sub_save:
        if not algo_name:
            st.warning("⚠️ Donne un nom à ton algorithme." if fr else "⚠️ Please name your algorithm.")
        else:
            genes_to_save = attach_eval_metrics(genes_cur, saved_algos, algo_name)
            archive_version_before_save(ukey, saved_algos, algo_name, genes_to_save)
            saved_algos[algo_name] = genes_to_save
            st.session_state["_st_loaded_name"] = algo_name
            persist_custom_algos(db, ukey, saved_algos)
            st.session_state["_st_flash"] = f"✅ Algorithme **{algo_name}** enregistré !" if fr else f"✅ Algorithm **{algo_name}** saved!"
            st.rerun()

    render_rollback_box(db, ukey, saved_algos, algo_name, apply_genes_to_state, fr)

    if algo_name in saved_algos:
        def _on_del_click():
            saved_algos.pop(algo_name, None)
            reset_studio_fields(fr)
            st.session_state["st_edit_sel"] = opt_new
            persist_custom_algos(db, ukey, saved_algos)

        st.button("🗑️ Supprimer ce modèle" if fr else "🗑️ Delete this model", use_container_width=True, key="st_btn_del", on_click=_on_del_click)



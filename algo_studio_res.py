import streamlit as st
import pandas as pd
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_bench_ui import render_engine_bench
from algo_studio_io import clear_studio_draft, persist_custom_algos, render_json_box
from algo_studio_evo import archive_version_before_save, render_rollback_box
from algo_studio_metrics import attach_eval_metrics, compute_model_grade_20, render_before_after_table, render_bk_svg_chart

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

def _render_eval_card(m_nm: str, bkr: dict, baseline: dict | None, show_compare: bool, fr: bool):
    with st.container(border=True):
        valid_m = int((bkr or {}).get("valid_matches", 0) or 0)
        if not bkr or valid_m == 0:
            st.info("Aucun match terminé trouvé pour l'évaluation." if fr else "No settled matches found for evaluation.")
            return
        g_cu = compute_model_grade_20(bkr["custom"], valid_m)
        if bkr.get("is_sample_a"):
            cu = bkr["custom"]
            tag_et = ("Validation Après (Ét. 3)" if show_compare else "Point de départ Avant (Ét. 1)") if fr else ("After Validation (Step 3)" if show_compare else "Before Baseline (Step 1)")
            st.caption(f"🧪 **{tag_et} • Échantillon A ({bkr.get('sample_label', '')})** • {valid_m} matchs")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Note /20", f"{g_cu:.1f}")
            c2.metric("Paris" if fr else "Bets", f"{cu['paris']}")
            c3.metric("Réussite" if fr else "Win Rate", f"{cu['wr']:.1f}%")
            c4.metric("ROI", f"{cu['roi']:+.1f}%", f"{cu['gain']:+.2f} €")
            if show_compare:
                render_before_after_table(baseline, bkr, valid_m, g_cu, fr)
        else:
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
            if show_compare:
                render_before_after_table(baseline, bkr, valid_m, g_cu, fr)

def render_studio_results_and_actions(db: dict, ukey: str, saved_algos: dict, algo_name: str, genes_cur: dict, sub_save: bool, opt_new: str, fr: bool):
    baseline = st.session_state.get("st_bk_baseline")
    last_bk = st.session_state.get("st_last_bk")

    if isinstance(last_bk, tuple):
        _render_eval_card(last_bk[0], last_bk[1], baseline, show_compare=True, fr=fr)
    elif isinstance(baseline, dict):
        _render_eval_card(algo_name or "Modèle", baseline, None, show_compare=False, fr=fr)

    render_engine_bench(db, fr)

    if isinstance(st.session_state.get("st_last_bt"), tuple):
        lg_b, rb = st.session_state["st_last_bt"]
        with st.container(border=True):
            st.caption(f"📊 **{'Résultat entraînement (Ét. 2)' if fr else 'Training result (Step 2)'} : {lg_b}**")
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
            clear_studio_draft(db, ukey)
            persist_custom_algos(db, ukey, saved_algos)

        st.button("🗑️ Supprimer ce modèle" if fr else "🗑️ Delete this model", use_container_width=True, key="st_btn_del", on_click=_on_del_click)

    render_json_box(db, ukey, saved_algos, algo_name, genes_cur, fr)

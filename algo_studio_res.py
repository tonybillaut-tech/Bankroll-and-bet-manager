import streamlit as st
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_bench_ui import render_engine_bench
from algo_studio_io import clear_studio_draft, persist_custom_algos, render_json_box, save_studio_draft
from algo_studio_evo import archive_version_before_save, render_rollback_box
from algo_studio_metrics import attach_eval_metrics, compute_model_grade_20, render_before_after_table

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

def _restart_new_cycle(db: dict, ukey: str, genes_cur: dict, saved_algos: dict, algo_name: str, restore_saved: bool = False):
    for k in ("st_sample_a_keys", "st_bk_baseline", "st_last_bt", "st_last_bk", "_st_engine_bench_res"):
        st.session_state.pop(k, None)
    if restore_saved and algo_name in saved_algos:
        g_base = {**DEFAULT_GENES, **saved_algos[algo_name]}
        apply_genes_to_state(g_base)
        genes_cur = g_base
    st.session_state["st_model_confirmed"] = True
    st.session_state["_st_confirmed_name"] = algo_name
    st.session_state["st_wizard_step"] = 1
    save_studio_draft(db, ukey, genes_cur)

def render_step_summary_and_save(step: int, db: dict, ukey: str, saved_algos: dict, algo_name: str, genes_cur: dict, sub_save: bool, opt_new: str, fr: bool):
    baseline = st.session_state.get("st_bk_baseline")
    last_bt = st.session_state.get("st_last_bt")
    last_bk = st.session_state.get("st_last_bk")

    if step == 1 and isinstance(baseline, dict) and baseline.get("valid_matches", 0) > 0:
        valid_m = int(baseline["valid_matches"])
        g_cu = compute_model_grade_20(baseline["custom"], valid_m)
        cu = baseline["custom"]
        with st.container(border=True):
            st.caption(f"📊 **{'Bilan Étape 1 (Point de départ A)' if fr else 'Step 1 Summary (Baseline A)'}** • {valid_m} matchs")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Note /20", f"{g_cu:.1f}")
            c2.metric("Paris" if fr else "Bets", f"{cu['paris']}")
            c3.metric("Réussite" if fr else "Win Rate", f"{cu['wr']:.1f}%")
            c4.metric("ROI", f"{cu['roi']:+.1f}%", f"{cu['gain']:+.2f} €")
            if st.button("➡️ Passer à l'Étape 2 (Optimisation B)" if fr else "➡️ Next: Step 2 (Optimize B)", key="btn_next_s2", type="primary", use_container_width=True):
                st.session_state["st_wizard_step"] = 2
                save_studio_draft(db, ukey, genes_cur)
                st.rerun()

    elif step == 2 and isinstance(last_bt, tuple):
        lg_b, rb = last_bt
        with st.container(border=True):
            st.caption(f"📊 **{'Bilan Étape 2 (Entraînement B)' if fr else 'Step 2 Summary (Training B)'}** • {lg_b}")
            m1, m2, m3 = st.columns(3)
            m1.metric("Paris" if fr else "Bets", f"{rb['paris']}")
            m2.metric("Réussite" if fr else "Win Rate", f"{rb['wr']:.1f}%")
            m3.metric("ROI / Gain" if fr else "ROI / Profit", f"{rb['roi']:+.1f}%", f"{rb['gain']:+.2f} €")
            if st.button("➡️ Passer à l'Étape 3 (Validation sur A)" if fr else "➡️ Next: Step 3 (Validate on A)", key="btn_next_s3", type="primary", use_container_width=True):
                st.session_state["st_wizard_step"] = 3
                save_studio_draft(db, ukey, genes_cur)
                st.rerun()

    elif step == 3 and isinstance(last_bk, tuple):
        _, bkr = last_bk
        valid_m = int((bkr or {}).get("valid_matches", 0) or 0)
        if valid_m > 0:
            g_cu = compute_model_grade_20(bkr["custom"], valid_m)
            with st.container(border=True):
                st.caption(f"🏁 **{'Bilan Final (Avant vs Après sur A)' if fr else 'Final Summary (Before vs After on A)'}** • {valid_m} matchs")
                render_before_after_table(baseline, bkr, valid_m, g_cu, fr)
                st.divider()
                c_r1, c_r2 = st.columns(2)
                if c_r1.button("🔄 Nouveau cycle (Étape 1)" if fr else "🔄 New cycle (Step 1)", key="btn_restart_cycle", use_container_width=True):
                    _restart_new_cycle(db, ukey, genes_cur, saved_algos, algo_name, restore_saved=True)
                    st.rerun()
                if c_r2.button("🏠 Changer de modèle" if fr else "🏠 Change model", key="btn_back_home_s3", use_container_width=True):
                    clear_studio_draft(db, ukey)
                    for k in ("st_sample_a_keys", "st_bk_baseline", "st_last_bt", "st_last_bk", "st_model_confirmed", "_st_engine_bench_res"):
                        st.session_state.pop(k, None)
                    st.session_state["st_wizard_step"] = 0
                    st.rerun()
            render_engine_bench(db, fr, expanded=True)

    if sub_save and algo_name:
        genes_to_save = attach_eval_metrics(genes_cur, saved_algos, algo_name)
        archive_version_before_save(ukey, saved_algos, algo_name, genes_to_save)
        saved_algos[algo_name] = genes_to_save
        st.session_state["_st_loaded_name"] = algo_name
        persist_custom_algos(db, ukey, saved_algos)
        save_studio_draft(db, ukey, genes_to_save)
        st.session_state["_st_flash"] = (
            f"✅ Modèle **{algo_name}** enregistré ! Consulte tes résultats ci-dessous ou lance un nouveau cycle."
            if fr else
            f"✅ Model **{algo_name}** saved! Review your results below or start a new cycle."
        )
        st.rerun()

    if step == 0:
        render_engine_bench(db, fr, expanded=False)
        with st.expander("⚙️ Gestion avancée (Historique / Import / Export)" if fr else "⚙️ Advanced (Rollback / Import / Export)", expanded=False):
            render_rollback_box(db, ukey, saved_algos, algo_name, apply_genes_to_state, fr)
            if algo_name in saved_algos:
                if st.button("🗑️ Supprimer ce modèle" if fr else "🗑️ Delete model", use_container_width=True, key="st_btn_del"):
                    saved_algos.pop(algo_name, None)
                    reset_studio_fields(fr)
                    st.session_state["st_edit_sel"] = opt_new
                    clear_studio_draft(db, ukey)
                    persist_custom_algos(db, ukey, saved_algos)
                    st.rerun()
            render_json_box(db, ukey, saved_algos, algo_name, genes_cur, fr)

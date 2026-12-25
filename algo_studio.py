import streamlit as st
from algo_studio_bg import (
    finalize_studio_job_if_done,
    is_studio_job_running,
    launch_studio_job,
    poll_studio_job,
)
from algo_studio_evo import render_candidate_banner
from algo_studio_io import restore_studio_draft_if_needed
from algo_studio_model_box import render_model_selector_and_confirm
from algo_studio_res import apply_genes_to_state, render_studio_results_and_actions
from algo_studio_steps import render_workflow_steps

def render_algo_studio(db: dict, ukey: str, u_data: dict, fr: bool):
    st.markdown("### 🧬 Laboratoire IA & Optimisation" if fr else "### 🧬 AI Lab & Auto-Optimization")
    st.caption(
        "Protocole double-aveugle : valide ton modèle, évalue sur A, optimise sur B, puis valide le gain réel sur A."
        if fr else
        "Double-blind protocol: confirm your model, benchmark on A, optimize on B, then validate real gain on A."
    )

    restore_studio_draft_if_needed(u_data, apply_genes_to_state)

    saved_algos = dict(u_data.get("custom_algos") or {})
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        saved_algos.update(st.session_state["_local_custom_algos"])

    if st.session_state.get("_st_flash"):
        st.success(st.session_state.pop("_st_flash"))

    render_candidate_banner(db, ukey, saved_algos, apply_genes_to_state, fr)

    finalize_studio_job_if_done(fr)
    is_running = is_studio_job_running()
    if is_running:
        poll_studio_job(fr)

    algo_name, genes_cur, is_confirmed, opt_new = render_model_selector_and_confirm(db, ukey, saved_algos, is_running, fr)

    act = render_workflow_steps(is_running, fr, model_confirmed=is_confirmed)
    lig_test = act["lig_test"]
    is_sa = act["is_sample_a"]

    if act["sub_bk_init"] and not is_running and is_confirmed:
        launch_studio_job("sa_init" if is_sa else "bk_init", db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()
    elif act["sub_opt"] and not is_running and is_confirmed:
        if lig_test == act["opt_bench_label"]:
            mode_opt, target_lig = "opt_bench", lig_test
        elif lig_test == act["opt_csv_label"]:
            mode_opt, target_lig = "opt_csv", st.session_state.get("st_custom_csv_name", "CSV")
        elif lig_test == act["opt_bk_label"]:
            mode_opt, target_lig = "opt_bk", lig_test
        else:
            mode_opt, target_lig = "opt", lig_test
        launch_studio_job(mode_opt, db, u_data, target_lig, algo_name, genes_cur, fr, use_sample_a=is_sa)
        st.rerun()
    elif act["sub_bk_val"] and not is_running and is_confirmed:
        launch_studio_job("sa_val" if is_sa else "bk_val", db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()

    render_studio_results_and_actions(db, ukey, saved_algos, algo_name, genes_cur, act["sub_save"], opt_new, fr)


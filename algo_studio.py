import streamlit as st
from algo_studio_bg import finalize_studio_job_if_done, is_studio_job_running, launch_studio_job, poll_studio_job
from algo_studio_evo import render_candidate_banner
from algo_studio_io import restore_studio_draft_if_needed, save_studio_draft
from algo_studio_model_box import render_model_selector_and_confirm
from algo_studio_res import apply_genes_to_state, render_step_summary_and_save
from algo_studio_steps import render_active_step_box

def render_algo_studio(db: dict, ukey: str, u_data: dict, fr: bool):
    st.markdown("### 🧬 Laboratoire IA" if fr else "### 🧬 AI Lab")
    restore_studio_draft_if_needed(u_data, apply_genes_to_state)

    saved_algos = dict(u_data.get("custom_algos") or {})
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        saved_algos.update(st.session_state["_local_custom_algos"])

    if st.session_state.get("_st_flash"):
        st.success(st.session_state.pop("_st_flash"))

    finalize_studio_job_if_done(fr)
    is_running = is_studio_job_running()
    if is_running:
        poll_studio_job(fr)

    step = int(st.session_state.get("st_wizard_step", 0))
    if step > 0 and not st.session_state.get("st_model_confirmed"):
        step = 0
        st.session_state["st_wizard_step"] = 0

    # Barre de navigation compacte (1 seule vue active)
    if step > 0:
        c_back, c_prog = st.columns([1, 3], vertical_alignment="center")
        if c_back.button("← Retour" if fr else "← Back", key="btn_wiz_back", disabled=is_running, use_container_width=True):
            st.session_state["st_wizard_step"] = step - 1
            st.rerun()
        c_prog.progress(step / 3.0, text=f"Modèle : **{st.session_state.get('st_algo_name', '')}** • Étape **{step}/3**")

    opt_new = "✨ Nouveau modèle vierge" if fr else "✨ New blank model"
    algo_name = str(st.session_state.get("st_algo_name") or "").strip()
    genes_cur = {}

    if step == 0:
        render_candidate_banner(db, ukey, saved_algos, apply_genes_to_state, fr)
        algo_name, genes_cur, is_confirmed, opt_new = render_model_selector_and_confirm(db, ukey, saved_algos, is_running, fr)
        if is_confirmed:
            st.session_state["st_wizard_step"] = 1
            st.rerun()
        render_step_summary_and_save(0, db, ukey, saved_algos, algo_name, genes_cur, False, opt_new, fr)
        return

    # Reconstruction des gènes courants pour les étapes 1, 2, 3
    from custom_algo import FORMULA_LABELS
    from algo_studio_res import clamp_val
    f_cur = st.session_state.get("st_formula", "hybrid")
    genes_cur = {
        "formula": f_cur if f_cur in FORMULA_LABELS else "hybrid",
        "window": int(clamp_val(st.session_state.get("st_win"), 5, 16, 10)),
        "vnd_weight": round(clamp_val(st.session_state.get("st_vnd"), 0, 100, 60) / 100.0, 2),
        "home_boost": round(clamp_val(st.session_state.get("st_home"), 0.80, 1.50, 1.15), 2),
        "draw_sens": round(clamp_val(st.session_state.get("st_draw"), 0.70, 1.35, 1.00), 2),
        "decay": round(clamp_val(st.session_state.get("st_dec"), 0.85, 1.00, 0.94), 2),
        "min_prob": round(clamp_val(st.session_state.get("st_minp"), 45.0, 65.0, 50.0), 1),
    }
    if st.session_state.pop("_st_need_draft_save", False):
        save_studio_draft(db, ukey, genes_cur)

    act = render_active_step_box(step, is_running, fr)
    lig_test, is_sa = act["lig_test"], act["is_sample_a"]

    if act["sub_bk_init"] and not is_running:
        launch_studio_job("sa_init" if is_sa else "bk_init", db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()
    elif act["sub_opt"] and not is_running:
        mode_opt = "opt_bench" if lig_test == act["opt_bench_label"] else ("opt_csv" if lig_test == act["opt_csv_label"] else ("opt_bk" if lig_test == act["opt_bk_label"] else "opt"))
        target_lig = st.session_state.get("st_custom_csv_name", "CSV") if mode_opt == "opt_csv" else lig_test
        launch_studio_job(mode_opt, db, u_data, target_lig, algo_name, genes_cur, fr, use_sample_a=is_sa)
        st.rerun()
    elif act["sub_bk_val"] and not is_running:
        launch_studio_job("sa_val" if is_sa else "bk_val", db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()

    render_step_summary_and_save(step, db, ukey, saved_algos, algo_name, genes_cur, act["sub_save"], opt_new, fr)


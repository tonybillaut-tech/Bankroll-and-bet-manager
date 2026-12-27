import streamlit as st
from custom_algo import FORMULA_LABELS
from algo_studio_bg import finalize_studio_job_if_done, is_studio_job_running, launch_studio_job, poll_studio_job
from algo_studio_evo import render_candidate_banner
from algo_studio_io import restore_studio_draft_if_needed, save_studio_draft
from algo_studio_model_box import render_model_selector_and_confirm
from algo_studio_res import apply_genes_to_state, clamp_val, render_step_summary_and_save
from algo_studio_steps import render_active_step_box

def render_algo_studio(db: dict, ukey: str, u_data: dict, fr: bool):
    st.markdown("### 🧬 Laboratoire IA" if fr else "### 🧬 AI Lab")
    restore_studio_draft_if_needed(u_data, apply_genes_to_state, ukey=ukey)

    saved_algos = {k: v for k, v in (u_data.get("custom_algos") or {}).items() if k != "__draft__"}
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        saved_algos.update({k: v for k, v in st.session_state["_local_custom_algos"].items() if k != "__draft__"})

    had_flash = bool(st.session_state.get("_st_flash"))
    if had_flash:
        st.success(st.session_state.pop("_st_flash"))

    finalize_studio_job_if_done(fr, ukey=ukey)
    is_running = is_studio_job_running(ukey=ukey)
    if is_running:
        poll_studio_job(fr, ukey=ukey)

    # Restauration automatique du modèle et de l'étape après reconnexion mobile
    if is_running or had_flash or st.session_state.get("_st_need_draft_save"):
        if str(st.session_state.get("st_algo_name") or "").strip():
            st.session_state["st_model_confirmed"] = True
        cur_step = int(st.session_state.get("st_wizard_step", 0))
        if st.session_state.get("_st_need_draft_save") and cur_step < 3:
            if st.session_state.get("st_bk_baseline") is not None and cur_step >= 2:
                st.session_state["st_wizard_step"] = 3
            elif cur_step == 0:
                st.session_state["st_wizard_step"] = 3 if st.session_state.get("st_bk_baseline") is not None else 2

    step = int(st.session_state.get("st_wizard_step", 0))
    if step > 0 and not st.session_state.get("st_model_confirmed"):
        step = 0
        st.session_state["st_wizard_step"] = 0

    if step > 0:
        c_back, c_prog = st.columns([1, 3], vertical_alignment="center")
        if c_back.button("← Retour" if fr else "← Back", key="btn_wiz_back", disabled=is_running, use_container_width=True):
            st.session_state["st_wizard_step"] = step - 1
            st.session_state["_st_need_draft_save"] = True
            st.rerun()
        c_prog.progress(step / 3.0, text=f"Modèle : **{st.session_state.get('st_algo_name', '')}** • Étape **{step}/3**")

    opt_new = "✨ Nouveau modèle vierge" if fr else "✨ New blank model"
    algo_name = str(st.session_state.get("st_algo_name") or "").strip()

    if step == 0:
        render_candidate_banner(db, ukey, saved_algos, apply_genes_to_state, fr)
        algo_name, genes_cur, is_confirmed, opt_new = render_model_selector_and_confirm(db, ukey, saved_algos, is_running, fr)
        if is_confirmed:
            if st.session_state.get("st_bk_baseline") is not None and int(st.session_state.get("st_wizard_step", 0)) >= 2:
                st.session_state["st_wizard_step"] = 3
            elif st.session_state.get("st_bk_baseline") is not None:
                st.session_state["st_wizard_step"] = 2
            else:
                st.session_state["st_wizard_step"] = 1
            save_studio_draft(db, ukey, genes_cur)
            st.rerun()
        render_step_summary_and_save(0, db, ukey, saved_algos, algo_name, genes_cur, False, opt_new, fr)
        if st.session_state.pop("_st_need_draft_save", False):
            save_studio_draft(db, ukey, genes_cur)
        return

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

    act = render_active_step_box(step, is_running, fr)
    lig_test, is_sa = act["lig_test"], act["is_sample_a"]

    if act["sub_bk_init"] and not is_running:
        launch_studio_job("sa_init" if is_sa else "bk_init", db, u_data, lig_test, algo_name, genes_cur, fr, ukey=ukey)
        st.rerun()
    elif act["sub_opt"] and not is_running:
        mode_opt = "opt_bench" if lig_test == act["opt_bench_label"] else ("opt_csv" if lig_test == act["opt_csv_label"] else ("opt_bk" if lig_test == act["opt_bk_label"] else "opt"))
        target_lig = st.session_state.get("st_custom_csv_name", "CSV") if mode_opt == "opt_csv" else lig_test
        launch_studio_job(mode_opt, db, u_data, target_lig, algo_name, genes_cur, fr, use_sample_a=is_sa, ukey=ukey)
        st.rerun()
    elif act["sub_bk_val"] and not is_running:
        launch_studio_job("sa_val" if is_sa else "bk_val", db, u_data, lig_test, algo_name, genes_cur, fr, ukey=ukey)
        st.rerun()

    render_step_summary_and_save(step, db, ukey, saved_algos, algo_name, genes_cur, act["sub_save"], opt_new, fr)

    if st.session_state.pop("_st_need_draft_save", False):
        save_studio_draft(db, ukey, genes_cur)

import streamlit as st
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_bg import (
    finalize_studio_job_if_done,
    is_studio_job_running,
    launch_studio_job,
    poll_studio_job,
)
from algo_studio_evo import render_candidate_banner
from algo_studio_io import clear_studio_draft, restore_studio_draft_if_needed, save_studio_draft
from algo_studio_res import clamp_val, apply_genes_to_state, reset_studio_fields, render_studio_results_and_actions
from algo_studio_steps import pick_no_kb, render_workflow_steps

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

    opt_new = "✨ Nouveau modèle vierge" if fr else "✨ New blank model"
    c_sel, c_new = st.columns([3, 1], vertical_alignment="bottom")
    with c_sel:
        sel_edit = pick_no_kb(f"📂 {'Mes modèles' if fr else 'My models'} ({len(saved_algos)})", [opt_new] + list(saved_algos.keys()), "st_edit_sel")

    def _reset_workflow():
        st.session_state["st_model_confirmed"] = False
        st.session_state.pop("st_sample_a_keys", None)
        st.session_state.pop("st_bk_baseline", None)
        st.session_state.pop("st_last_bk", None)
        st.session_state.pop("st_last_bt", None)

    def _on_new_click():
        reset_studio_fields(fr)
        st.session_state["st_edit_sel"] = opt_new
        _reset_workflow()
        clear_studio_draft(db, ukey)

    c_new.button("➕ Nouveau" if fr else "➕ New", use_container_width=True, key="st_btn_new", on_click=_on_new_click)

    if sel_edit in saved_algos and st.session_state.get("_st_loaded_name") != sel_edit:
        st.session_state["_st_loaded_name"] = sel_edit
        st.session_state["st_algo_name"] = sel_edit
        _reset_workflow()
        apply_genes_to_state({**DEFAULT_GENES, **saved_algos[sel_edit]})
    elif sel_edit == opt_new and st.session_state.get("_st_loaded_name"):
        reset_studio_fields(fr)
        _reset_workflow()

    f_cur = st.session_state.get("st_formula", "hybrid")
    if f_cur not in FORMULA_LABELS:
        f_cur = "hybrid"
        st.session_state["st_formula"] = f_cur

    genes_cur = {
        "formula": f_cur,
        "window": int(clamp_val(st.session_state.get("st_win"), 5, 16, 10)),
        "vnd_weight": round(clamp_val(st.session_state.get("st_vnd"), 0, 100, 60) / 100.0, 2),
        "home_boost": round(clamp_val(st.session_state.get("st_home"), 0.80, 1.50, 1.15), 2),
        "draw_sens": round(clamp_val(st.session_state.get("st_draw"), 0.70, 1.35, 1.00), 2),
        "decay": round(clamp_val(st.session_state.get("st_dec"), 0.85, 1.00, 0.94), 2),
        "min_prob": round(clamp_val(st.session_state.get("st_minp"), 45.0, 65.0, 50.0), 1),
    }

    if st.session_state.pop("_st_need_draft_save", False):
        save_studio_draft(db, ukey, genes_cur)

    is_confirmed = bool(st.session_state.get("st_model_confirmed"))
    confirmed_name = str(st.session_state.get("_st_confirmed_name") or "")

    with st.container(border=True):
        algo_name_in = st.text_input(
            "🏷️ Nom du modèle à optimiser" if fr else "🏷️ Model name to optimize",
            value=st.session_state.get("st_algo_name", "Mon Modèle #1" if fr else "My Model #1"),
            disabled=is_running,
        )
        algo_name = str(algo_name_in or "").strip()
        st.session_state["st_algo_name"] = algo_name

        # Si l'utilisateur modifie le nom après validation, on redemande confirmation
        if is_confirmed and algo_name != confirmed_name:
            is_confirmed = False
            st.session_state["st_model_confirmed"] = False

        f_lbl = FORMULA_LABELS.get(f_cur, "⚖️ Hybride Linéaire")
        st.caption(
            f"🧬 **ADN actif :** {f_lbl} • Fenêtre **{genes_cur['window']}m** • Seuil **{genes_cur['min_prob']:.0f}%**"
            if fr else
            f"🧬 **Active DNA:** {f_lbl} • Window **{genes_cur['window']}m** • Threshold **{genes_cur['min_prob']:.0f}%**"
        )

        if is_confirmed:
            c_ok, c_chg = st.columns([3, 1], vertical_alignment="center")
            c_ok.success(f"✅ Modèle **{algo_name}** validé pour le protocole." if fr else f"✅ Model **{algo_name}** confirmed for protocol.")
            if c_chg.button("✏️ Modifier" if fr else "✏️ Change", key="btn_unconfirm_model", disabled=is_running, use_container_width=True):
                _reset_workflow()
                st.rerun()
        else:
            if st.button(
                "✅ Valider ce modèle avant l'Étape 1" if fr else "✅ Confirm this model before Step 1",
                key="btn_confirm_model",
                type="primary",
                disabled=is_running or not algo_name,
                use_container_width=True,
            ):
                st.session_state["st_model_confirmed"] = True
                st.session_state["_st_confirmed_name"] = algo_name
                save_studio_draft(db, ukey, genes_cur)
                st.rerun()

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

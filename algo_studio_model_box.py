import streamlit as st
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_io import clear_studio_draft, save_studio_draft
from algo_studio_res import clamp_val, apply_genes_to_state, reset_studio_fields
from algo_studio_steps import pick_no_kb

def reset_studio_workflow():
    st.session_state["st_model_confirmed"] = False
    for k in ("st_sample_a_keys", "st_bk_baseline", "st_last_bk", "st_last_bt"):
        st.session_state.pop(k, None)

def render_model_selector_and_confirm(db: dict, ukey: str, saved_algos: dict, is_running: bool, fr: bool) -> tuple[str, dict, bool, str]:
    opt_new = "✨ Nouveau modèle vierge" if fr else "✨ New blank model"
    opts = list(saved_algos.keys()) + [opt_new] if saved_algos else [opt_new]

    # Pré-sélectionne le dernier modèle actif ou le 1er modèle enregistré au lieu d'un modèle vierge
    if "st_edit_sel" not in st.session_state or st.session_state["st_edit_sel"] not in opts:
        last_nm = st.session_state.get("st_algo_name")
        st.session_state["st_edit_sel"] = last_nm if (last_nm in saved_algos) else opts[0]

    c_sel, c_new = st.columns([3, 1], vertical_alignment="bottom")
    with c_sel:
        sel_edit = pick_no_kb(f"📂 {'Mes modèles' if fr else 'My models'} ({len(saved_algos)})", opts, "st_edit_sel")

    def _on_new_click():
        reset_studio_fields(fr)
        st.session_state["st_edit_sel"] = opt_new
        reset_studio_workflow()
        clear_studio_draft(db, ukey)

    c_new.button("➕ Nouveau" if fr else "➕ New", use_container_width=True, key="st_btn_new", on_click=_on_new_click)

    if sel_edit in saved_algos and st.session_state.get("_st_loaded_name") != sel_edit:
        prev_loaded = st.session_state.get("_st_loaded_name", "")
        st.session_state["_st_loaded_name"] = sel_edit
        st.session_state["st_algo_name"] = sel_edit
        # Ne réinitialise le workflow que si on change réellement d'un modèle à un autre
        if prev_loaded and prev_loaded != sel_edit:
            reset_studio_workflow()
        if not st.session_state.get("st_last_bt"):
            apply_genes_to_state({**DEFAULT_GENES, **saved_algos[sel_edit]})
    elif sel_edit == opt_new and st.session_state.get("_st_loaded_name"):
        reset_studio_fields(fr)
        reset_studio_workflow()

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
        algo_name_in = st.text_input("🏷️ Nom du modèle à optimiser" if fr else "🏷️ Model name to optimize", value=st.session_state.get("st_algo_name", "Mon Modèle #1" if fr else "My Model #1"), disabled=is_running)
        algo_name = str(algo_name_in or "").strip()
        st.session_state["st_algo_name"] = algo_name

        if is_confirmed and algo_name != confirmed_name:
            is_confirmed = False
            st.session_state["st_model_confirmed"] = False

        f_lbl = FORMULA_LABELS.get(f_cur, "⚖️ Hybride Linéaire")
        st.caption(f"🧬 **ADN actif :** {f_lbl} • Fenêtre **{genes_cur['window']}m** • Seuil **{genes_cur['min_prob']:.0f}%**" if fr else f"🧬 **Active DNA:** {f_lbl} • Window **{genes_cur['window']}m** • Threshold **{genes_cur['min_prob']:.0f}%**")

        if is_confirmed:
            c_ok, c_chg = st.columns([3, 1], vertical_alignment="center")
            c_ok.success(f"✅ Modèle **{algo_name}** validé." if fr else f"✅ Model **{algo_name}** confirmed.")
            if c_chg.button("✏️ Modifier" if fr else "✏️ Change", key="btn_unconfirm_model", disabled=is_running, use_container_width=True):
                reset_studio_workflow()
                st.rerun()
        elif st.button("✅ Valider ce modèle avant l'Étape 1" if fr else "✅ Confirm this model before Step 1", key="btn_confirm_model", type="primary", disabled=is_running or not algo_name, use_container_width=True):
            st.session_state["st_model_confirmed"] = True
            st.session_state["_st_confirmed_name"] = algo_name
            save_studio_draft(db, ukey, genes_cur)
            st.rerun()

    return algo_name, genes_cur, is_confirmed, opt_new


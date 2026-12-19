import streamlit as st
from moteur import CHAMPIONNATS
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_io import mobile_download_link
from algo_studio_bg import launch_studio_job, poll_studio_job
from algo_studio_res import clamp_val, apply_genes_to_state, reset_studio_fields, render_studio_results_and_actions

def _pick_no_kb(titre: str, opts: list, key: str) -> str:
    if key not in st.session_state or st.session_state[key] not in opts:
        st.session_state[key] = opts[0]
    cur = st.session_state[key]
    with st.expander(f"{titre} : {cur}", expanded=False):
        cols = st.columns(2) if len(opts) > 10 else [st.container()]
        for i, op in enumerate(opts):
            if cols[i % len(cols)].button(op, key=f"b_{key}_{i}", type="primary" if cur == op else "secondary", use_container_width=True):
                st.session_state[key] = op
                st.rerun()
    return st.session_state[key]

def render_algo_studio(db: dict, ukey: str, u_data: dict, fr: bool):
    st.markdown("### 🧬 Studio IA & Banc d'Essai" if fr else "### 🧬 AI Studio & Test Bench")
    st.caption(
        "Crée un modèle sur mesure, auto-optimise ses paramètres et sa formule en tâche de fond et compare-le sur ton historique de bankroll."
        if fr else
        "Build a custom model, auto-optimize parameters and formula in the background, and benchmark it against your real bankroll."
    )

    saved_algos = dict(u_data.get("custom_algos") or {})
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        saved_algos.update(st.session_state["_local_custom_algos"])

    if st.session_state.get("_st_flash"):
        st.success(st.session_state.pop("_st_flash"))

    is_running = poll_studio_job(fr)

    opt_new = "✨ Nouveau modèle vierge" if fr else "✨ New blank model"
    c_sel, c_new = st.columns([3, 1], vertical_alignment="bottom")
    with c_sel:
        sel_edit = _pick_no_kb(f"📂 {'Mes algorithmes' if fr else 'My algorithms'} ({len(saved_algos)})", [opt_new] + list(saved_algos.keys()), "st_edit_sel")

    def _on_new_click():
        reset_studio_fields(fr)
        st.session_state["st_edit_sel"] = opt_new

    c_new.button("➕ Nouveau" if fr else "➕ New", use_container_width=True, key="st_btn_new", on_click=_on_new_click)

    if sel_edit in saved_algos and st.session_state.get("_st_loaded_name") != sel_edit:
        st.session_state["_st_loaded_name"] = sel_edit
        st.session_state["st_algo_name"] = sel_edit
        apply_genes_to_state({**DEFAULT_GENES, **saved_algos[sel_edit]})

    f_cur = st.session_state.get("st_formula", "hybrid")
    if f_cur not in FORMULA_LABELS:
        f_cur = "hybrid"
        st.session_state["st_formula"] = f_cur

    v_win = int(clamp_val(st.session_state.get("st_win"), 5, 16, 10))
    v_vnd = int(clamp_val(st.session_state.get("st_vnd"), 0, 100, 60))
    v_home = clamp_val(st.session_state.get("st_home"), 0.80, 1.50, 1.15)
    v_draw = clamp_val(st.session_state.get("st_draw"), 0.70, 1.35, 1.00)
    v_dec = clamp_val(st.session_state.get("st_dec"), 0.85, 1.00, 0.94)
    v_minp = clamp_val(st.session_state.get("st_minp"), 45.0, 65.0, 50.0)
    st.session_state["st_minp"] = v_minp

    lig_test = _pick_no_kb("🏟️ Ligue de calibration / test" if fr else "🏟️ Calibration / test league", list(CHAMPIONNATS.keys()), "st_test_lig")

    f_labels_list = list(FORMULA_LABELS.values())
    f_keys_list = list(FORMULA_LABELS.keys())
    picked_f_lbl = _pick_no_kb("🧮 Formule mathématique" if fr else "🧮 Math formula", f_labels_list, "st_formula_lbl_pick")
    # Synchronise si st_formula a été modifié par l'optimiseur
    if FORMULA_LABELS.get(f_cur) != picked_f_lbl and st.session_state.get("_last_opt_formula") == f_cur:
        st.session_state["st_formula_lbl_pick"] = FORMULA_LABELS[f_cur]
        picked_f_lbl = FORMULA_LABELS[f_cur]
    else:
        f_cur = f_keys_list[f_labels_list.index(picked_f_lbl)]
        st.session_state["st_formula"] = f_cur

    with st.container(border=True):
        algo_name_in = st.text_input("🏷️ Nom de ton algorithme" if fr else "🏷️ Algorithm name", value=st.session_state.get("st_algo_name", "Mon Modèle #1" if fr else "My Model #1"))

        c1, c2 = st.columns(2, vertical_alignment="top")
        with c1:
            win_n = st.number_input("📅 Fenêtre matchs" if fr else "📅 Match window", 5, 16, value=v_win, step=1)
            st.caption("Limites : **5 à 16** matchs" if fr else "Limits: **5 to 16** matches")
        with c2:
            vnd_pct = st.number_input("⚖️ Poids V/N/D (%)" if fr else "⚖️ W/D/L weight (%)", 0, 100, value=v_vnd, step=5)
            st.caption("Limites : **0 % à 100 %** (résultats vs buts)" if fr else "Limits: **0% to 100%** (W/D/L vs goals)")

        c3, c4 = st.columns(2, vertical_alignment="top")
        with c3:
            home_b = st.number_input("🏠 Avantage Domicile" if fr else "🏠 Home Boost", 0.80, 1.50, value=v_home, step=0.05, format="%.2f")
            st.caption("Limites : **0.80 à 1.50** (1.00 = neutre)" if fr else "Limits: **0.80 to 1.50** (1.00 = neutral)")
        with c4:
            draw_s = st.number_input("🤝 Sensibilité Nul" if fr else "🤝 Draw Sensitivity", 0.70, 1.35, value=v_draw, step=0.05, format="%.2f")
            st.caption("Limites : **0.70 à 1.35** (1.00 = normal)" if fr else "Limits: **0.70 to 1.35** (1.00 = normal)")

        c5, c6 = st.columns(2, vertical_alignment="top")
        with c5:
            decay = st.number_input("⏳ Oubli temporel" if fr else "⏳ Time Decay", 0.85, 1.00, value=v_dec, step=0.01, format="%.2f")
            st.caption("Limites : **0.85 à 1.00** (1.00 = poids égal)" if fr else "Limits: **0.85 to 1.00** (1.00 = equal weight)")
        with c6:
            min_p = st.number_input("🎯 Proba minimale (%)" if fr else "🎯 Min Probability (%)", 45.0, 65.0, value=v_minp, step=1.0, format="%.1f", key="st_in_minp_v2")
            st.caption("Limites : **45.0 % à 65.0 %** (50.0 % conseillé)" if fr else "Limits: **45.0% to 65.0%** (50.0% advised)")

        fb1, fb2 = st.columns(2)
        sub_opt = fb1.button("✨ Optimiser (1 clic)" if fr else "✨ Auto-Optimize", key="btn_st_opt", disabled=is_running, use_container_width=True)
        sub_bk = fb2.button("📋 Tester sur ma Bankroll" if fr else "📋 Test on my Bankroll", key="btn_st_bk", disabled=is_running, use_container_width=True)

        fb3, fb4 = st.columns(2)
        sub_test = fb3.button("▶️ Tester sur la ligue" if fr else "▶️ Test on league", key="btn_st_test", disabled=is_running, use_container_width=True)
        sub_save = fb4.button("💾 Enregistrer" if fr else "💾 Save", key="btn_st_save", type="primary", disabled=is_running, use_container_width=True)

    algo_name = str(algo_name_in or "").strip()
    genes_cur = {
        "formula": f_cur,
        "window": int(clamp_val(win_n, 5, 16, 10)),
        "vnd_weight": round(clamp_val(vnd_pct, 0, 100, 60) / 100.0, 2),
        "home_boost": round(clamp_val(home_b, 0.80, 1.50, 1.15), 2),
        "draw_sens": round(clamp_val(draw_s, 0.70, 1.35, 1.00), 2),
        "decay": round(clamp_val(decay, 0.85, 1.00, 0.94), 2),
        "min_prob": round(clamp_val(min_p, 45.0, 65.0, 50.0), 1),
    }

    if sub_opt or sub_test or sub_bk or sub_save:
        st.session_state["st_algo_name"] = algo_name
        apply_genes_to_state(genes_cur)

    if sub_opt and not is_running:
        launch_studio_job("opt", db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()
    elif sub_test and not is_running:
        launch_studio_job("test", db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()
    elif sub_bk and not is_running:
        launch_studio_job("bk", db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()

    render_studio_results_and_actions(db, ukey, saved_algos, algo_name, genes_cur, sub_save, opt_new, fr)

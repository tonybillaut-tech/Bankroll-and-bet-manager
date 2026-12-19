import streamlit as st
from moteur import CHAMPIONNATS
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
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
    st.markdown("### 🧬 Laboratoire IA & Optimisation" if fr else "### 🧬 AI Lab & Auto-Optimization")
    st.caption(
        "Laisse l'IA forger la meilleure formule mathématique pour ton style de pari en 3 étapes simples."
        if fr else
        "Let the AI forge the best mathematical formula for your betting style in 3 simple steps."
    )

    saved_algos = dict(u_data.get("custom_algos") or {})
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        saved_algos.update(st.session_state["_local_custom_algos"])

    if st.session_state.get("_st_flash"):
        st.success(st.session_state.pop("_st_flash"))

    is_running = poll_studio_job(fr)

    # Sélection ou création d'un modèle
    opt_new = "✨ Nouveau modèle vierge" if fr else "✨ New blank model"
    c_sel, c_new = st.columns([3, 1], vertical_alignment="bottom")
    with c_sel:
        sel_edit = _pick_no_kb(f"📂 {'Mes modèles' if fr else 'My models'} ({len(saved_algos)})", [opt_new] + list(saved_algos.keys()), "st_edit_sel")

    def _on_new_click():
        reset_studio_fields(fr)
        st.session_state["st_edit_sel"] = opt_new
        st.session_state.pop("st_bk_baseline", None)
        st.session_state.pop("st_last_bk", None)
        st.session_state.pop("st_last_bt", None)

    c_new.button("➕ Nouveau" if fr else "➕ New", use_container_width=True, key="st_btn_new", on_click=_on_new_click)

    if sel_edit in saved_algos and st.session_state.get("_st_loaded_name") != sel_edit:
        st.session_state["_st_loaded_name"] = sel_edit
        st.session_state["st_algo_name"] = sel_edit
        st.session_state.pop("st_bk_baseline", None)
        apply_genes_to_state({**DEFAULT_GENES, **saved_algos[sel_edit]})

    # Récupération silencieuse des gènes actuels (gérés par l'IA)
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

    # Carte d'identité ADN du modèle actif (lecture seule, claire et lisible)
    with st.container(border=True):
        algo_name_in = st.text_input(
            "🏷️ Nom de ton modèle" if fr else "🏷️ Model name",
            value=st.session_state.get("st_algo_name", "Mon Modèle #1" if fr else "My Model #1"),
            disabled=is_running,
        )
        algo_name = str(algo_name_in or "").strip()
        st.session_state["st_algo_name"] = algo_name

        f_lbl = FORMULA_LABELS.get(f_cur, "⚖️ Hybride Linéaire")
        st.caption(
            f"🧬 **ADN actif :** {f_lbl} • Fenêtre **{genes_cur['window']}m** • Seuil **{genes_cur['min_prob']:.0f}%**"
            if fr else
            f"🧬 **Active DNA:** {f_lbl} • Window **{genes_cur['window']}m** • Threshold **{genes_cur['min_prob']:.0f}%**"
        )

    # PARCOURS GUIDÉ EN 3 ÉTAPES
    with st.container(border=True):
        # ÉTAPE 1 : Référence initiale
        st.markdown("#### 1️⃣ Évaluer le point de départ" if fr else "#### 1️⃣ Benchmark starting point")
        st.caption(
            "Mesure les performances actuelles sur tes paris passés avant toute modification."
            if fr else
            "Measure current performance on your past bets before any optimization."
        )
        sub_bk_init = st.button(
            "📋 Tester sur ma Bankroll (Référence)" if fr else "📋 Test on my Bankroll (Baseline)",
            key="btn_st_bk_init",
            disabled=is_running,
            use_container_width=True,
        )

        st.divider()

        # ÉTAPE 2 : Optimisation automatique libre
        st.markdown("#### 2️⃣ Lancer l'Auto-Optimisation IA" if fr else "#### 2️⃣ Run AI Auto-Optimization")
        st.caption(
            "L'IA explore toutes les formules mathématiques et paramètres pour trouver le meilleur compromis."
            if fr else
            "The AI explores all math formulas and parameters to find the best trade-off."
        )
        opt_bk_label = "📋 Ma Bankroll réelle (Multi-ligues)" if fr else "📋 My Real Bankroll (Multi-league)"
        cal_opts = [opt_bk_label] + list(CHAMPIONNATS.keys())
        lig_test = _pick_no_kb("🎯 Terrain d'entraînement" if fr else "🎯 Training ground", cal_opts, "st_test_lig")

        sub_opt = st.button(
            "✨ Optimiser automatiquement (Formule + Paramètres)" if fr else "✨ Auto-Optimize (Formula + Parameters)",
            key="btn_st_opt",
            type="primary",
            disabled=is_running,
            use_container_width=True,
        )

        st.divider()

        # ÉTAPE 3 : Validation et Sauvegarde
        st.markdown("#### 3️⃣ Valider & Enregistrer le champion" if fr else "#### 3️⃣ Validate & Save champion")
        st.caption(
            "Vérifie le gain réel après optimisation sur ta bankroll, puis sauvegarde ton modèle."
            if fr else
            "Verify real improvement after optimization on your bankroll, then save your model."
        )
        c_val1, c_val2 = st.columns(2)
        sub_bk_val = c_val1.button(
            "🔄 Retester Bankroll" if fr else "🔄 Re-test Bankroll",
            key="btn_st_bk_val",
            disabled=is_running,
            use_container_width=True,
        )
        sub_save = c_val2.button(
            "💾 Enregistrer" if fr else "💾 Save Model",
            key="btn_st_save",
            disabled=is_running,
            use_container_width=True,
        )

    if sub_bk_init and not is_running:
        launch_studio_job("bk_init", db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()
    elif sub_opt and not is_running:
        mode_opt = "opt_bk" if lig_test == opt_bk_label else "opt"
        launch_studio_job(mode_opt, db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()
    elif sub_bk_val and not is_running:
        launch_studio_job("bk_val", db, u_data, lig_test, algo_name, genes_cur, fr)
        st.rerun()

    render_studio_results_and_actions(db, ukey, saved_algos, algo_name, genes_cur, sub_save, opt_new, fr)


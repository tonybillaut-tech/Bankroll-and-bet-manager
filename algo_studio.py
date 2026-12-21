import streamlit as st
import pandas as pd
from moteur import CHAMPIONNATS
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_bg import (
    finalize_studio_job_if_done,
    is_studio_job_running,
    launch_studio_job,
    poll_studio_job,
)
from algo_studio_evo import render_candidate_banner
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


def _step_header(num: str, title: str, state: str, fr: bool):
    """Affiche l'en-tête d'étape avec badge visuel (active, done, pending)."""
    if state == "active":
        bg, bdr, col = "rgba(16,185,129,0.16)", "#10b981", "#34d399"
        badge = "👉 EN COURS" if fr else "👉 CURRENT"
    elif state == "done":
        bg, bdr, col = "rgba(59,130,246,0.10)", "rgba(59,130,246,0.35)", "#60a5fa"
        badge = "✅ FAIT" if fr else "✅ DONE"
    else:
        bg, bdr, col = "rgba(30,41,59,0.45)", "rgba(148,163,184,0.18)", "#94a3b8"
        badge = "⏳ À SUIVRE" if fr else "⏳ NEXT"

    st.markdown(
        f"""
        <div style="display:flex;align-items:center;justify-content:space-between;background:{bg};border-left:4px solid {bdr};padding:7px 12px;border-radius:8px;margin-bottom:6px;">
          <span style="font-weight:700;font-size:15px;color:#f8fafc;">{num} {title}</span>
          <span style="font-size:11px;font-weight:700;color:{col};background:rgba(15,23,42,0.65);padding:2px 8px;border-radius:99px;border:1px solid {bdr};">{badge}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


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

    render_candidate_banner(db, ukey, saved_algos, apply_genes_to_state, fr)

    finalize_studio_job_if_done(fr)
    is_running = is_studio_job_running()
    if is_running:
        poll_studio_job(fr)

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
        st.session_state.pop("st_last_bt", None)
        apply_genes_to_state({**DEFAULT_GENES, **saved_algos[sel_edit]})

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

    has_base = bool(st.session_state.get("st_bk_baseline"))
    has_opt = bool(st.session_state.get("st_last_bt"))
    cur_step = 3 if has_opt else (2 if has_base else 1)

    with st.container(border=True):
        _step_header(
            "1️⃣",
            "Évaluer le point de départ" if fr else "Benchmark starting point",
            "active" if cur_step == 1 else "done",
            fr,
        )
        st.caption(
            "Mesure les performances actuelles sur tes paris passés avant toute modification."
            if fr else
            "Measure current performance on your past bets before any optimization."
        )
        sub_bk_init = st.button(
            "📋 Tester sur ma Bankroll (Référence)" if fr else "📋 Test on my Bankroll (Baseline)",
            key="btn_st_bk_init",
            type="primary" if cur_step == 1 else "secondary",
            disabled=is_running,
            use_container_width=True,
        )

        st.divider()

        _step_header(
            "2️⃣",
            "Lancer l'Auto-Optimisation IA" if fr else "Run AI Auto-Optimization",
            "active" if cur_step == 2 else ("done" if cur_step > 2 else "pending"),
            fr,
        )
        st.caption(
            "L'IA explore toutes les formules mathématiques et paramètres pour trouver le meilleur compromis."
            if fr else
            "The AI explores all math formulas and parameters to find the best trade-off."
        )
        opt_bk_label = "📋 Ma Bankroll réelle (Multi-ligues)" if fr else "📋 My Real Bankroll (Multi-league)"
        opt_csv_label = "📁 Fichier CSV personnalisé" if fr else "📁 Custom CSV File"
        cal_opts = [opt_bk_label] + list(CHAMPIONNATS.keys()) + [opt_csv_label]
        lig_test = _pick_no_kb("🎯 Terrain d'entraînement" if fr else "🎯 Training ground", cal_opts, "st_test_lig")

        csv_ready = True
        if lig_test == opt_csv_label:
            csv_ready = False
            up_csv = st.file_uploader(
                "Importer un historique de matchs (.csv)" if fr else "Upload match history (.csv)",
                type=["csv"],
                key="st_csv_uploader",
                disabled=is_running,
            )
            st.caption(
                "ℹ️ Format standard Football-Data (`HomeTeam, AwayTeam, FTHG, FTAG, B365H, B365D, B365A`) ou colonnes FR (`Domicile, Exterieur, ButsDom, ButsExt, Cote1, CoteN, Cote2`). Min. 20 matchs."
                if fr else
                "ℹ️ Standard Football-Data format (`HomeTeam, AwayTeam, FTHG, FTAG, B365H, B365D, B365A`). Min. 20 matches."
            )
            if up_csv is not None:
                try:
                    df_csv = pd.read_csv(up_csv, sep=None, engine="python")
                    st.session_state["st_custom_csv_df"] = df_csv
                    st.session_state["st_custom_csv_name"] = up_csv.name
                    csv_ready = len(df_csv) > 0
                    st.caption(
                        f"✅ **{up_csv.name}** chargé ({len(df_csv)} matchs)"
                        if fr else
                        f"✅ **{up_csv.name}** loaded ({len(df_csv)} matches)"
                    )
                except Exception as e:
                    st.error(f"Erreur lecture CSV : {e}" if fr else f"CSV read error: {e}")
            else:
                st.session_state.pop("st_custom_csv_df", None)
                st.session_state.pop("st_custom_csv_name", None)
        else:
            st.session_state.pop("st_custom_csv_df", None)
            st.session_state.pop("st_custom_csv_name", None)

        sub_opt = st.button(
            "✨ Optimiser automatiquement (Formule + Paramètres)" if fr else "✨ Auto-Optimize (Formula + Parameters)",
            key="btn_st_opt",
            type="primary" if cur_step == 2 else "secondary",
            disabled=is_running or not csv_ready,
            use_container_width=True,
        )

        st.divider()

        _step_header(
            "3️⃣",
            "Valider & Enregistrer le champion" if fr else "Validate & Save champion",
            "active" if cur_step == 3 else "pending",
            fr,
        )
        st.caption(
            "Vérifie le gain réel après optimisation sur ta bankroll, puis sauvegarde ton modèle."
            if fr else


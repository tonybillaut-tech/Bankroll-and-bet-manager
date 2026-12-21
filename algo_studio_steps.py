import pandas as pd
import streamlit as st
from moteur import CHAMPIONNATS

def pick_no_kb(titre: str, opts: list, key: str) -> str:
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

def render_step_header(num: str, title: str, state: str, fr: bool):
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

def render_workflow_steps(is_running: bool, fr: bool) -> dict:
    has_base = bool(st.session_state.get("st_bk_baseline"))
    has_opt = bool(st.session_state.get("st_last_bt"))
    cur_step = 3 if has_opt else (2 if has_base else 1)

    opt_bk_label = "📋 Ma Bankroll réelle (Multi-ligues)" if fr else "📋 My Real Bankroll (Multi-league)"
    opt_bench_label = "🎲 Multi-Ligues Étalon (Anti-Overfitting)" if fr else "🎲 Random Benchmark Leagues (Anti-Overfitting)"
    opt_csv_label = "📁 Fichier CSV personnalisé" if fr else "📁 Custom CSV File"

    with st.container(border=True):
        render_step_header("1️⃣", "Évaluer le point de départ" if fr else "Benchmark starting point", "active" if cur_step == 1 else "done", fr)
        st.caption("Mesure les performances actuelles sur tes paris passés avant toute modification." if fr else "Measure current performance on your past bets before any optimization.")
        sub_bk_init = st.button("📋 Tester sur ma Bankroll (Référence)" if fr else "📋 Test on my Bankroll (Baseline)", key="btn_st_bk_init", type="primary" if cur_step == 1 else "secondary", disabled=is_running, use_container_width=True)

        st.divider()

        render_step_header("2️⃣", "Lancer l'Auto-Optimisation IA" if fr else "Run AI Auto-Optimization", "active" if cur_step == 2 else ("done" if cur_step > 2 else "pending"), fr)
        st.caption("L'IA explore toutes les formules mathématiques et paramètres pour trouver le meilleur compromis." if fr else "The AI explores all math formulas and parameters to find the best trade-off.")
        cal_opts = [opt_bench_label, opt_bk_label] + list(CHAMPIONNATS.keys()) + [opt_csv_label]
        lig_test = pick_no_kb("🎯 Terrain d'entraînement" if fr else "🎯 Training ground", cal_opts, "st_test_lig")

        if lig_test == opt_bench_label:
            st.caption(
                "🛡️ Tire au sort 4 championnats variés et pénalise l'instabilité pour forger un modèle généralisable."
                if fr else
                "🛡️ Randomly samples 4 diverse leagues and penalizes variance to forge a generalizable model."
            )

        csv_ready = True
        if lig_test == opt_csv_label:
            csv_ready = False
            up_csv = st.file_uploader("Importer un historique de matchs (.csv)" if fr else "Upload match history (.csv)", type=["csv"], key="st_csv_uploader", disabled=is_running)
            st.caption("ℹ️ Format standard Football-Data (`HomeTeam, AwayTeam, FTHG, FTAG, B365H, B365D, B365A`) ou colonnes FR (`Domicile, Exterieur, ButsDom, ButsExt, Cote1, CoteN, Cote2`). Min. 20 matchs." if fr else "ℹ️ Standard Football-Data format (`HomeTeam, AwayTeam, FTHG, FTAG, B365H, B365D, B365A`). Min. 20 matches.")
            if up_csv is not None:
                try:
                    df_csv = pd.read_csv(up_csv, sep=None, engine="python")
                    st.session_state["st_custom_csv_df"] = df_csv
                    st.session_state["st_custom_csv_name"] = up_csv.name
                    csv_ready = len(df_csv) > 0
                    st.caption(f"✅ **{up_csv.name}** chargé ({len(df_csv)} matchs)" if fr else f"✅ **{up_csv.name}** loaded ({len(df_csv)} matches)")
                except Exception as e:
                    st.error(f"Erreur lecture CSV : {e}" if fr else f"CSV read error: {e}")
            else:
                st.session_state.pop("st_custom_csv_df", None)
                st.session_state.pop("st_custom_csv_name", None)
        else:
            st.session_state.pop("st_custom_csv_df", None)
            st.session_state.pop("st_custom_csv_name", None)

        sub_opt = st.button("✨ Optimiser automatiquement (Formule + Paramètres)" if fr else "✨ Auto-Optimize (Formula + Parameters)", key="btn_st_opt", type="primary" if cur_step == 2 else "secondary", disabled=is_running or not csv_ready, use_container_width=True)

        st.divider()

        render_step_header("3️⃣", "Valider & Enregistrer le champion" if fr else "Validate & Save champion", "active" if cur_step == 3 else "pending", fr)
        st.caption("Vérifie le gain réel après optimisation sur ta bankroll, puis sauvegarde ton modèle." if fr else "Verify real improvement after optimization on your bankroll, then save your model.")
        c_val1, c_val2 = st.columns(2)
        sub_bk_val = c_val1.button("🔄 Retester Bankroll" if fr else "🔄 Re-test Bankroll", key="btn_st_bk_val", type="primary" if cur_step == 3 else "secondary", disabled=is_running, use_container_width=True)
        sub_save = c_val2.button("💾 Enregistrer" if fr else "💾 Save Model", key="btn_st_save", type="primary" if cur_step == 3 else "secondary", disabled=is_running, use_container_width=True)

    return {
        "sub_bk_init": sub_bk_init,
        "sub_opt": sub_opt,
        "sub_bk_val": sub_bk_val,
        "sub_save": sub_save,
        "lig_test": lig_test,
        "opt_bk_label": opt_bk_label,
        "opt_bench_label": opt_bench_label,
        "opt_csv_label": opt_csv_label,
    }

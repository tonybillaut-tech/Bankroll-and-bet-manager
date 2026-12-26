import pandas as pd
import streamlit as st
from moteur import CHAMPIONNATS
from sportsdb_bot import auto_fetch_sportsdb_df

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

def _render_csv_and_bot_loader(is_running: bool, fr: bool) -> bool:
    up_csv = st.file_uploader("Importer un historique (.csv)" if fr else "Upload history (.csv)", type=["csv"], key="st_csv_uploader", disabled=is_running)
    if up_csv is not None:
        try:
            df_csv = pd.read_csv(up_csv, sep=None, engine="python")
            st.session_state["st_custom_csv_df"], st.session_state["st_custom_csv_name"] = df_csv, up_csv.name
            return len(df_csv) > 0
        except Exception as e:
            st.error(f"Erreur CSV : {e}"); return False

    c1, c2 = st.columns(2)
    t1 = c1.text_input("Équipe 1" if fr else "Team 1", placeholder="Al Ittihad Kalba", key="st_sdb_t1", disabled=is_running)
    t2 = c2.text_input("Équipe 2" if fr else "Team 2", placeholder="Bani Yas", key="st_sdb_t2", disabled=is_running)
    if st.button("🔎 Récupérer le CSV automatiquement" if fr else "🔎 Auto-fetch CSV", key="btn_sdb_fetch", disabled=is_running or (not t1 and not t2), use_container_width=True):
        with st.spinner("Collecte en cours..." if fr else "Fetching..."):
            df_bot, lg_bot = auto_fetch_sportsdb_df(t1, t2)
            if not df_bot.empty:
                st.session_state["st_custom_csv_df"], st.session_state["st_custom_csv_name"] = df_bot, f"Bot_{lg_bot}.csv"
                st.rerun()
            st.warning("Aucun historique trouvé." if fr else "No match history found.")

    cur_df, cur_nm = st.session_state.get("st_custom_csv_df"), st.session_state.get("st_custom_csv_name", "")
    if isinstance(cur_df, pd.DataFrame) and not cur_df.empty:
        st.caption(f"✅ **{cur_nm}** prêt ({len(cur_df)} matchs)")
        return True
    return False

def render_active_step_box(step: int, is_running: bool, fr: bool) -> dict:
    eval_rnd_lbl = "🎲 Échantillon Aléatoire A (4 ligues)" if fr else "🎲 Random Sample A (4 leagues)"
    eval_bk_lbl = "📋 Ma Bankroll réelle" if fr else "📋 My Real Bankroll"
    opt_bench_label = "🎲 Échantillon Aléatoire B (≠ A, Anti-Surapprentissage)" if fr else "🎲 Random Sample B (≠ A, Anti-Overfitting)"
    opt_bk_label = "📋 Ma Bankroll réelle (Multi-ligues)" if fr else "📋 My Real Bankroll (Multi-league)"
    opt_csv_label = "📁 Fichier CSV / Bot Auto" if fr else "📁 CSV File / Auto Bot"

    is_sample_a = (st.session_state.get("st_eval_mode", eval_rnd_lbl) == eval_rnd_lbl)
    lig_test = st.session_state.get("st_test_lig", opt_bench_label)
    res = {"sub_bk_init": False, "sub_opt": False, "sub_bk_val": False, "sub_save": False, "is_sample_a": is_sample_a, "lig_test": lig_test, "opt_bk_label": opt_bk_label, "opt_bench_label": opt_bench_label, "opt_csv_label": opt_csv_label}

    with st.container(border=True):
        if step == 1:
            st.markdown(f"**1️⃣ {'Étape 1/3 • Point de départ (Échantillon A)' if fr else 'Step 1/3 • Starting Baseline (Sample A)'}**")
            eval_mode = pick_no_kb("🎯 Terrain de référence (A)" if fr else "🎯 Reference ground (A)", [eval_rnd_lbl, eval_bk_lbl], "st_eval_mode")
            is_sample_a = (eval_mode == eval_rnd_lbl)
            res["is_sample_a"] = is_sample_a
            if is_sample_a:
                if isinstance(st.session_state.get("st_sample_a_keys"), list) and st.session_state["st_sample_a_keys"]:
                    st.caption(f"🧪 **Échantillon A :** {' + '.join(st.session_state['st_sample_a_keys'])}")
                c1, c2 = st.columns([3, 1])
                res["sub_bk_init"] = c1.button("🧪 Évaluer sur A" if fr else "🧪 Test on A", key="btn_st_bk_init", type="primary", disabled=is_running, use_container_width=True)
                if c2.button("🔄 Tirage A" if fr else "🔄 New A", key="btn_new_sample_a", disabled=is_running, use_container_width=True):
                    for k in ("st_sample_a_keys", "st_bk_baseline", "st_last_bk", "st_last_bt"): st.session_state.pop(k, None)
                    st.rerun()
            else:
                res["sub_bk_init"] = st.button("📋 Évaluer ma Bankroll" if fr else "📋 Test my Bankroll", key="btn_st_bk_init", type="primary", disabled=is_running, use_container_width=True)

        elif step == 2:
            st.markdown(f"**2️⃣ {'Étape 2/3 • Optimisation IA (Échantillon B)' if fr else 'Step 2/3 • AI Optimization (Sample B)'}**")
            lig_test = pick_no_kb("🎯 Terrain d'entraînement (B)" if fr else "🎯 Training ground (B)", [opt_bench_label, opt_bk_label] + list(CHAMPIONNATS.keys()) + [opt_csv_label], "st_test_lig")
            res["lig_test"] = lig_test
            csv_ready = _render_csv_and_bot_loader(is_running, fr) if lig_test == opt_csv_label else True
            res["sub_opt"] = st.button("✨ Lancer l'optimisation sur B" if fr else "✨ Optimize on B", key="btn_st_opt", type="primary", disabled=is_running or not csv_ready, use_container_width=True)

        elif step == 3:
            st.markdown(f"**3️⃣ {'Étape 3/3 • Validation sur A & Sauvegarde' if fr else 'Step 3/3 • Validate on A & Save'}**")
            has_val = isinstance(st.session_state.get("st_last_bk"), tuple)
            c1, c2 = st.columns(2)
            res["sub_bk_val"] = c1.button(("🔄 Tester sur A" if is_sample_a else "🔄 Tester Bankroll") if fr else "🔄 Validate on A", key="btn_st_bk_val", type="primary" if not has_val else "secondary", disabled=is_running, use_container_width=True)
            res["sub_save"] = c2.button("💾 Enregistrer" if fr else "💾 Save Model", key="btn_st_save", type="primary" if has_val else "secondary", disabled=is_running or not has_val, use_container_width=True)

    return res

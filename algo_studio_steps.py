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

def render_step_header(num: str, title: str, state: str, fr: bool):
    styles = {
        "active": ("rgba(16,185,129,0.16)", "#10b981", "#34d399", "👉 EN COURS" if fr else "👉 CURRENT"),
        "done": ("rgba(59,130,246,0.10)", "rgba(59,130,246,0.35)", "#60a5fa", "✅ FAIT" if fr else "✅ DONE"),
        "locked": ("rgba(30,41,59,0.45)", "rgba(148,163,184,0.18)", "#94a3b8", "🔒 VERROUILLÉ" if fr else "🔒 LOCKED"),
    }
    bg, bdr, col, badge = styles.get(state, ("rgba(30,41,59,0.45)", "rgba(148,163,184,0.18)", "#94a3b8", "⏳ À SUIVRE" if fr else "⏳ NEXT"))
    st.markdown(f'<div style="display:flex;align-items:center;justify-content:space-between;background:{bg};border-left:4px solid {bdr};padding:7px 12px;border-radius:8px;margin-bottom:6px;"><span style="font-weight:700;font-size:15px;color:#f8fafc;">{num} {title}</span><span style="font-size:11px;font-weight:700;color:{col};background:rgba(15,23,42,0.65);padding:2px 8px;border-radius:99px;border:1px solid {bdr};">{badge}</span></div>', unsafe_allow_html=True)

def _render_csv_and_bot_loader(is_running: bool, fr: bool) -> bool:
    up_csv = st.file_uploader("Importer un historique (.csv)" if fr else "Upload history (.csv)", type=["csv"], key="st_csv_uploader", disabled=is_running)
    if up_csv is not None:
        try:
            df_csv = pd.read_csv(up_csv, sep=None, engine="python")
            st.session_state["st_custom_csv_df"], st.session_state["st_custom_csv_name"] = df_csv, up_csv.name
            return len(df_csv) > 0
        except Exception as e:
            st.error(f"Erreur CSV : {e}"); return False

    with st.expander("🤖 Bot CSV automatique" if fr else "🤖 Auto CSV Bot", expanded=True):
        c1, c2 = st.columns(2)
        t1 = c1.text_input("Équipe 1" if fr else "Team 1", placeholder="Al Ittihad Kalba", key="st_sdb_t1", disabled=is_running)
        t2 = c2.text_input("Équipe 2" if fr else "Team 2", placeholder="Bani Yas", key="st_sdb_t2", disabled=is_running)
        if st.button("🔎 Récupérer le CSV" if fr else "🔎 Auto-fetch CSV", key="btn_sdb_fetch", disabled=is_running or (not t1 and not t2), use_container_width=True):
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

def render_workflow_steps(is_running: bool, fr: bool, model_confirmed: bool = True) -> dict:
    has_base, has_opt = bool(st.session_state.get("st_bk_baseline")), bool(st.session_state.get("st_last_bt"))
    cur_step = 3 if has_opt else (2 if has_base else 1)

    eval_rnd_lbl = "🎲 Échantillon Aléatoire A (4 ligues)" if fr else "🎲 Random Sample A (4 leagues)"
    eval_bk_lbl = "📋 Ma Bankroll réelle" if fr else "📋 My Real Bankroll"
    opt_bench_label = "🎲 Échantillon Aléatoire B (≠ A, Anti-Surapprentissage)" if fr else "🎲 Random Sample B (≠ A, Anti-Overfitting)"
    opt_bk_label = "📋 Ma Bankroll réelle (Multi-ligues)" if fr else "📋 My Real Bankroll (Multi-league)"
    opt_csv_label = "📁 Fichier CSV / Bot Auto" if fr else "📁 CSV File / Auto Bot"

    with st.container(border=True):
        render_step_header("1️⃣", "Évaluer le point de départ (A)" if fr else "Benchmark starting point (A)", "locked" if not model_confirmed else ("active" if cur_step == 1 else "done"), fr)
        if not model_confirmed:
            st.caption("⬆️ Valide d'abord ton modèle ci-dessus pour débloquer l'Étape 1." if fr else "⬆️ Confirm your model above first to unlock Step 1.")
        eval_mode = pick_no_kb("🎯 Terrain de référence (A)" if fr else "🎯 Reference ground (A)", [eval_rnd_lbl, eval_bk_lbl], "st_eval_mode")
        is_sample_a = (eval_mode == eval_rnd_lbl)

        if is_sample_a:
            if isinstance(st.session_state.get("st_sample_a_keys"), list) and st.session_state["st_sample_a_keys"]:
                st.caption(f"🧪 **Échantillon A actif :** {' + '.join(st.session_state['st_sample_a_keys'])}")
            c_s1, c_s2 = st.columns([3, 1])
            sub_bk_init = c_s1.button("🧪 Tester sur Échantillon A (Référence)" if fr else "🧪 Test on Sample A", key="btn_st_bk_init", type="primary" if (model_confirmed and cur_step == 1) else "secondary", disabled=is_running or not model_confirmed, use_container_width=True)
            if c_s2.button("🔄 Tirage A" if fr else "🔄 New A", key="btn_new_sample_a", disabled=is_running or not model_confirmed, use_container_width=True):
                for k in ("st_sample_a_keys", "st_bk_baseline", "st_last_bk", "st_last_bt"): st.session_state.pop(k, None)
                st.rerun()
        else:
            sub_bk_init = st.button("📋 Tester sur ma Bankroll (Référence)" if fr else "📋 Test on my Bankroll", key="btn_st_bk_init", type="primary" if (model_confirmed and cur_step == 1) else "secondary", disabled=is_running or not model_confirmed, use_container_width=True)

        st.divider()
        render_step_header("2️⃣", "Optimiser l'IA sur Échantillon B" if fr else "Optimize AI on Sample B", "locked" if not model_confirmed else ("active" if cur_step == 2 else ("done" if cur_step > 2 else "pending")), fr)
        lig_test = pick_no_kb("🎯 Terrain d'entraînement (B)" if fr else "🎯 Training ground (B)", [opt_bench_label, opt_bk_label] + list(CHAMPIONNATS.keys()) + [opt_csv_label], "st_test_lig")
        csv_ready = _render_csv_and_bot_loader(is_running, fr) if lig_test == opt_csv_label else True
        sub_opt = st.button("✨ Optimiser automatiquement (Échantillon B)" if fr else "✨ Auto-Optimize (Sample B)", key="btn_st_opt", type="primary" if (model_confirmed and cur_step == 2) else "secondary", disabled=is_running or not model_confirmed or not csv_ready, use_container_width=True)

        st.divider()
        render_step_header("3️⃣", "Valider sur A & Enregistrer" if fr else "Validate on A & Save", "locked" if not model_confirmed else ("active" if cur_step == 3 else "pending"), fr)
        c_val1, c_val2 = st.columns(2)
        sub_bk_val = c_val1.button(("🔄 Retester Échantillon A" if is_sample_a else "🔄 Retester Bankroll") if fr else "🔄 Re-test", key="btn_st_bk_val", type="primary" if (model_confirmed and cur_step == 3) else "secondary", disabled=is_running or not model_confirmed or not has_opt, use_container_width=True)
        sub_save = c_val2.button("💾 Enregistrer" if fr else "💾 Save Model", key="btn_st_save", type="primary" if (model_confirmed and cur_step == 3) else "secondary", disabled=is_running or not model_confirmed, use_container_width=True)

    return {"sub_bk_init": sub_bk_init, "sub_opt": sub_opt, "sub_bk_val": sub_bk_val, "sub_save": sub_save, "is_sample_a": is_sample_a, "lig_test": lig_test, "opt_bk_label": opt_bk_label, "opt_bench_label": opt_bench_label, "opt_csv_label": opt_csv_label}

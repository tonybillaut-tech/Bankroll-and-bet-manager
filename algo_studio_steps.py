import os
import pandas as pd
import streamlit as st
from moteur import CHAMPIONNATS
from sportsdb_bot import auto_fetch_sportsdb_df

def _list_local_csvs() -> list[tuple[str, str]]:
    found = []
    for folder in (".", "data", "csv", "exports", "output", "cache"):
        if not os.path.isdir(folder):
            continue
        try:
            for fn in os.listdir(folder):
                if fn.lower().endswith(".csv"):
                    full = os.path.join(folder, fn)
                    if os.path.isfile(full) and os.path.getsize(full) > 20:
                        lbl = fn if folder == "." else f"{folder}/{fn}"
                        found.append((lbl, full, os.path.getmtime(full)))
        except Exception:
            pass
    found.sort(key=lambda x: x[2], reverse=True)
    return [(lbl, path) for lbl, path, _ in found]

def pick_no_kb(titre: str, opts: list, key: str, disabled: bool = False) -> str:
    if key not in st.session_state or st.session_state[key] not in opts:
        st.session_state[key] = opts[0]
    cur = st.session_state[key]
    if disabled:
        st.caption(f"{titre} : **{cur}**")
        return cur
    with st.expander(f"{titre} : {cur}", expanded=False):
        cols = st.columns(2) if len(opts) > 10 else [st.container()]
        for i, op in enumerate(opts):
            if cols[i % len(cols)].button(op, key=f"b_{key}_{i}", type="primary" if cur == op else "secondary", use_container_width=True):
                st.session_state[key] = op
                st.rerun()
    return st.session_state[key]

def _render_csv_and_bot_loader(disabled: bool, fr: bool, prefix: str = "st_custom_csv") -> bool:
    local_csvs = _list_local_csvs()
    if local_csvs and not disabled:
        none_lbl = "— Aucun CSV serveur sélectionné —" if fr else "— No server CSV selected —"
        opts_map = {lbl: path for lbl, path in local_csvs}
        sel_lbl = pick_no_kb("🗂️ CSV générés sur le serveur" if fr else "🗂️ Server generated CSVs", [none_lbl] + list(opts_map.keys()), f"{prefix}_srv_sel", disabled=disabled)
        if sel_lbl != none_lbl and st.session_state.get(f"{prefix}_loaded_srv") != sel_lbl:
            try:
                df_srv = pd.read_csv(opts_map[sel_lbl], sep=None, engine="python")
                if not df_srv.empty:
                    st.session_state[f"{prefix}_df"] = df_srv
                    st.session_state[f"{prefix}_name"] = os.path.basename(opts_map[sel_lbl])
                    st.session_state[f"{prefix}_loaded_srv"] = sel_lbl
                    st.rerun()
            except Exception as e:
                st.error(f"Erreur lecture CSV serveur : {e}")

    up_csv = st.file_uploader("Importer un historique (.csv)" if fr else "Upload history (.csv)", type=["csv"], key=f"{prefix}_uploader", disabled=disabled)
    if up_csv is not None:
        try:
            df_csv = pd.read_csv(up_csv, sep=None, engine="python")
            st.session_state[f"{prefix}_df"], st.session_state[f"{prefix}_name"] = df_csv, up_csv.name
            st.session_state.pop(f"{prefix}_loaded_srv", None)
            return len(df_csv) > 0
        except Exception as e:
            st.error(f"Erreur CSV : {e}"); return False

    if not disabled:
        c1, c2 = st.columns(2)
        t1 = c1.text_input("Équipe 1" if fr else "Team 1", placeholder="Al Ittihad Kalba", key=f"{prefix}_sdb_t1")
        t2 = c2.text_input("Équipe 2" if fr else "Team 2", placeholder="Bani Yas", key=f"{prefix}_sdb_t2")
        if st.button("🔎 Récupérer le CSV automatiquement" if fr else "🔎 Auto-fetch CSV", key=f"{prefix}_btn_sdb", disabled=(not t1 and not t2), use_container_width=True):
            with st.spinner("Collecte en cours..." if fr else "Fetching..."):
                df_bot, lg_bot = auto_fetch_sportsdb_df(t1, t2)
                if not df_bot.empty:
                    st.session_state[f"{prefix}_df"], st.session_state[f"{prefix}_name"] = df_bot, f"Bot_{lg_bot}.csv"
                    st.session_state.pop(f"{prefix}_loaded_srv", None)
                    st.rerun()
                st.warning("Aucun historique trouvé." if fr else "No match history found.")

    cur_df, cur_nm = st.session_state.get(f"{prefix}_df"), st.session_state.get(f"{prefix}_name", "")
    if isinstance(cur_df, pd.DataFrame) and not cur_df.empty:
        st.caption(f"✅ **{cur_nm}** prêt ({len(cur_df)} matchs)")
        return True
    return False

def render_active_step_box(step: int, is_running: bool, fr: bool) -> dict:
    eval_rnd_lbl = "🎲 Échantillon Aléatoire A (4 ligues)" if fr else "🎲 Random Sample A (4 leagues)"
    eval_bk_lbl = "📋 Ma Bankroll réelle" if fr else "📋 My Real Bankroll"
    eval_csv_lbl = "📁 Fichier CSV / Bot Auto" if fr else "📁 CSV File / Auto Bot"
    opt_bench_label = "🎲 Échantillon Aléatoire B (≠ A, Anti-Surapprentissage)" if fr else "🎲 Random Sample B (≠ A, Anti-Overfitting)"
    opt_bk_label = "📋 Ma Bankroll réelle (Multi-ligues)" if fr else "📋 My Real Bankroll (Multi-league)"
    opt_csv_label = "📁 Fichier CSV / Bot Auto" if fr else "📁 CSV File / Auto Bot"

    base = st.session_state.get("st_bk_baseline")
    has_s1 = isinstance(base, dict) and int(base.get("valid_matches", 0) or 0) > 0
    has_s2 = isinstance(st.session_state.get("st_last_bt"), tuple)
    has_s3 = isinstance(st.session_state.get("st_last_bk"), tuple)

    cur_eval = st.session_state.get("st_eval_mode", eval_rnd_lbl)
    is_sample_a = cur_eval in (eval_rnd_lbl, eval_csv_lbl)
    lig_test = st.session_state.get("st_test_lig", opt_bench_label)
    res = {"sub_bk_init": False, "sub_opt": False, "sub_bk_val": False, "sub_save": False, "is_sample_a": is_sample_a, "lig_test": lig_test, "opt_bk_label": opt_bk_label, "opt_bench_label": opt_bench_label, "opt_csv_label": opt_csv_label}

    with st.container(border=True):
        if step == 1:
            st.markdown(f"**1️⃣ {'Étape 1/3 • Point de départ (Échantillon A)' if fr else 'Step 1/3 • Starting Baseline (Sample A)'}**")
            eval_mode = pick_no_kb("🎯 Terrain de référence (A)" if fr else "🎯 Reference ground (A)", [eval_rnd_lbl, eval_bk_lbl, eval_csv_lbl], "st_eval_mode", disabled=(is_running or has_s1))
            is_csv_a = (eval_mode == eval_csv_lbl)
            is_sample_a = eval_mode in (eval_rnd_lbl, eval_csv_lbl)
            st.session_state["st_eval_is_csv_a"] = is_csv_a
            res["is_sample_a"] = is_sample_a

            csv_a_ready = _render_csv_and_bot_loader((is_running or has_s1), fr, prefix="st_sample_a_csv") if is_csv_a else True
            if eval_mode == eval_rnd_lbl and isinstance(st.session_state.get("st_sample_a_keys"), list) and st.session_state["st_sample_a_keys"]:
                st.caption(f"🧪 **Échantillon A :** {' + '.join(st.session_state['st_sample_a_keys'])}")

            lbl_s1 = ("✅ Étape 1 validée" if fr else "✅ Step 1 completed") if has_s1 else (("🧪 Évaluer sur A" if is_sample_a else "📋 Évaluer ma Bankroll") if fr else "🧪 Test Baseline")
            res["sub_bk_init"] = st.button(lbl_s1, key="btn_st_bk_init", type="secondary" if has_s1 else "primary", disabled=(is_running or has_s1 or not csv_a_ready), use_container_width=True)

        elif step == 2:
            st.markdown(f"**2️⃣ {'Étape 2/3 • Optimisation IA (Échantillon B)' if fr else 'Step 2/3 • AI Optimization (Sample B)'}**")
            lig_test = pick_no_kb("🎯 Terrain d'entraînement (B)" if fr else "🎯 Training ground (B)", [opt_bench_label, opt_bk_label] + list(CHAMPIONNATS.keys()) + [opt_csv_label], "st_test_lig", disabled=(is_running or has_s2))
            res["lig_test"] = lig_test
            csv_ready = _render_csv_and_bot_loader((is_running or has_s2), fr, prefix="st_custom_csv") if lig_test == opt_csv_label else True
            lbl_s2 = ("✅ Étape 2 terminée" if fr else "✅ Step 2 completed") if has_s2 else ("✨ Lancer l'optimisation sur B" if fr else "✨ Optimize on B")
            res["sub_opt"] = st.button(lbl_s2, key="btn_st_opt", type="secondary" if has_s2 else "primary", disabled=(is_running or has_s2 or not csv_ready), use_container_width=True)

        elif step == 3:
            st.markdown(f"**3️⃣ {'Étape 3/3 • Validation sur A & Sauvegarde' if fr else 'Step 3/3 • Validate on A & Save'}**")
            c1, c2 = st.columns(2)
            lbl_s3 = ("✅ Étape 3 validée" if fr else "✅ Step 3 validated") if has_s3 else (("🔄 Tester sur A" if is_sample_a else "🔄 Tester Bankroll") if fr else "🔄 Validate on A")
            res["sub_bk_val"] = c1.button(lbl_s3, key="btn_st_bk_val", type="secondary" if has_s3 else "primary", disabled=(is_running or has_s3), use_container_width=True)
            res["sub_save"] = c2.button("💾 Enregistrer" if fr else "💾 Save Model", key="btn_st_save", type="primary" if has_s3 else "secondary", disabled=(is_running or not has_s3), use_container_width=True)

    return res

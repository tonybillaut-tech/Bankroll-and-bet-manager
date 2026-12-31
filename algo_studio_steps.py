import streamlit as st
from algo_studio_loader import render_csv_and_bot_loader
from moteur import CHAMPIONNATS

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

def _get_b_options_and_excl(eval_rnd: str, eval_bk: str, eval_csv: str, opt_bench: str, opt_bk: str, opt_csv: str) -> tuple:
    em = st.session_state.get("st_eval_mode", eval_rnd)
    used_ligs = set(st.session_state.get("st_sample_a_keys") or []) if em == eval_rnd else set()
    opts = [opt_bench]
    if em != eval_bk:
        opts.append(opt_bk)
    opts += [k for k in CHAMPIONNATS.keys() if k not in used_ligs] + [opt_csv]
    excl_csv = None
    if em == eval_csv:
        up_a = st.session_state.get("st_sample_a_csv_up")
        excl_csv = up_a.name if up_a is not None else st.session_state.get("st_sample_a_csv_bot_sel")
    return opts, excl_csv

def render_active_step_box(step: int, is_running: bool, fr: bool) -> dict:
    eval_rnd = "🎲 Échantillon Aléatoire A (4 ligues)" if fr else "🎲 Random Sample A (4 leagues)"
    eval_bk = "📋 Ma Bankroll réelle" if fr else "📋 My Real Bankroll"
    eval_csv = "📁 Fichier CSV / Bot Auto" if fr else "📁 CSV File / Auto Bot"
    opt_bench = "🎲 Échantillon Aléatoire B (≠ A, Anti-Surapprentissage)" if fr else "🎲 Random Sample B (≠ A, Anti-Overfitting)"
    opt_bk = "📋 Ma Bankroll réelle (Multi-ligues)" if fr else "📋 My Real Bankroll (Multi-league)"
    opt_csv = "📁 Fichier CSV / Bot Auto" if fr else "📁 CSV File / Auto Bot"

    base = st.session_state.get("st_bk_baseline")
    has_s1 = isinstance(base, dict) and int(base.get("valid_matches", 0) or 0) > 0
    has_s2 = isinstance(st.session_state.get("st_last_bt"), tuple)
    has_s3 = isinstance(st.session_state.get("st_last_bk"), tuple)

    is_sa = st.session_state.get("st_eval_mode", eval_rnd) in (eval_rnd, eval_csv)
    lig_test = st.session_state.get("st_test_lig", opt_bench)
    res = {"sub_bk_init": False, "sub_opt": False, "sub_bk_val": False, "sub_save": False, "is_sample_a": is_sa, "lig_test": lig_test, "opt_bk_label": opt_bk, "opt_bench_label": opt_bench, "opt_csv_label": opt_csv}

    with st.container(border=True):
        if step == 1:
            st.markdown(f"**1️⃣ {'Étape 1/3 • Point de départ (Échantillon A)' if fr else 'Step 1/3 • Starting Baseline (Sample A)'}**")
            em = pick_no_kb("🎯 Terrain de référence (A)" if fr else "🎯 Reference ground (A)", [eval_rnd, eval_bk, eval_csv], "st_eval_mode", disabled=(is_running or has_s1))
            is_csv_a, is_sa = (em == eval_csv), em in (eval_rnd, eval_csv)
            st.session_state["st_eval_is_csv_a"] = is_csv_a
            res["is_sample_a"] = is_sa
            ok_a = render_csv_and_bot_loader((is_running or has_s1), fr, pick_no_kb, prefix="st_sample_a_csv") if is_csv_a else True
            if em == eval_rnd and st.session_state.get("st_sample_a_keys"):
                st.caption(f"🧪 **Échantillon A :** {' + '.join(st.session_state['st_sample_a_keys'])}")
            lbl1 = ("✅ Étape 1 validée" if fr else "✅ Step 1 completed") if has_s1 else (("🧪 Évaluer sur A" if is_sa else "📋 Évaluer ma Bankroll") if fr else "🧪 Test Baseline")
            res["sub_bk_init"] = st.button(lbl1, key="btn_st_bk_init", type="secondary" if has_s1 else "primary", disabled=(is_running or has_s1 or not ok_a), use_container_width=True)

        elif step == 2:
            st.markdown(f"**2️⃣ {'Étape 2/3 • Optimisation IA (Échantillon B)' if fr else 'Step 2/3 • AI Optimization (Sample B)'}**")
            b_opts, excl_csv = _get_b_options_and_excl(eval_rnd, eval_bk, eval_csv, opt_bench, opt_bk, opt_csv)
            lig_test = pick_no_kb("🎯 Terrain d'entraînement (B)" if fr else "🎯 Training ground (B)", b_opts, "st_test_lig", disabled=(is_running or has_s2))
            res["lig_test"] = lig_test
            ok_b = render_csv_and_bot_loader((is_running or has_s2), fr, pick_no_kb, prefix="st_custom_csv", exclude_item=excl_csv) if lig_test == opt_csv else True
            lbl2 = ("✅ Étape 2 terminée" if fr else "✅ Step 2 completed") if has_s2 else ("✨ Lancer l'optimisation sur B" if fr else "✨ Optimize on B")
            res["sub_opt"] = st.button(lbl2, key="btn_st_opt", type="secondary" if has_s2 else "primary", disabled=(is_running or has_s2 or not ok_b), use_container_width=True)

        elif step == 3:
            st.markdown(f"**3️⃣ {'Étape 3/3 • Validation sur A & Sauvegarde' if fr else 'Step 3/3 • Validate on A & Save'}**")
            c1, c2 = st.columns(2)
            lbl3 = ("✅ Étape 3 validée" if fr else "✅ Step 3 validated") if has_s3 else (("🔄 Tester sur A" if is_sa else "🔄 Tester Bankroll") if fr else "🔄 Validate on A")
            res["sub_bk_val"] = c1.button(lbl3, key="btn_st_bk_val", type="secondary" if has_s3 else "primary", disabled=(is_running or has_s3), use_container_width=True)
            res["sub_save"] = c2.button("💾 Enregistrer" if fr else "💾 Save Model", key="btn_st_save", type="primary" if has_s3 else "secondary", disabled=(is_running or not has_s3), use_container_width=True)

    return res

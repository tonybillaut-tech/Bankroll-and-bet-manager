import pkgutil, importlib
import pandas as pd
import streamlit as st
from check_calib_ui import render_calibration_summary
from database import load_db
from i18n import get_lang

SKIP_BATCH = {
    "auto_check", "app", "auto_train", "auto_train_league", "auto_train_helpers",
    "auto_train_report", "train_cloud", "run_tournoi_gha", "genesis_v2",
    "genesis_v3", "genesis_v3_core", "reset_v9", "bt_tournoi_bg"
}

def _get_submods() -> tuple:
    fn_files = fn_eng = fn_dry = fn_api = fn_qual = None
    imp_errs = []
    for _, mn, _ in pkgutil.iter_modules(["."]):
        if mn in SKIP_BATCH or not (mn.startswith("check_") or mn.startswith("auto_check")):
            continue
        try:
            mod = importlib.import_module(mn)
            importlib.reload(mod)
            if not fn_files and hasattr(mod, "check_files_and_modules"): fn_files = getattr(mod, "check_files_and_modules")
            if not fn_eng and hasattr(mod, "check_engines_and_sim"): fn_eng = getattr(mod, "check_engines_and_sim")
            if not fn_dry and hasattr(mod, "run_all_tabs_dryrun"): fn_dry = getattr(mod, "run_all_tabs_dryrun")
            if not fn_api and hasattr(mod, "check_api_keys"): fn_api = getattr(mod, "check_api_keys")
            if not fn_qual and hasattr(mod, "check_dataset_quality_benchmark"): fn_qual = getattr(mod, "check_dataset_quality_benchmark")
        except Exception as e:
            imp_errs.append(f"{mn}: {e}")
    return fn_files, fn_eng, fn_dry, fn_api, fn_qual, imp_errs

def render_autocheck_panel(user: str):
    fr = get_lang() == "fr"
    if not st.session_state.get("show_autocheck"):
        if st.button("🩺 Lancer le Diagnostic Complet" if fr else "🩺 Run Full Diagnostic", use_container_width=True, key="btn_run_autocheck"):
            st.session_state["show_autocheck"] = True
            st.rerun()
        return

    if st.button("🔼 Réduire le diagnostic" if fr else "🔼 Collapse diagnostic", use_container_width=True, key="btn_hide_autocheck"):
        st.session_state["show_autocheck"] = False
        st.rerun()

    qual_rows = []
    with st.spinner("Diagnostic en cours..." if fr else "Running diagnostics..."):
        fn_files, fn_eng, fn_dry, fn_api, fn_qual, imp_errs = _get_submods()
        db = load_db() or {}
        checks = [(f"⚠️ Import {err.split(':')[0]}", False, err) for err in imp_errs]
        for label_err, runner in (
            ("Clés API", lambda: [fn_api(fr)] if fn_api else []),
            ("Fichiers & Modules", lambda: fn_files(fr) if fn_files else []),
            ("Moteurs & Simulation", lambda: fn_eng(db, user, fr) if fn_eng else []),
            ("Dry-Run Onglets", lambda: [fn_dry(user, fr)] if fn_dry else []),
        ):
            try: checks.extend(runner())
            except Exception as e: checks.append((f"⚠️ {label_err}", False, f"{type(e).__name__}: {e}"))
        if fn_qual:
            try:
                q_res = fn_qual(fr)
                checks.append((q_res[0], q_res[1], q_res[2]))
                if len(q_res) > 3 and isinstance(q_res[3], list):
                    qual_rows = q_res[3]
            except Exception as e:
                checks.append(("⚠️ Qualité Datasets", False, f"{type(e).__name__}: {e}"))

    ok_cnt = sum(1 for _, ok, _ in checks if ok)
    st.markdown(f"### {'✅' if ok_cnt == len(checks) else '⚠️'} Bilan : {ok_cnt}/{len(checks)} OK")
    for title, ok, detail in checks:
        (st.success if ok else st.error)(f"**{title}** — {detail}")
    if qual_rows:
        st.dataframe(pd.DataFrame(qual_rows), use_container_width=True, hide_index=True)
    render_calibration_summary(db, fr)

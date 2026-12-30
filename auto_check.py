import pkgutil, importlib
import pandas as pd
import streamlit as st
from database import load_db
from i18n import get_lang
from post_match_calibrator import _CALIB_FILE, _load_calib_db, bootstrap_calibration_from_db, compute_engine_weights

SKIP_BATCH = {
    "auto_check", "app", "auto_train", "auto_train_league", "auto_train_helpers",
    "auto_train_report", "train_cloud", "run_tournoi_gha", "genesis_v2",
    "genesis_v3", "genesis_v3_core", "reset_v9", "bt_tournoi_bg"
}

def _get_submods() -> tuple:
    fn_files = fn_eng = fn_dry = fn_api = None
    for _, mn, _ in pkgutil.iter_modules(["."]):
        if mn in SKIP_BATCH or not (mn.startswith("check_") or mn.startswith("auto_check")):
            continue
        try:
            mod = importlib.import_module(mn)
            if not fn_files and hasattr(mod, "check_files_and_modules"): fn_files = getattr(mod, "check_files_and_modules")
            if not fn_eng and hasattr(mod, "check_engines_and_sim"): fn_eng = getattr(mod, "check_engines_and_sim")
            if not fn_dry and hasattr(mod, "run_all_tabs_dryrun"): fn_dry = getattr(mod, "run_all_tabs_dryrun")
            if not fn_api and hasattr(mod, "check_api_keys"): fn_api = getattr(mod, "check_api_keys")
        except Exception:
            continue
    return fn_files, fn_eng, fn_dry, fn_api

def _render_calibration_summary(db: dict, fr: bool):
    st.divider()
    st.markdown("#### 🎯 Calibration Post-Match (Brier Score & Biais)" if fr else "#### 🎯 Post-Match Calibration (Brier Score & Bias)")
    cal_db = _load_calib_db()
    rows = []
    for lg, engines in cal_db.items():
        if not isinstance(engines, dict):
            continue
        weights = compute_engine_weights(list(engines.keys()), lg)
        for eng, st_e in engines.items():
            n = int(st_e.get("n", 0))
            if n <= 0:
                continue
            brier = float(st_e.get("sum_brier", 0.0)) / n
            bias = float(st_e.get("sum_bias", 0.0)) / n
            rows.append({
                "Ligue": lg,
                "Moteur": eng,
                "Verdicts": n,
                "Brier": round(brier, 4),
                "Biais": f"{bias * 100:+.1f}%",
                "Poids": f"{weights.get(eng, 0.0) * 100:.0f}%",
            })
    if rows:
        df_cal = pd.DataFrame(rows).sort_values(["Ligue", "Brier"]).reset_index(drop=True)
        st.dataframe(df_cal, use_container_width=True, hide_index=True)
    else:
        st.info("Aucun verdict enregistré pour le moment." if fr else "No settled verdicts recorded yet.")

    if st.button("🔄 Recalculer depuis l'historique Supabase" if fr else "🔄 Rebuild from Supabase history", key="btn_rebuild_calib", use_container_width=True):
        if _CALIB_FILE.exists():
            _CALIB_FILE.unlink()
        nb = bootstrap_calibration_from_db(db)
        st.success(f"✅ {nb} verdicts analysés !" if fr else f"✅ {nb} verdicts analyzed!")
        st.rerun()

def render_autocheck_panel(user: str):
    fr = get_lang() == "fr"
    if not st.session_state.get("show_autocheck"):
        lbl_btn = "🩺 Lancer le Diagnostic Complet" if fr else "🩺 Run Full Diagnostic"
        if st.button(lbl_btn, use_container_width=True, key="btn_run_autocheck"):
            st.session_state["show_autocheck"] = True
            st.rerun()
        return

    if st.button("🔼 Réduire le diagnostic" if fr else "🔼 Collapse diagnostic", use_container_width=True, key="btn_hide_autocheck"):
        st.session_state["show_autocheck"] = False
        st.rerun()

    with st.spinner("Diagnostic en cours..." if fr else "Running diagnostics..."):
        fn_files, fn_eng, fn_dry, fn_api = _get_submods()
        db = load_db() or {}
        checks = []
        for label_err, runner in (
            ("Clés API", lambda: [fn_api(fr)] if fn_api else []),
            ("Fichiers & Modules", lambda: fn_files(fr) if fn_files else []),
            ("Moteurs & Simulation", lambda: fn_eng(db, user, fr) if fn_eng else []),
            ("Dry-Run Onglets", lambda: [fn_dry(user, fr)] if fn_dry else []),
        ):
            try: checks.extend(runner())
            except Exception as e: checks.append((f"⚠️ {label_err}", False, f"{type(e).__name__}: {e}"))

    ok_cnt = sum(1 for _, ok, _ in checks if ok)
    st.markdown(f"### {'✅' if ok_cnt == len(checks) else '⚠️'} Bilan : {ok_cnt}/{len(checks)} OK")
    for title, ok, detail in checks:
        (st.success if ok else st.error)(f"**{title}** — {detail}")
    _render_calibration_summary(db, fr)

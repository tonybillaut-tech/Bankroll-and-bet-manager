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

HUMAN_LABELS = {"👤 Humain", "Humain", "human"}

def _is_human_engine(engine_name: str) -> bool:
    clean = str(engine_name or "").strip()
    return clean in HUMAN_LABELS or "humain" in clean.lower()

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

def _render_calibration_commentary(cal_db: dict, fr: bool):
    glob = cal_db.get("GLOBAL") if isinstance(cal_db, dict) else None
    if not isinstance(glob, dict) or not glob:
        return

    summary = []
    for eng, st_e in glob.items():
        if _is_human_engine(eng):
            continue
        n = int(st_e.get("n", 0))
        if n > 0:
            summary.append({
                "eng": eng,
                "n": n,
                "brier": float(st_e.get("sum_brier", 0.0)) / n,
                "bias": float(st_e.get("sum_bias", 0.0)) / n,
            })
    if not summary:
        return

    best = min(summary, key=lambda x: (x["brier"], -x["n"]))
    active_cnt = sum(1 for x in summary if x["n"] >= 12)
    top_n = max(summary, key=lambda x: x["n"])

    lines = []
    if fr:
        lines.append(f"🏆 **Plus précis (GLOBAL — Algorithmes)** : **{best['eng']}** avec un Brier Score de **{best['brier']:.3f}** (*{best['n']} verdict{'s' if best['n'] > 1 else ''}*).")
        if best["brier"] < 0.20:
            lines.append("🟢 **Qualité prédictive solide** : score inférieur à `0.200` (nettement meilleur que le hasard `0.250`).")
        elif best["brier"] > 0.28:
            lines.append("🟠 **Prudence requise** : Brier élevé sur cet échantillon encore court (effet de variance sur quelques pertes).")

        if active_cnt > 0:
            lines.append(f"🎯 **Auto-correction active** sur **{active_cnt} moteur(s)** (seuil ≥ 12 verdicts atteint).")
        else:
            rem = max(1, 12 - top_n["n"])
            lines.append(f"🛡️ **Bouclier anti-surapprentissage en veille** : encore **{rem} verdict(s)** sur **{top_n['eng']}** (*{top_n['n']}/12*) avant d'activer l'ajustement automatique des probabilités.")
    else:
        lines.append(f"🏆 **Most accurate (GLOBAL — Algorithms)**: **{best['eng']}** with a Brier Score of **{best['brier']:.3f}** (*{best['n']} verdict{'s' if best['n'] > 1 else ''}*).")
        if active_cnt > 0:
            lines.append(f"🎯 **Auto-calibration active** on **{active_cnt} engine(s)** (≥ 12 verdicts threshold reached).")
        else:
            rem = max(1, 12 - top_n["n"])
            lines.append(f"🛡️ **Anti-overfitting guard standing by**: **{rem} more verdict(s)** needed on **{top_n['eng']}** (*{top_n['n']}/12*) before probability adjustment activates.")

    st.info("\n\n".join(lines))

def _render_human_benchmark(human_rows: list, algo_rows: list, fr: bool):
    if not human_rows:
        return

    st.markdown(
        "##### 🧭 Benchmark de Référence : 👤 Humain vs Algorithmes *(exclu du calcul des poids)*"
        if fr else
        "##### 🧭 Reference Benchmark: 👤 Human vs Algorithms *(excluded from engine weights)*"
    )

    glob_human = next((r for r in human_rows if r["Ligue"] == "GLOBAL"), human_rows[0])
    glob_algos = [r for r in algo_rows if r["Ligue"] == glob_human["Ligue"]]

    if glob_algos:
        best_algo = min(glob_algos, key=lambda x: x["Brier"])
        delta_brier = glob_human["Brier"] - best_algo["Brier"]
        c1, c2, c3 = st.columns(3)
        c1.metric(
            f"👤 Humain ({glob_human['Ligue']})" if fr else f"👤 Human ({glob_human['Ligue']})",
            f"{glob_human['Brier']:.4f}",
            f"{glob_human['Verdicts']} verdict{'s' if glob_human['Verdicts'] > 1 else ''} | Biais {glob_human['Biais']}",
            delta_color="off",
        )
        c2.metric(
            f"🤖 Meilleur IA ({best_algo['Moteur']})" if fr else f"🤖 Best AI ({best_algo['Moteur']})",
            f"{best_algo['Brier']:.4f}",
            f"{delta_brier:+.4f} vs Humain" if fr else f"{delta_brier:+.4f} vs Human",
            delta_color="inverse",
        )
        c3.metric(
            "Écart de Précision" if fr else "Accuracy Edge",
            "IA devant" if delta_brier > 0 else ("Humain devant" if delta_brier < 0 else "Égalité")
            if fr else
            ("AI ahead" if delta_brier > 0 else ("Human ahead" if delta_brier < 0 else "Tie")),
            f"{abs(delta_brier):.4f} Brier",
            delta_color="off",
        )

    if len(human_rows) > 1 or not glob_algos:
        df_hum = pd.DataFrame(human_rows).sort_values(["Ligue", "Brier"]).reset_index(drop=True)
        st.dataframe(df_hum, use_container_width=True, hide_index=True)

def _render_calibration_summary(db: dict, fr: bool):
    st.divider()
    st.markdown("#### 🎯 Calibration Post-Match (Brier Score & Biais)" if fr else "#### 🎯 Post-Match Calibration (Brier Score & Bias)")
    cal_db = _load_calib_db()
    algo_rows = []
    human_rows = []

    for lg, engines in cal_db.items():
        if not isinstance(engines, dict):
            continue

        algo_keys = [eng for eng in engines.keys() if not _is_human_engine(eng)]
        weights = compute_engine_weights(algo_keys, lg) if algo_keys else {}

        for eng, st_e in engines.items():
            n = int(st_e.get("n", 0))
            if n <= 0:
                continue
            brier = float(st_e.get("sum_brier", 0.0)) / n
            bias = float(st_e.get("sum_bias", 0.0)) / n

            if _is_human_engine(eng):
                human_rows.append({
                    "Ligue": lg,
                    "Référence": eng,
                    "Verdicts": n,
                    "Brier": round(brier, 4),
                    "Biais": f"{bias * 100:+.1f}%",
                })
            else:
                algo_rows.append({
                    "Ligue": lg,
                    "Moteur": eng,
                    "Verdicts": n,
                    "Brier": round(brier, 4),
                    "Biais": f"{bias * 100:+.1f}%",
                    "Poids": f"{weights.get(eng, 0.0) * 100:.0f}%",
                })

    if algo_rows or human_rows:
        if algo_rows:
            df_cal = pd.DataFrame(algo_rows).sort_values(["Ligue", "Brier"]).reset_index(drop=True)
            st.dataframe(df_cal, use_container_width=True, hide_index=True)
            _render_calibration_commentary(cal_db, fr)
        else:
            st.info("Aucun verdict algorithmique enregistré pour le moment." if fr else "No algorithmic verdicts recorded yet.")

        _render_human_benchmark(human_rows, algo_rows, fr)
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

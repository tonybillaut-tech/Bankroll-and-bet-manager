import copy
import streamlit as st
from moteur import CHAMPIONNATS, fetch_matches
from algo_studio_csv import normalize_custom_csv, load_benchmark_leagues
from algo_studio_loader import load_dataset_df

def resolve_prefix_df(prefix: str):
    df = st.session_state.get(f"{prefix}_df")
    if df is not None and len(df) > 0:
        return df
    path = str(st.session_state.get(f"{prefix}_path") or "")
    if path:
        df_reloaded = load_dataset_df(path)
        if not df_reloaded.empty:
            st.session_state[f"{prefix}_df"] = df_reloaded
            return df_reloaded
    return None

def prepare_studio_ctx(job_type: str, db: dict, u_data: dict, lig_test: str, algo_name: str, genes_cur: dict, fr: bool, use_sample_a: bool, ukey: str) -> dict:
    keys_a = list(st.session_state.get("st_sample_a_keys") or [])
    em_str = str(st.session_state.get("st_eval_mode") or "")
    is_csv_a = bool(st.session_state.get("st_eval_is_csv_a")) or ("CSV" in em_str) or bool(st.session_state.get("st_sample_a_csv_path"))
    preloaded_df, bench_dfs, bench_label, dfs_a, lbl_a = None, {}, lig_test, {}, ""

    if use_sample_a or job_type in ("sa_init", "sa_val"):
        if is_csv_a:
            df_a = normalize_custom_csv(resolve_prefix_df("st_sample_a_csv"))
            nm_a = str(st.session_state.get("st_sample_a_csv_name") or (keys_a[0] if keys_a else "CSV_A")).strip()
            if df_a is None or df_a.empty:
                raise ValueError("Fichier CSV (A) introuvable après redémarrage : recharge le fichier à l'Étape 1." if fr else "CSV file (A) missing after restart: reload the file at Step 1.")
            dfs_a, lbl_a, keys_a = {nm_a: df_a}, f"📄 {nm_a}", [nm_a]
            st.session_state["st_eval_is_csv_a"] = True
            st.session_state["st_sample_a_keys"] = keys_a
        else:
            valid_keys_a = [k for k in keys_a if k in CHAMPIONNATS]
            dfs_a, lbl_a = load_benchmark_leagues(4, fixed_keys=valid_keys_a or None)
            if not dfs_a:
                raise ValueError("Impossible de charger l'Échantillon A." if fr else "Could not load Sample A.")
            keys_a = list(dfs_a.keys())
            st.session_state["st_sample_a_keys"] = keys_a

    if job_type == "opt":
        if not CHAMPIONNATS.get(lig_test):
            raise ValueError(f"Championnat inconnu : {lig_test}")
        preloaded_df, err_f = fetch_matches(CHAMPIONNATS[lig_test])
        if preloaded_df is None or preloaded_df.empty:
            raise ValueError(f"Données indisponibles pour {lig_test} ({err_f})." if fr else f"No data for {lig_test} ({err_f}).")
    elif job_type == "opt_csv":
        nm_b = str(st.session_state.get("st_custom_csv_name") or "CSV").strip()
        if use_sample_a and is_csv_a and nm_b == str(st.session_state.get("st_sample_a_csv_name") or "").strip():
            raise ValueError("Anti-surapprentissage : l'Échantillon B doit différer du CSV A." if fr else "Anti-overfitting: Sample B must differ from Sample A CSV.")
        preloaded_df = normalize_custom_csv(resolve_prefix_df("st_custom_csv"))
        if preloaded_df is None or preloaded_df.empty:
            raise ValueError("Fichier CSV (B) vide ou invalide." if fr else "CSV file (B) empty or invalid.")
    elif job_type == "opt_bench":
        bench_dfs, bench_label = load_benchmark_leagues(4, exclude=keys_a if (use_sample_a and not is_csv_a) else None)
        if not bench_dfs:
            raise ValueError("Impossible de charger l'Échantillon B." if fr else "Could not load Sample B.")

    return {
        "job_type": job_type, "db": dict(db) if isinstance(db, dict) else {},
        "u_data": copy.deepcopy(u_data) if isinstance(u_data, dict) else {},
        "lig_test": lig_test, "algo_name": algo_name, "genes_cur": dict(genes_cur or {}),
        "fr": fr, "use_sample_a": use_sample_a, "ukey": ukey,
        "has_baseline": bool(st.session_state.get("st_bk_baseline")),
        "keys_a": keys_a, "dfs_a": dfs_a, "lbl_a": lbl_a,
        "preloaded_df": preloaded_df, "bench_dfs": bench_dfs, "bench_label": bench_label,
    }

import copy, html, json, threading, time, uuid
import streamlit as st
import streamlit.components.v1 as components
from moteur import CHAMPIONNATS, fetch_matches
from algo_studio_csv import normalize_custom_csv, load_benchmark_leagues
from algo_studio_loader import load_dataset_df
from algo_studio_res import apply_genes_to_state
from algo_studio_worker import run_studio_worker

_JOBS_LOCK = threading.Lock()
_MAX_JOB_TTL = 420.0

@st.cache_resource
def _studio_jobs() -> dict:
    return {}

def _job_key(ukey: str = "") -> str:
    clean_u = str(ukey or st.session_state.get("_studio_ukey") or "").strip().lower()
    if clean_u:
        st.session_state["_studio_ukey"] = clean_u
        return f"user:{clean_u}"
    sid = st.session_state.get("_studio_sid") or uuid.uuid4().hex
    st.session_state["_studio_sid"] = sid
    return f"sid:{sid}"

def _get_my_job(ukey: str = "") -> dict | None:
    jkey = _job_key(ukey)
    with _JOBS_LOCK:
        cur = _studio_jobs().get(jkey)
        if not isinstance(cur, dict):
            return None
        if cur.get("run") and (time.time() - float(cur.get("ts", time.time()))) > _MAX_JOB_TTL:
            cur["run"] = False
            cur["err"] = "Délai d'exécution dépassé (timeout serveur)."
            cur["ts"] = time.time()
        return cur

def is_studio_job_running(ukey: str = "") -> bool:
    cur = _get_my_job(ukey)
    return bool(cur and cur.get("run"))

def _resolve_prefix_df(prefix: str):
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

def launch_studio_job(job_type: str, db: dict, u_data: dict, lig_test: str, algo_name: str, genes_cur: dict, fr: bool, use_sample_a: bool = True, ukey: str = ""):
    jobs = _studio_jobs()
    jkey = _job_key(ukey)
    now = time.time()

    with _JOBS_LOCK:
        for k in [k for k, v in list(jobs.items()) if isinstance(v, dict) and not v.get("run") and (now - float(v.get("ts", now))) > 1800]:
            jobs.pop(k, None)
        existing = jobs.get(jkey)
        if isinstance(existing, dict) and existing.get("run") and (now - float(existing.get("ts", now))) <= _MAX_JOB_TTL:
            return
        job = {"run": True, "ts": now, "pct": 5, "msg": "Préparation des données..." if fr else "Preparing data...", "type": job_type, "res": None, "err": ""}
        jobs[jkey] = job

    keys_a = list(st.session_state.get("st_sample_a_keys") or [])
    is_csv_a = bool(st.session_state.get("st_eval_is_csv_a"))
    preloaded_df, bench_dfs, bench_label, dfs_a, lbl_a = None, {}, lig_test, {}, ""
    try:
        if use_sample_a or job_type in ("sa_init", "sa_val"):
            if is_csv_a:
                raw_a = _resolve_prefix_df("st_sample_a_csv")
                df_a_norm = normalize_custom_csv(raw_a)
                csv_a_nm = str(st.session_state.get("st_sample_a_csv_name") or "CSV_A").strip()
                if df_a_norm is None or df_a_norm.empty:
                    raise ValueError("Fichier CSV (A) introuvable : reviens à l'Étape 1 pour le re-sélectionner." if fr else "CSV file (A) missing: go back to Step 1 to re-select it.")
                dfs_a, lbl_a, keys_a = {csv_a_nm: df_a_norm}, f"📄 {csv_a_nm}", [csv_a_nm]
                st.session_state["st_sample_a_keys"] = keys_a
            else:
                dfs_a, lbl_a = load_benchmark_leagues(4, fixed_keys=keys_a if keys_a else None)
                if not dfs_a:
                    raise ValueError("Impossible de charger l'Échantillon A." if fr else "Could not load Sample A.")
                keys_a = list(dfs_a.keys())
                st.session_state["st_sample_a_keys"] = keys_a

        if job_type == "opt" and CHAMPIONNATS.get(lig_test):
            preloaded_df, _ = fetch_matches(CHAMPIONNATS[lig_test])
        elif job_type == "opt_csv":
            csv_b_nm = str(st.session_state.get("st_custom_csv_name") or "CSV").strip()
            if use_sample_a and is_csv_a and csv_b_nm == str(st.session_state.get("st_sample_a_csv_name") or "").strip():
                raise ValueError("Anti-surapprentissage : l'Échantillon B doit être différent du CSV utilisé pour A." if fr else "Anti-overfitting: Sample B must differ from Sample A CSV.")
            preloaded_df = normalize_custom_csv(_resolve_prefix_df("st_custom_csv"))
        elif job_type == "opt_bench":
            bench_dfs, bench_label = load_benchmark_leagues(4, exclude=keys_a if (use_sample_a and not is_csv_a) else None)
            if not bench_dfs:
                raise ValueError("Impossible de charger l'Échantillon B." if fr else "Could not load Sample B.")
    except Exception as e:
        with _JOBS_LOCK:
            job["run"], job["err"], job["ts"] = False, str(e), time.time()
        return

    ctx = {
        "job_type": job_type,
        "db": dict(db) if isinstance(db, dict) else {},
        "u_data": copy.deepcopy(u_data) if isinstance(u_data, dict) else {},
        "lig_test": lig_test,
        "algo_name": algo_name,
        "genes_cur": dict(genes_cur) if isinstance(genes_cur, dict) else {},
        "fr": fr,
        "use_sample_a": use_sample_a,
        "ukey": ukey,
        "has_baseline": bool(st.session_state.get("st_bk_baseline")),
        "keys_a": keys_a,
        "dfs_a": dfs_a,
        "lbl_a": lbl_a,
        "preloaded_df": preloaded_df,
        "bench_dfs": bench_dfs,
        "bench_label": bench_label,
    }
    t = threading.Thread(target=run_studio_worker, args=(job, ctx), daemon=True)
    t.start()

def finalize_studio_job_if_done(fr: bool, ukey: str = ""):
    jobs, jkey = _studio_jobs(), _job_key(ukey)
    with _JOBS_LOCK:
        cur = jobs.get(jkey)
        if not isinstance(cur, dict) or cur.get("run"):
            return
        err = cur.get("err")
        res = cur.get("res")
        jtype = cur.get("type")

    if err:
        st.session_state["_st_err"] = str(err)

    if isinstance(res, dict):
        st.session_state.pop("_st_err", None)
        if jtype in ("opt", "opt_bk", "opt_csv", "opt_bench"):
            if isinstance(res.get("auto_base"), dict) and res["auto_base"].get("valid_matches", 0) > 0:
                st.session_state["st_bk_baseline"] = res["auto_base"]
            st.session_state.pop("st_last_bk", None)
            st.session_state.pop("_st_engine_bench_res", None)
            st.session_state["st_algo_name"] = res["name"]
            st.session_state["st_model_confirmed"] = True
            st.session_state["_st_confirmed_name"] = res["name"]
            apply_genes_to_state(res["best_g"])
            st.session_state["st_last_bt"] = (res["lig"], res["oos_r"])
            st.session_state["st_wizard_step"] = 2
            st.session_state["_st_need_draft_save"] = True
            st.session_state["_st_flash"] = "✨ Optimisation sur B terminée ! Passe à l'Étape 3 pour valider sur A." if fr else "✨ Optimization on B complete! Go to Step 3 to validate on A."
        elif jtype in ("bk_init", "sa_init"):
            st.session_state["st_bk_baseline"] = res["bk_res"]
            st.session_state.pop("st_last_bk", None)
            st.session_state.pop("st_last_bt", None)
            st.session_state.pop("_st_engine_bench_res", None)
            st.session_state["st_model_confirmed"] = True
            st.session_state["st_wizard_step"] = 1
            st.session_state["_st_need_draft_save"] = True
        elif jtype in ("bk_val", "sa_val"):
            st.session_state["st_last_bk"] = (res["name"], res["bk_res"])
            st.session_state.pop("_st_engine_bench_res", None)
            st.session_state["st_algo_name"] = res["name"]
            st.session_state["st_model_confirmed"] = True
            st.session_state["_st_confirmed_name"] = res["name"]
            st.session_state["st_wizard_step"] = 3
            st.session_state["_st_need_draft_save"] = True

    with _JOBS_LOCK:
        jobs.pop(jkey, None)

    try:
        st.rerun()
    except Exception:
        pass

@st.fragment(run_every=1.5)
def _sync_progress_dom(fr: bool, ukey: str = ""):
    cur = _get_my_job(ukey)
    if not isinstance(cur, dict) or not cur.get("run"):
        finalize_studio_job_if_done(fr, ukey)
        return
    pct = max(5, min(99, int(cur.get("pct", 5))))
    safe_msg = json.dumps(html.escape(str(cur.get("msg") or "")))
    components.html(f"""<script>try{{const d=window.parent.document,t=d.getElementById("ss-bg-txt"),b=d.getElementById("ss-bg-bar");if(t)t.innerHTML="🔒 <b>{pct}%</b> • "+{safe_msg};if(b)b.style.width="{pct}%";}}catch(e){{}}</script>""", height=0, width=0)

def poll_studio_job(fr: bool, ukey: str = ""):
    if st.session_state.get("_st_err"):
        st.error(f"⚠️ {st.session_state.pop('_st_err')}")
    cur = _get_my_job(ukey)
    if not isinstance(cur, dict) or not cur.get("run"):
        finalize_studio_job_if_done(fr, ukey)
        return
    pct = max(5, min(99, int(cur.get("pct", 5))))
    safe_msg = html.escape(str(cur.get("msg") or ""))
    st.markdown(f'<div id="ss-bg-box" style="height:54px;box-sizing:border-box;background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:8px 12px;margin-bottom:8px;overflow:hidden;"><div id="ss-bg-txt" style="font-family:sans-serif;font-size:12px;color:#e2e8f0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:6px;">🔒 <b>{pct}%</b> • {safe_msg}</div><div style="width:100%;height:6px;background:#1e293b;border-radius:99px;overflow:hidden;"><div id="ss-bg-bar" style="width:{pct}%;height:100%;background:#10b981;transition:width 0.35s ease;"></div></div></div>', unsafe_allow_html=True)
    _sync_progress_dom(fr, ukey)

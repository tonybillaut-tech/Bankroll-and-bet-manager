import html, json, threading, time, uuid
import streamlit as st
import streamlit.components.v1 as components
from algo_studio_prep import prepare_studio_ctx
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
    with _JOBS_LOCK:
        cur = _studio_jobs().get(_job_key(ukey))
        if not isinstance(cur, dict):
            return None
        if cur.get("run") and (time.time() - float(cur.get("ts", time.time()))) > _MAX_JOB_TTL:
            cur["run"], cur["err"], cur["ts"] = False, "Délai dépassé (timeout).", time.time()
        return cur

def is_studio_job_running(ukey: str = "") -> bool:
    cur = _get_my_job(ukey)
    return bool(cur and cur.get("run"))

def launch_studio_job(job_type: str, db: dict, u_data: dict, lig_test: str, algo_name: str, genes_cur: dict, fr: bool, use_sample_a: bool = True, ukey: str = ""):
    jobs, jkey, now = _studio_jobs(), _job_key(ukey), time.time()
    with _JOBS_LOCK:
        for k in [k for k, v in list(jobs.items()) if isinstance(v, dict) and not v.get("run") and (now - float(v.get("ts", now))) > 1800]:
            jobs.pop(k, None)
        ex = jobs.get(jkey)
        if isinstance(ex, dict) and ex.get("run") and (now - float(ex.get("ts", now))) <= _MAX_JOB_TTL:
            return
        job = {"run": True, "ts": now, "pct": 5, "msg": "Préparation..." if fr else "Preparing...", "type": job_type, "res": None, "err": ""}
        jobs[jkey] = job
    try:
        ctx = prepare_studio_ctx(job_type, db, u_data, lig_test, algo_name, genes_cur, fr, use_sample_a, ukey)
    except Exception as e:
        with _JOBS_LOCK:
            job["run"], job["err"], job["ts"] = False, str(e), time.time()
        return
    with _JOBS_LOCK:
        job["pct"], job["msg"], job["ts"] = 10, ("Optimisation en cours..." if fr else "Optimizing..."), time.time()
    threading.Thread(target=run_studio_worker, args=(job, ctx), daemon=True).start()

def finalize_studio_job_if_done(fr: bool, ukey: str = ""):
    jobs, jkey = _studio_jobs(), _job_key(ukey)
    with _JOBS_LOCK:
        cur = jobs.get(jkey)
        if not isinstance(cur, dict) or cur.get("run"):
            return
        err, res, jtype = cur.get("err"), cur.get("res"), cur.get("type")
        jobs.pop(jkey, None)
    if err:
        st.session_state["_st_err"] = str(err); st.rerun(); return
    if isinstance(res, dict):
        st.session_state.pop("_st_err", None)
        if jtype in ("opt", "opt_bk", "opt_csv", "opt_bench"):
            if isinstance(res.get("auto_base"), dict) and res["auto_base"].get("valid_matches", 0) > 0:
                st.session_state["st_bk_baseline"] = res["auto_base"]
            st.session_state.pop("st_last_bk", None); st.session_state.pop("_st_engine_bench_res", None)
            st.session_state["st_algo_name"] = res["name"]; st.session_state["st_model_confirmed"] = True; st.session_state["_st_confirmed_name"] = res["name"]
            apply_genes_to_state(res["best_g"])
            st.session_state["st_last_bt"] = (res["lig"], res["oos_r"]); st.session_state["st_wizard_step"] = 2; st.session_state["_st_need_draft_save"] = True
            st.session_state["_st_flash"] = "✨ Optimisation sur B terminée ! Passe à l'Étape 3." if fr else "✨ Optimization on B complete! Go to Step 3."
        elif jtype in ("bk_init", "sa_init"):
            st.session_state["st_bk_baseline"] = res["bk_res"]; st.session_state.pop("st_last_bk", None); st.session_state.pop("st_last_bt", None); st.session_state.pop("_st_engine_bench_res", None)
            st.session_state["st_model_confirmed"] = True; st.session_state["st_wizard_step"] = 1; st.session_state["_st_need_draft_save"] = True
        elif jtype in ("bk_val", "sa_val"):
            st.session_state["st_last_bk"] = (res["name"], res["bk_res"]); st.session_state.pop("_st_engine_bench_res", None)
            st.session_state["st_algo_name"] = res["name"]; st.session_state["st_model_confirmed"] = True; st.session_state["_st_confirmed_name"] = res["name"]
            st.session_state["st_wizard_step"] = 3; st.session_state["_st_need_draft_save"] = True
        st.rerun()

@st.fragment(run_every=1.5)
def _sync_progress_dom(fr: bool, ukey: str = ""):
    cur = _get_my_job(ukey)
    if not isinstance(cur, dict) or not cur.get("run"):
        finalize_studio_job_if_done(fr, ukey); return
    pct = max(5, min(99, int(cur.get("pct", 5))))
    safe_msg = json.dumps(html.escape(str(cur.get("msg") or "")))
    components.html(f"""<script>try{{const d=window.parent.document,t=d.getElementById("ss-bg-txt"),b=d.getElementById("ss-bg-bar");if(t)t.innerHTML="🔒 <b>{pct}%</b> • "+{safe_msg};if(b)b.style.width="{pct}%";}}catch(e){{}}</script>""", height=0, width=0)

def poll_studio_job(fr: bool, ukey: str = ""):
    if st.session_state.get("_st_err"):
        st.error(f"⚠️ {st.session_state.pop('_st_err')}")
    cur = _get_my_job(ukey)
    if not isinstance(cur, dict) or not cur.get("run"):
        finalize_studio_job_if_done(fr, ukey); return
    pct = max(5, min(99, int(cur.get("pct", 5))))
    safe_msg = html.escape(str(cur.get("msg") or ""))
    st.markdown(f'<div id="ss-bg-box" style="height:54px;box-sizing:border-box;background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:8px 12px;margin-bottom:8px;overflow:hidden;"><div id="ss-bg-txt" style="font-family:sans-serif;font-size:12px;color:#e2e8f0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:6px;">🔒 <b>{pct}%</b> • {safe_msg}</div><div style="width:100%;height:6px;background:#1e293b;border-radius:99px;overflow:hidden;"><div id="ss-bg-bar" style="width:{pct}%;height:100%;background:#10b981;transition:width 0.35s ease;"></div></div></div>', unsafe_allow_html=True)
    _sync_progress_dom(fr, ukey)

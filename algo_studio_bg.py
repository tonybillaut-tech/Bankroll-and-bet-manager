import html
import json
import threading
import time
import uuid
import streamlit as st
import streamlit.components.v1 as components
from streamlit.runtime.scriptrunner import add_script_run_ctx
from moteur import CHAMPIONNATS, fetch_matches
from algo_studio_csv import normalize_custom_csv, load_benchmark_leagues, eval_sample_a
from algo_studio_lab import optimize_custom_algo, optimize_on_benchmark_leagues
from algo_studio_bk import optimize_on_bankroll, replay_custom_on_bankroll
from algo_studio_res import apply_genes_to_state

@st.cache_resource
def _studio_jobs() -> dict:
    return {}

def _get_session_id() -> str:
    sid = st.session_state.get("_studio_sid")
    if not sid:
        sid = uuid.uuid4().hex
        st.session_state["_studio_sid"] = sid
    return str(sid)

def _cleanup_stale_jobs(jobs: dict, max_age_sec: float = 1800.0):
    now = time.time()
    stale = [
        k for k, v in list(jobs.items())
        if isinstance(v, dict) and not v.get("run") and (now - float(v.get("ts", now))) > max_age_sec
    ]
    for k in stale:
        jobs.pop(k, None)

def _get_my_job() -> dict | None:
    cur = _studio_jobs().get(_get_session_id())
    return cur if isinstance(cur, dict) else None

def is_studio_job_running() -> bool:
    cur = _get_my_job()
    return bool(cur and cur.get("run"))

def _full_rerun():
    try:
        st.rerun()
    except Exception:
        pass

def launch_studio_job(job_type: str, db: dict, u_data: dict, lig_test: str, algo_name: str, genes_cur: dict, fr: bool, use_sample_a: bool = True):
    jobs = _studio_jobs()
    _cleanup_stale_jobs(jobs)
    sid = _get_session_id()
    if is_studio_job_running():
        return

    has_baseline = bool(st.session_state.get("st_bk_baseline"))
    keys_a = list(st.session_state.get("st_sample_a_keys") or [])
    job = {
        "run": True,
        "ts": time.time(),
        "pct": 5,
        "msg": "Préparation des données..." if fr else "Preparing data...",
        "type": job_type,
        "res": None,
        "err": "",
    }
    jobs[sid] = job
    fd_codes = CHAMPIONNATS.get(lig_test)

    preloaded_df, bench_dfs, bench_label, dfs_a, lbl_a = None, {}, lig_test, {}, ""
    try:
        if use_sample_a or job_type in ("sa_init", "sa_val"):
            dfs_a, lbl_a = load_benchmark_leagues(4, fixed_keys=keys_a if keys_a else None)
            if not dfs_a:
                raise ValueError("Impossible de charger l'Échantillon A." if fr else "Could not load Sample A.")
            keys_a = list(dfs_a.keys())
            st.session_state["st_sample_a_keys"] = keys_a

        if job_type == "opt" and fd_codes:
            preloaded_df, _ = fetch_matches(fd_codes)
        elif job_type == "opt_csv":
            preloaded_df = normalize_custom_csv(st.session_state.get("st_custom_csv_df"))
        elif job_type == "opt_bench":
            bench_dfs, bench_label = load_benchmark_leagues(4, exclude=keys_a if use_sample_a else None)
            if not bench_dfs:
                raise ValueError("Impossible de charger l'Échantillon B." if fr else "Could not load Sample B.")
            job["msg"] = f"🎲 Échantillon B : {bench_label}" if fr else f"🎲 Sample B: {bench_label}"
    except Exception as e:
        job["run"], job["err"], job["ts"] = False, str(e), time.time()
        return

    def _eval_ref(g: dict) -> dict:
        if use_sample_a or job_type in ("sa_init", "sa_val"):
            return eval_sample_a(dfs_a, g, lbl_a)
        return replay_custom_on_bankroll(db, u_data, g)

    def _worker():
        try:
            def _on_prog(p, msg):
                job["pct"] = max(5, min(95, int(p * 95)))
                job["msg"] = msg

            if job_type in ("sa_init", "sa_val", "bk_init", "bk_val"):
                job["msg"] = f"🧪 Évaluation sur A ({lbl_a})..." if use_sample_a else ("📋 Test Bankroll..." if fr else "📋 Testing Bankroll...")
                bk_res = _eval_ref(genes_cur)
                job["res"] = {
                    "bk_res": bk_res if isinstance(bk_res, dict) else {"valid_matches": 0},
                    "name": algo_name or ("Modèle Perso" if fr else "Custom Model"),
                }
                job["pct"] = 100
                return

            auto_base = None
            if not has_baseline:
                job["msg"] = "📋 Mesure référence Avant (A)..." if fr else "📋 Measuring Before baseline (A)..."
                try:
                    auto_base = _eval_ref(genes_cur)
                except Exception:
                    auto_base = None

            if job_type in ("opt", "opt_csv"):
                best_g, oos_r = optimize_custom_algo(preloaded_df, genes_cur, n_iter=36, on_progress=_on_prog)
                lig_out = lig_test
            elif job_type == "opt_bench":
                best_g, oos_r = optimize_on_benchmark_leagues(bench_dfs, genes_cur, n_iter=28, on_progress=_on_prog)
                lig_out = f"🎲 B : {bench_label}"
            else:
                best_g, oos_r = optimize_on_bankroll(u_data, genes_cur, on_progress=_on_prog)
                lig_out = lig_test

            job["pct"] = 97
            job["msg"] = "⚖️ Validation Après sur A..." if fr else "⚖️ Validating After on A..."
            auto_after = None
            try:
                auto_after = _eval_ref(best_g)
            except Exception:
                auto_after = None

            job["res"] = {
                "best_g": best_g,
                "oos_r": oos_r,
                "lig": lig_out,
                "name": algo_name or ("Modèle Perso" if fr else "Custom Model"),
                "auto_base": auto_base,
                "auto_after": auto_after,
            }
            job["pct"] = 100
        except Exception as e:
            job["err"] = str(e)
        finally:
            job["ts"] = time.time()
            job["run"] = False

    t = threading.Thread(target=_worker, daemon=True)
    add_script_run_ctx(t)
    t.start()

def finalize_studio_job_if_done(fr: bool):
    jobs = _studio_jobs()
    sid = _get_session_id()
    cur = jobs.get(sid)
    if not isinstance(cur, dict) or cur.get("run"):
        return
    if cur.get("err"):
        st.error(f"⚠️ {'Erreur' if fr else 'Error'} : {cur.pop('err')}")
    res = cur.pop("res", None)
    jobs.pop(sid, None)
    if isinstance(res, dict):
        jtype = cur.get("type")
        if jtype in ("opt", "opt_bk", "opt_csv", "opt_bench"):
            if isinstance(res.get("auto_base"), dict) and res["auto_base"].get("valid_matches", 0) > 0:
                st.session_state["st_bk_baseline"] = res["auto_base"]
            if isinstance(res.get("auto_after"), dict) and res["auto_after"].get("valid_matches", 0) > 0:
                st.session_state["st_last_bk"] = (res["name"], res["auto_after"])
            st.session_state["st_algo_name"] = res["name"]
            apply_genes_to_state(res["best_g"])
            st.session_state["st_last_bt"] = (res["lig"], res["oos_r"])
            st.session_state["_st_flash"] = "✨ Optimisation sur B terminée ! Voici le comparatif Avant / Après sur A." if fr else "✨ Optimization on B complete! See Before / After comparison on A below."
        elif jtype in ("bk_init", "sa_init"):
            st.session_state["st_bk_baseline"] = res["bk_res"]
            st.session_state["st_last_bk"] = (res["name"], res["bk_res"])
        elif jtype in ("bk_val", "sa_val"):
            st.session_state["st_last_bk"] = (res["name"], res["bk_res"])
        _full_rerun()

@st.fragment(run_every=1.5)
def _sync_progress_dom(fr: bool):
    cur = _get_my_job()
    if not isinstance(cur, dict):
        return
    if not cur.get("run"):
        finalize_studio_job_if_done(fr)
        return
    pct = max(5, min(99, int(cur.get("pct", 5))))
    safe_msg = json.dumps(html.escape(str(cur.get("msg") or "")))
    components.html(f"""<script>try{{const d=window.parent.document,t=d.getElementById("ss-bg-txt"),b=d.getElementById("ss-bg-bar");if(t)t.innerHTML="🔒 <b>{pct}%</b> • "+{safe_msg};if(b)b.style.width="{pct}%";}}catch(e){{}}</script>""", height=0, width=0)

def poll_studio_job(fr: bool):
    cur = _get_my_job()
    if not isinstance(cur, dict):
        return
    if not cur.get("run"):
        finalize_studio_job_if_done(fr)
        return
    pct = max(5, min(99, int(cur.get("pct", 5))))
    safe_msg = html.escape(str(cur.get("msg") or ""))
    st.markdown(f'<div id="ss-bg-box" style="height:54px;box-sizing:border-box;background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:8px 12px;margin-bottom:8px;overflow:hidden;"><div id="ss-bg-txt" style="font-family:sans-serif;font-size:12px;color:#e2e8f0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:6px;">🔒 <b>{pct}%</b> • {safe_msg}</div><div style="width:100%;height:6px;background:#1e293b;border-radius:99px;overflow:hidden;"><div id="ss-bg-bar" style="width:{pct}%;height:100%;background:#10b981;transition:width 0.35s ease;"></div></div></div>', unsafe_allow_html=True)
    _sync_progress_dom(fr)


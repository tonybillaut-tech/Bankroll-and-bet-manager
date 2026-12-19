import threading
import streamlit as st
from streamlit.runtime.scriptrunner import add_script_run_ctx
from moteur import CHAMPIONNATS, fetch_matches
from custom_algo import backtest_custom_algo
from algo_studio_lab import optimize_custom_algo, replay_custom_on_bankroll
from algo_studio_res import apply_genes_to_state

@st.cache_resource
def _studio_jobs() -> dict:
    return {}

def _full_rerun():
    try:
        st.rerun(scope="app")
    except TypeError:
        st.rerun()

def launch_studio_job(job_type: str, db: dict, u_data: dict, lig_test: str, algo_name: str, genes_cur: dict, fr: bool):
    jobs = _studio_jobs()
    # Empêche de relancer un calcul tant que le précédent n'est pas terminé
    if isinstance(jobs.get("active"), dict) and jobs["active"].get("run"):
        return

    job = {
        "run": True,
        "pct": 5,
        "msg": "Préparation des données..." if fr else "Preparing data...",
        "type": job_type,
        "res": None,
        "err": "",
    }
    jobs["active"] = job
    fd_codes = CHAMPIONNATS.get(lig_test)

    preloaded_df = None
    if job_type in ("opt", "test") and fd_codes:
        try:
            preloaded_df, _ = fetch_matches(fd_codes)
        except Exception as e:
            job["run"] = False
            job["err"] = str(e)
            return

    def _worker():
        try:
            def _on_prog(p, msg):
                job["pct"] = max(5, min(99, int(p * 100)))
                job["msg"] = msg

            if job_type == "opt":
                best_g, oos_r = optimize_custom_algo(preloaded_df, genes_cur, n_iter=32, on_progress=_on_prog)
                job["res"] = {"best_g": best_g, "oos_r": oos_r, "lig": lig_test, "name": algo_name}
            elif job_type == "test":
                _on_prog(0.35, f"Simulation {lig_test}..." if fr else f"Simulating {lig_test}...")
                res_bt = backtest_custom_algo(preloaded_df, genes_cur)
                _on_prog(0.95, "Finalisation..." if fr else "Finalizing...")
                job["res"] = {"res_bt": res_bt, "lig": lig_test}
            elif job_type == "bk":
                bk_res = replay_custom_on_bankroll(db, u_data, genes_cur, on_progress=_on_prog)
                job["res"] = {
                    "bk_res": bk_res if isinstance(bk_res, dict) else {"valid_matches": 0},
                    "name": algo_name or ("Modèle Perso" if fr else "Custom Model"),
                }
            job["pct"] = 100
        except Exception as e:
            job["err"] = str(e)
        finally:
            job["run"] = False

    t = threading.Thread(target=_worker, daemon=True)
    add_script_run_ctx(t)
    t.start()

@st.fragment(run_every=1.0)
def poll_studio_job(fr: bool) -> bool:
    jobs = _studio_jobs()
    cur = jobs.get("active")
    if not isinstance(cur, dict):
        return False

    if cur.get("run"):
        pct = max(5, int(cur.get("pct", 5)))
        st.progress(pct, text=f"🔒 {pct}% • {cur.get('msg', '')}")
        return True

    if cur.get("err"):
        st.error(f"⚠️ {'Erreur' if fr else 'Error'} : {cur.pop('err')}")

    res = cur.pop("res", None)
    if isinstance(res, dict):
        jtype = cur.get("type")
        if jtype == "opt":
            st.session_state["st_algo_name"] = res["name"]
            apply_genes_to_state(res["best_g"])
            st.session_state["st_last_bt"] = (f"{res['lig']} (OOS Optimisé)", res["oos_r"])
            st.session_state["_st_flash"] = "✨ Paramètres optimisés sur matchs jamais vus !" if fr else "✨ Parameters optimized on unseen matches!"
        elif jtype == "test":
            st.session_state["st_last_bt"] = (res["lig"], res["res_bt"])
        elif jtype == "bk":
            st.session_state["st_last_bk"] = (res["name"], res["bk_res"])
        _full_rerun()

    return False

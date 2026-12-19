import threading
import streamlit as st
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
    fd_codes = CHAMPIONNATS.get(lig_test)

    # Exécution directe (sans thread) pour Bankroll et Ligue : rapide et accès garanti à st.secrets
    if job_type == "bk":
        with st.spinner("📋 Simulation sur ton historique de bankroll..." if fr else "📋 Replaying on your bankroll history..."):
            try:
                bk_res = replay_custom_on_bankroll(db, u_data, genes_cur)
                st.session_state["st_last_bk"] = (
                    algo_name or ("Modèle Perso" if fr else "Custom Model"),
                    bk_res or {"valid_matches": 0},
                )
            except Exception as e:
                st.session_state["_st_err"] = str(e)
        return

    if job_type == "test":
        with st.spinner(f"▶️ Simulation sur {lig_test}..." if fr else f"▶️ Simulating on {lig_test}..."):
            try:
                df_t, _ = fetch_matches(fd_codes)
                res_bt = backtest_custom_algo(df_t, genes_cur)
                st.session_state["st_last_bt"] = (lig_test, res_bt)
            except Exception as e:
                st.session_state["_st_err"] = str(e)
        return

    # Mode "opt" (32 itérations) : exécution en arrière-plan avec barre de progression
    jobs = _studio_jobs()
    job = {"run": True, "stop": False, "pct": 5, "msg": "Démarrage..." if fr else "Starting...", "type": job_type, "res": None, "err": ""}
    jobs["active"] = job

    def _worker():
        try:
            def _on_prog(p, msg):
                if job.get("stop"):
                    raise InterruptedError("Stopped")
                job["pct"] = max(5, min(99, int(p * 100)))
                job["msg"] = msg

            job["msg"] = f"Chargement {lig_test}..." if fr else f"Loading {lig_test}..."
            df_t, _ = fetch_matches(fd_codes)
            best_g, oos_r = optimize_custom_algo(df_t, genes_cur, n_iter=32, on_progress=_on_prog)
            job["res"] = {"best_g": best_g, "oos_r": oos_r, "lig": lig_test, "name": algo_name}
            job["pct"] = 100
        except InterruptedError:
            pass
        except Exception as e:
            job["err"] = str(e)
        finally:
            job["run"] = False

    threading.Thread(target=_worker, daemon=True).start()

@st.fragment(run_every=1.2)
def poll_studio_job(fr: bool) -> bool:
    if st.session_state.get("_st_err"):
        st.error(f"⚠️ {'Erreur' if fr else 'Error'} : {st.session_state.pop('_st_err')}")

    jobs = _studio_jobs()
    cur = jobs.get("active")
    if not isinstance(cur, dict):
        return False

    if cur.get("run"):
        pct = max(5, int(cur.get("pct", 5)))
        st.progress(pct, text=f"⏳ {pct}% • {cur.get('msg', '')}")
        if st.button("⏹️ Arrêter le calcul" if fr else "⏹️ Stop", use_container_width=True, key="st_stop_bg"):
            cur["stop"] = True
            cur["run"] = False
            _full_rerun()
        return True

    if cur.get("err"):
        st.error(f"⚠️ {'Erreur' if fr else 'Error'} : {cur.pop('err')}")

    res = cur.pop("res", None)
    if isinstance(res, dict):
        if cur.get("type") == "opt":
            st.session_state["st_algo_name"] = res["name"]
            apply_genes_to_state(res["best_g"])
            st.session_state["st_last_bt"] = (f"{res['lig']} (OOS Optimisé)", res["oos_r"])
            st.session_state["_st_flash"] = "✨ Paramètres optimisés sur matchs jamais vus !" if fr else "✨ Parameters optimized on unseen matches!"
        _full_rerun()

    return False


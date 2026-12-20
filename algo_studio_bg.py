import html
import threading
import streamlit as st
import streamlit.components.v1 as components
from streamlit.runtime.scriptrunner import add_script_run_ctx
from moteur import CHAMPIONNATS, fetch_matches
from algo_studio_lab import optimize_custom_algo
from algo_studio_bk import optimize_on_bankroll, replay_custom_on_bankroll
from algo_studio_res import apply_genes_to_state

@st.cache_resource
def _studio_jobs() -> dict:
    return {}

def is_studio_job_running() -> bool:
    cur = _studio_jobs().get("active")
    return bool(isinstance(cur, dict) and cur.get("run"))

def get_studio_job_snapshot() -> dict:
    cur = _studio_jobs().get("active")
    if not isinstance(cur, dict):
        return {"run": False, "pct": 100, "msg": ""}
    return {
        "run": bool(cur.get("run")),
        "pct": int(cur.get("pct", 0)),
        "msg": str(cur.get("msg") or ""),
    }

def _full_rerun():
    try:
        st.rerun(scope="app")
    except TypeError:
        st.rerun()

def launch_studio_job(job_type: str, db: dict, u_data: dict, lig_test: str, algo_name: str, genes_cur: dict, fr: bool):
    jobs = _studio_jobs()
    if is_studio_job_running():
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
    if job_type == "opt" and fd_codes:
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
                best_g, oos_r = optimize_custom_algo(preloaded_df, genes_cur, n_iter=36, on_progress=_on_prog)
                job["res"] = {"best_g": best_g, "oos_r": oos_r, "lig": lig_test, "name": algo_name}
            elif job_type == "opt_bk":
                best_g, bk_opt_r = optimize_on_bankroll(u_data, genes_cur, on_progress=_on_prog)
                job["res"] = {"best_g": best_g, "oos_r": bk_opt_r, "lig": lig_test, "name": algo_name}
            elif job_type in ("bk_init", "bk_val"):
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

def finalize_studio_job_if_done(fr: bool):
    jobs = _studio_jobs()
    cur = jobs.get("active")
    if not isinstance(cur, dict) or cur.get("run"):
        return

    if cur.get("err"):
        st.error(f"⚠️ {'Erreur' if fr else 'Error'} : {cur.pop('err')}")

    res = cur.pop("res", None)
    if isinstance(res, dict):
        jtype = cur.get("type")
        if jtype in ("opt", "opt_bk"):
            st.session_state["st_algo_name"] = res["name"]
            apply_genes_to_state(res["best_g"])
            st.session_state["st_last_bt"] = (res["lig"], res["oos_r"])
            st.session_state["_st_flash"] = "✨ Optimisation terminée ! Passe à l'étape 3 pour valider sur ta bankroll." if fr else "✨ Optimization complete! Proceed to Step 3 to validate on your bankroll."
        elif jtype == "bk_init":
            st.session_state["st_bk_baseline"] = res["bk_res"]
            st.session_state["st_last_bk"] = (res["name"], res["bk_res"])
        elif jtype == "bk_val":
            st.session_state["st_last_bk"] = (res["name"], res["bk_res"])
        jobs.pop("active", None)
        _full_rerun()

def poll_studio_job(fr: bool):
    """Affiche une barre figée mise à jour par JS client (zéro rerun Python pendant le calcul)."""
    jobs = _studio_jobs()
    cur = jobs.get("active")
    if not isinstance(cur, dict):
        return

    if not cur.get("run"):
        finalize_studio_job_if_done(fr)
        return

    pct = max(5, min(99, int(cur.get("pct", 5))))
    safe_msg = html.escape(str(cur.get("msg") or ""))
    st.markdown(
        f"""
        <div style="height:54px;box-sizing:border-box;background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:8px 12px;margin-bottom:8px;overflow:hidden;">
          <div id="ss-bg-txt" style="font-family:sans-serif;font-size:12px;color:#e2e8f0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:6px;">
            🔒 <b>{pct}%</b> • {safe_msg}
          </div>
          <div style="width:100%;height:6px;background:#1e293b;border-radius:99px;overflow:hidden;">
            <div id="ss-bg-bar" style="width:{pct}%;height:100%;background:#10b981;transition:width 0.3s ease;"></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    components.html(
        """
        <script>
        (function() {
            const pDoc = window.parent.document;
            const pollUrl = window.parent.location.pathname + "?bg_poll=1";
            async function tick() {
                try {
                    const r = await fetch(pollUrl, { cache: "no-store" });
                    const txt = await r.text();
                    const m = txt.match(/<div id="ss-bg-json">([\\s\\S]*?)<\\/div>/);
                    if (m) {
                        const st = JSON.parse(m[1]);
                        const elTxt = pDoc.getElementById("ss-bg-txt");
                        const elBar = pDoc.getElementById("ss-bg-bar");
                        if (elTxt) elTxt.innerHTML = "🔒 <b>" + st.pct + "%</b> • " + st.msg;
                        if (elBar) elBar.style.width = st.pct + "%";
                        if (!st.run) {
                            const btn = Array.from(pDoc.querySelectorAll("button")).find(b => b.id === "ss-bg-done-btn")
                                     || pDoc.querySelector('[data-testid="stBaseButton-secondary"][kind="secondary"]');
                            window.parent.location.reload();
                            return;
                        }
                    }
                } catch (e) {}
                setTimeout(tick, 1200);
            }
            setTimeout(tick, 1200);
        })();
        </script>
        """,
        height=0,
        width=0,
    )

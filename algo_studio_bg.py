import html
import json
import random
import threading
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from streamlit.runtime.scriptrunner import add_script_run_ctx
from moteur import CHAMPIONNATS, fetch_matches
from algo_studio_lab import optimize_custom_algo, optimize_on_benchmark_leagues
from algo_studio_bk import optimize_on_bankroll, replay_custom_on_bankroll
from algo_studio_res import apply_genes_to_state

def _normalize_custom_csv(df: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise ValueError("Le fichier CSV est vide.")
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    col_map = {
        "Domicile": "HomeTeam", "Home": "HomeTeam", "EquipeDom": "HomeTeam",
        "Exterieur": "AwayTeam", "Extérieur": "AwayTeam", "Away": "AwayTeam", "EquipeExt": "AwayTeam",
        "ButsDom": "FTHG", "HG": "FTHG", "ScoreDom": "FTHG",
        "ButsExt": "FTAG", "AG": "FTAG", "ScoreExt": "FTAG",
        "Resultat": "FTR", "Résultat": "FTR", "Res": "FTR",
        "Cote1": "B365H", "Odds1": "B365H", "AvgH": "B365H", "PSH": "B365H",
        "CoteN": "B365D", "CoteX": "B365D", "OddsX": "B365D", "AvgD": "B365D", "PSD": "B365D",
        "Cote2": "B365A", "Odds2": "B365A", "AvgA": "B365A", "PSA": "B365A",
    }
    for src, dst in col_map.items():
        if src in out.columns and dst not in out.columns:
            out[dst] = out[src]

    req = ["HomeTeam", "AwayTeam", "FTHG", "FTAG"]
    missing = [c for c in req if c not in out.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans le CSV : {', '.join(missing)}")

    out["FTHG"] = pd.to_numeric(out["FTHG"], errors="coerce")
    out["FTAG"] = pd.to_numeric(out["FTAG"], errors="coerce")
    out = out.dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"]).copy()
    if len(out) < 20:
        raise ValueError("Pas assez de matchs valides dans le CSV (minimum 20 requis).")

    if "FTR" not in out.columns:
        out["FTR"] = out.apply(
            lambda r: "H" if r["FTHG"] > r["FTAG"] else ("A" if r["FTAG"] > r["FTHG"] else "D"),
            axis=1,
        )
    if "Date" in out.columns:
        out["Date"] = pd.to_datetime(out["Date"], dayfirst=True, errors="coerce")
        out = out.sort_values("Date", na_position="last")
    return out.reset_index(drop=True)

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
    bench_dfs = {}
    bench_label = lig_test

    if job_type == "opt" and fd_codes:
        try:
            preloaded_df, _ = fetch_matches(fd_codes)
        except Exception as e:
            job["run"] = False
            job["err"] = str(e)
            return
    elif job_type == "opt_csv":
        try:
            raw_csv = st.session_state.get("st_custom_csv_df")
            preloaded_df = _normalize_custom_csv(raw_csv)
        except Exception as e:
            job["run"] = False
            job["err"] = str(e)
            return
    elif job_type == "opt_bench":
        all_keys = list(CHAMPIONNATS.keys())
        picked = random.sample(all_keys, k=min(4, len(all_keys)))
        for k_l in picked:
            try:
                df_b, _ = fetch_matches(CHAMPIONNATS[k_l])
                if isinstance(df_b, pd.DataFrame) and len(df_b) >= 65:
                    bench_dfs[k_l] = df_b
            except Exception:
                continue
        if not bench_dfs:
            job["run"] = False
            job["err"] = "Impossible de charger les ligues étalons." if fr else "Could not load benchmark leagues."
            return
        bench_label = "🎲 " + " + ".join(bench_dfs.keys())
        job["msg"] = f"Tirage étalons : {', '.join(bench_dfs.keys())}" if fr else f"Sampled leagues: {', '.join(bench_dfs.keys())}"

    def _worker():
        try:
            def _on_prog(p, msg):
                job["pct"] = max(5, min(99, int(p * 100)))
                job["msg"] = msg

            if job_type in ("opt", "opt_csv"):
                best_g, oos_r = optimize_custom_algo(preloaded_df, genes_cur, n_iter=36, on_progress=_on_prog)
                job["res"] = {"best_g": best_g, "oos_r": oos_r, "lig": lig_test, "name": algo_name}
            elif job_type == "opt_bench":
                best_g, bench_r = optimize_on_benchmark_leagues(bench_dfs, genes_cur, n_iter=28, on_progress=_on_prog)
                job["res"] = {"best_g": best_g, "oos_r": bench_r, "lig": bench_label, "name": algo_name}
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
        if jtype in ("opt", "opt_bk", "opt_csv", "opt_bench"):
            st.session_state["st_algo_name"] = res["name"]
            apply_genes_to_state(res["best_g"])
            st.session_state["st_last_bt"] = (res["lig"], res["oos_r"])
            st.session_state["_st_flash"] = (
                "✨ Optimisation terminée ! Passe à l'étape 3 pour valider sur ta bankroll."
                if fr else
                "✨ Optimization complete! Proceed to Step 3 to validate on your bankroll."
            )
        elif jtype == "bk_init":
            st.session_state["st_bk_baseline"] = res["bk_res"]
            st.session_state["st_last_bk"] = (res["name"], res["bk_res"])
        elif jtype == "bk_val":
            st.session_state["st_last_bk"] = (res["name"], res["bk_res"])
        jobs.pop("active", None)
        _full_rerun()

@st.fragment(run_every=1.5)
def _sync_progress_dom(fr: bool):
    jobs = _studio_jobs()
    cur = jobs.get("active")
    if not isinstance(cur, dict):
        return

    if not cur.get("run"):
        finalize_studio_job_if_done(fr)
        return

    pct = max(5, min(99, int(cur.get("pct", 5))))
    safe_msg = json.dumps(html.escape(str(cur.get("msg") or "")))
    components.html(
        f"""
        <script>
        try {{
            const pDoc = window.parent.document;
            const elTxt = pDoc.getElementById("ss-bg-txt");
            const elBar = pDoc.getElementById("ss-bg-bar");
            if (elTxt) elTxt.innerHTML = "🔒 <b>{pct}%</b> • " + {safe_msg};
            if (elBar) elBar.style.width = "{pct}%";
        }} catch (e) {{}}
        </script>
        """,
        height=0,
        width=0,
    )

def poll_studio_job(fr: bool):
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
            <div id="ss-bg-bar" style="width:{pct}%;height:100%;background:#10b981;transition:width 0.35s ease;"></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    _sync_progress_dom(fr)

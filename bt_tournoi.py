import time
import requests
import streamlit as st
from database import load_db
from bt_tournoi_wizard import (
    render_tr_step1_models,
    render_tr_step2_arena,
    render_tr_step3_results,
)

ALL_MOTEURS = [
    ("V9", "🧬 V9", "🧬V9"), ("V8", "🌌 V8", "🌌V8"), ("V7", "🧪 V7", "🧪V7"), ("V6", "⚛️ V6", "⚛️V6"), ("V5", "🦖 V5", "🦖V5"),
    ("V4", "🤖 V4", "🤖V4"), ("V3", "📈 V3", "📈V3"), ("V2", "⚡ V2", "⚡V2"), ("TONY2", "🎯 Tv2", "🎯Tv2"), ("TONY", "📐 Tv1", "📐Tv1"),
]

def _gh_cfg() -> tuple[str, str, dict]:
    tok = str(st.secrets.get("GH_TOKEN", "")).strip()
    repo = str(st.secrets.get("GH_REPO", "tonybillaut-tech/Bankroll-and-bet-manager")).strip()
    host = ".".join(["api", "github", "com"])
    base_url = f"https://{host}/repos/{repo}/actions/workflows/tournoi.yml"
    headers = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"} if tok else {}
    return tok, base_url, headers

def _trigger_gha() -> tuple[bool, str]:
    tok, base_url, headers = _gh_cfg()
    if not tok:
        return False, "Ajoute GH_TOKEN dans les Secrets Streamlit."
    try:
        r = requests.post(f"{base_url}/dispatches", headers=headers, json={"ref": "main"}, timeout=10)
        return (True, "OK") if r.status_code in (200, 201, 204) else (False, f"HTTP {r.status_code}")
    except Exception as e:
        return False, str(e)

def _check_gha_tournoi_status(started_ts: float) -> tuple[str, str]:
    """Interroge l'API GitHub Actions pour suivre le run `tournoi.yml` en cours."""
    tok, base_url, headers = _gh_cfg()
    if not tok:
        return "unknown", ""
    try:
        r = requests.get(f"{base_url}/runs", headers=headers, params={"per_page": 3}, timeout=6)
        if r.status_code != 200:
            return "unknown", ""
        runs = r.json().get("workflow_runs") or []
        for run in runs:
            created = str(run.get("created_at") or "")
            if created:
                from datetime import datetime
                ts_run = datetime.fromisoformat(created.replace("Z", "+00:00")).timestamp()
                if ts_run >= (started_ts - 20.0):
                    return str(run.get("status") or "unknown"), str(run.get("conclusion") or "")
    except Exception:
        pass
    return "queued", ""

@st.fragment(run_every=3)
def _render_tournoi_live_tracker():
    """Affiche une barre de progression temps réel tant que GitHub Actions exécute le tournoi."""
    track = st.session_state.get("_tr_live_track")
    if not isinstance(track, dict) or not track.get("active"):
        return

    started_ts = float(track.get("started_ts", time.time()))
    nb_items = max(1, int(track.get("nb_items", 5)))
    zone_lbl = str(track.get("zone_lbl") or "Tournoi")
    elapsed = max(0.0, time.time() - started_ts)

    est_total = 12.0 + nb_items * 3.5
    status, conclusion = _check_gha_tournoi_status(started_ts)

    if status == "completed" or elapsed > max(180.0, est_total + 45.0):
        st.session_state["_tr_live_track"] = {"active": False}
        try:
            st.cache_data.clear()
        except Exception:
            pass
        st.session_state.pop("last_tournoi_res", None)
        if conclusion == "failure":
            st.error("❌ Le workflow GitHub Actions a rencontré une erreur.")
        else:
            st.toast("🏆 Tournoi terminé ! Résultats mis à jour.", icon="🏟️")
        st.rerun()
        return

    with st.container(border=True):
        if status == "queued":
            pct = min(0.18, 0.05 + (elapsed / 25.0) * 0.13)
            msg = f"⏳ **Initialisation sur GitHub Actions ({zone_lbl})...** ({int(elapsed)}s)"
        elif status == "in_progress":
            prog_sim = min(0.95, 0.18 + ((elapsed - 6.0) / max(10.0, est_total)) * 0.77)
            pct = max(0.20, prog_sim)
            cur_lig = min(nb_items, max(1, int(round(((pct - 0.18) / 0.77) * nb_items))))
            msg = f"⚙️ **Simulation en cours ({zone_lbl})** — étape ~{cur_lig}/{nb_items} ({int(elapsed)}s)"
        else:
            pct = min(0.90, 0.10 + (elapsed / max(15.0, est_total)) * 0.80)
            msg = f"☁️ **Exécution du Tournoi ({zone_lbl})...** ({int(elapsed)}s)"

        st.progress(pct, text=msg)
        c_info, c_stop = st.columns([3, 1])
        c_info.caption("Mise à jour automatique toutes les 3s. Tu peux verrouiller ton écran.")
        if c_stop.button("Arrêter suivi", key="btn_stop_tr_poll", use_container_width=True):
            st.session_state["_tr_live_track"] = {"active": False}
            st.rerun()

@st.fragment
def render_tournoi(db: dict, jobs: dict):
    all_codes = {c for c, _, _ in ALL_MOTEURS}
    if not isinstance(st.session_state.get("t_sel_codes"), set):
        st.session_state["t_sel_codes"] = set(all_codes)
    sel_codes = st.session_state["t_sel_codes"]

    last_tr = st.session_state.get("last_tournoi_res")
    if not isinstance(last_tr, dict):
        meta = (load_db() or {}).get("_v4_meta", {})
        last_tr = meta.get("_last_tournoi") if isinstance(meta, dict) else None
        if isinstance(last_tr, dict):
            st.session_state["last_tournoi_res"] = last_tr

    track = st.session_state.get("_tr_live_track")
    is_running = isinstance(track, dict) and bool(track.get("active"))
    has_result = isinstance(last_tr, dict) and bool(last_tr.get("classement"))

    if "tr_step" not in st.session_state:
        st.session_state["tr_step"] = 3 if (is_running or has_result) else 1
    elif is_running and st.session_state["tr_step"] != 3:
        st.session_state["tr_step"] = 3

    step = st.session_state["tr_step"]
    if step == 1:
        render_tr_step1_models(ALL_MOTEURS, all_codes, sel_codes)
    elif step == 2:
        render_tr_step2_arena(db, ALL_MOTEURS, sel_codes, _trigger_gha)
    else:
        render_tr_step3_results(last_tr, is_running, _render_tournoi_live_tracker)


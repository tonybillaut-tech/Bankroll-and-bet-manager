import random
import time
import requests
import streamlit as st
from database import load_db, save_db
from cloud_io import push_sb
from moteur import CHAMPIONNATS
from bt_tournoi_bg import show_tournoi_res, get_user_settled_bets

ALL_MOTEURS = [
    ("V9", "🧬 V9", "🧬V9"), ("V8", "🌌 V8", "🌌V8"), ("V7", "🧪 V7", "🧪V7"), ("V6", "⚛️ V6", "⚛️V6"), ("V5", "🦖 V5", "🦖V5"),
    ("V4", "🤖 V4", "🤖V4"), ("V3", "📈 V3", "📈V3"), ("V2", "⚡ V2", "⚡V2"), ("TONY2", "🎯 Tv2", "🎯Tv2"), ("TONY", "📐 Tv1", "📐Tv1"),
]

def _gh_cfg() -> tuple[str, str, dict]:
    tok = str(st.secrets.get("GH_TOKEN", "")).strip()
    repo = str(st.secrets.get("GH_REPO", "tonybillaut-tech/Bankroll-and-bet-manager")).strip()
    headers = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"} if tok else {}
    return tok, repo, headers

def _trigger_gha() -> tuple[bool, str]:
    tok, repo, headers = _gh_cfg()
    if not tok:
        return False, "Ajoute GH_TOKEN dans les Secrets Streamlit."
    try:
        url = f"https://github.com{repo}/actions/workflows/tournoi.yml/dispatches"
        r = requests.post(url, headers=headers, json={"ref": "main"}, timeout=10)
        return (True, "OK") if r.status_code in (200, 201, 204) else (False, f"HTTP {r.status_code}")
    except Exception as e:
        return False, str(e)

def _check_gha_tournoi_status(started_ts: float) -> tuple[str, str]:
    """
    Interroge l'API GitHub Actions pour suivre le run `tournoi.yml` en cours.
    Retourne (etat, conclusion) : etat in ('queued', 'in_progress', 'completed', 'unknown').
    """
    tok, repo, headers = _gh_cfg()
    if not tok:
        return "unknown", ""
    try:
        url = f"https://github.com{repo}/actions/workflows/tournoi.yml/runs"
        r = requests.get(url, headers=headers, params={"per_page": 3}, timeout=6)
        if r.status_code != 200:
            return "unknown", ""
        runs = r.json().get("workflow_runs") or []
        for run in runs:
            created = str(run.get("created_at") or "")
            # Vérifie que le run est récent (postérieur au clic, avec 20s de marge horloge)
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

    # Estimation réaliste : ~12s de démarrage Python + ~3.5s par ligue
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
    sel_codes, tot_ligues = st.session_state["t_sel_codes"], len(CHAMPIONNATS)

    with st.container(border=True):
        c_tit, c_all = st.columns([3, 2])
        c_tit.markdown("**🏟️ Tournoi Multi-IA**")
        all_on = (sel_codes == all_codes)
        if c_all.button("🧹 Tout vider" if all_on else "✅ Tous (10)", use_container_width=True, key="t_btn_toggle_all"):
            st.session_state["t_sel_codes"] = set() if all_on else set(all_codes)
            st.rerun(scope="fragment")

        for chunk in (ALL_MOTEURS[:5], ALL_MOTEURS[5:]):
            cols = st.columns(5)
            for idx, (code, lbl, _) in enumerate(chunk):
                active = code in sel_codes
                if cols[idx].button(lbl, type="primary" if active else "secondary", use_container_width=True, key=f"t_btn_{code}"):
                    nxt = set(sel_codes)
                    nxt.discard(code) if active else nxt.add(code)
                    st.session_state["t_sel_codes"] = nxt
                    st.rerun(scope="fragment")

        mode_lig = st.selectbox("🏟️ Mode", ["🎯 Ligue simple", f"🎲 Aléatoire (2 à {tot_ligues} ligues)", "📋 Historique Bankroll"], label_visibility="collapsed", key="t_fmt_sel")
        lig_cible, nb_rand, sel_bk_bets = None, 5, []

        if mode_lig.startswith("🎯"):
            lig_cible = st.selectbox("Championnat", list(CHAMPIONNATS.keys()), label_visibility="collapsed", key="t_single_lig")
        elif mode_lig.startswith("🎲"):
            nb_rand = st.slider("🏟️ Nombre de ligues aléatoires", 2, tot_ligues, min(5, tot_ligues), key="t_nb_rand")
        else:
            settled = get_user_settled_bets(db)
            if not settled:
                st.info("Aucun pari terminé disponible dans ta bankroll.")
            else:
                labels = [f"{i+1}. {p.get('Match', 'Match')} ({p.get('Statut', '')})" for i, p in enumerate(settled)]
                chosen_lbls = st.multiselect("📋 Choisir les matchs", labels, default=labels, label_visibility="collapsed", key="t_bk_matches")
                sel_bk_bets = [settled[i] for i in sorted({int(x.split(".", 1)[0]) - 1 for x in chosen_lbls}) if 0 <= i < len(settled)]

        if st.button("🚀 Lancer le Tournoi", type="primary", use_container_width=True, key="btn_start_tournoi"):
            moteurs = [(c, l, sh) for c, l, sh in ALL_MOTEURS if c in sel_codes]
            if len(moteurs) < 2:
                st.warning("Sélectionne au moins 2 modèles.")
                return

            if mode_lig.startswith("📋"):
                if not sel_bk_bets:
                    st.warning("Sélectionne au moins un match.")
                    return
                zone_lbl = f"📋 Bankroll ({len(sel_bk_bets)} matchs)"
                nb_items = max(1, len(sel_bk_bets) // 10)
                payload = {"moteurs": [list(m) for m in moteurs], "bankroll_bets": sel_bk_bets, "zone_lbl": zone_lbl, "dnb": False}
            else:
                ligs = [lig_cible] if (mode_lig.startswith("🎯") and lig_cible) else random.sample(list(CHAMPIONNATS.keys()), min(nb_rand, tot_ligues))
                zone_lbl = lig_cible if mode_lig.startswith("🎯") else f"🎲 Aléatoire ({len(ligs)})"
                nb_items = len(ligs)
                payload = {"moteurs": [list(m) for m in moteurs], "ligs": ligs, "zone_lbl": zone_lbl, "dnb": False}

            fresh = load_db() or db
            fresh.setdefault("_v4_meta", {})["_pending_tournoi"] = payload
            save_db(fresh)
            push_sb(fresh["_v4_meta"])

            ok, msg = _trigger_gha()
            if ok:
                st.session_state["_tr_live_track"] = {
                    "active": True,
                    "started_ts": time.time(),
                    "nb_items": nb_items,
                    "zone_lbl": zone_lbl,
                }
                st.rerun()
            else:
                st.info(f"💾 Configuration enregistrée ({zone_lbl}). Lance le workflow **Tournoi Multi-IA** dans l'onglet Actions ({msg}).")

    _render_tournoi_live_tracker()

    last_tr = st.session_state.get("last_tournoi_res")
    if not isinstance(last_tr, dict):
        meta = (load_db() or {}).get("_v4_meta", {})
        last_tr = meta.get("_last_tournoi") if isinstance(meta, dict) else None
        if isinstance(last_tr, dict):
            st.session_state["last_tournoi_res"] = last_tr
    if isinstance(last_tr, dict) and last_tr.get("classement"):
        show_tournoi_res(last_tr)

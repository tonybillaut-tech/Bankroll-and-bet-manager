import random
import threading
import streamlit as st
from database import load_db
from moteur import CHAMPIONNATS
from bt_tournoi_bg import run_tournoi_worker, show_tournoi_res, get_user_settled_bets, build_bankroll_virtual_league

@st.fragment(run_every=1.5)
def _poll_tournoi_progress(jobs: dict):
    cur_t = jobs.get("active_tournoi")
    if isinstance(cur_t, dict) and cur_t.get("run"):
        pct = max(5, int(cur_t.get("pct", 5)))
        st.progress(pct, text=f"⏳ {cur_t.get('msg', 'Calcul en cours...')} ({pct}%)")
        if isinstance(cur_t.get("res"), dict):
            show_tournoi_res(cur_t["res"])
    else:
        st.rerun()

@st.fragment
def render_tournoi(db: dict, jobs: dict):
    all_moteurs = [
        ("V9", "🧬 V9", "🧬V9"), ("V8", "🌌 V8", "🌌V8"), ("V7", "👑 V7", "👑V7"), ("V6", "⚛️ V6", "⚛️V6"), ("V5", "🦖 V5", "🦖V5"),
        ("V4", "🤖 V4", "🤖V4"), ("V3", "🧬 V3", "🧬V3"), ("V2", "⚡ V2", "⚡V2"), ("TONY2", "🧬 Tv2", "🧬Tv2"), ("TONY", "📐 Tv1", "📐Tv1"),
    ]
    st.session_state.setdefault("t_sel_codes", {"V9", "V8", "V7", "V5", "TONY2"})
    sel_codes = st.session_state["t_sel_codes"]
    tot_ligues = len(CHAMPIONNATS)

    fresh_meta = (load_db() or db).get("_v4_meta", {})
    last_tr = st.session_state.get("last_tournoi_res") or (fresh_meta.get("_last_tournoi") if isinstance(fresh_meta, dict) else None)
    cur_t = jobs.get("active_tournoi")
    is_running = isinstance(cur_t, dict) and cur_t.get("run")

    # Bandeau de reprise automatique si un tournoi précédent a été interrompu par la mise en veille
    if not is_running and isinstance(last_tr, dict) and last_tr.get("in_progress") and last_tr.get("pending_ligs"):
        done_n = len(last_tr.get("ligues") or [])
        rem_ligs = last_tr["pending_ligs"]
        tot_n = done_n + len(rem_ligs)
        if st.button(f"▶️ Reprendre le tournoi interrompu ({done_n}/{tot_n} ligues faites)", type="primary", use_container_width=True, key="btn_resume_tr"):
            m_act = [tuple(x) for x in last_tr.get("moteurs", [])]
            job_obj = {"run": True, "stop": False, "pct": max(5, int(done_n / max(1, tot_n) * 100)), "msg": "Reprise...", "res": last_tr, "err": ""}
            jobs["active_tournoi"] = job_obj
            threading.Thread(target=run_tournoi_worker, args=(job_obj, dict(db), m_act, rem_ligs, last_tr.get("zone", "Tournoi"), bool(last_tr.get("dnb", False)), None, last_tr), daemon=False).start()
            st.rerun(scope="fragment")

    with st.container(border=True):
        st.markdown("**🏟️ Tournoi Multi-IA**")

        for chunk in (all_moteurs[:5], all_moteurs[5:]):
            cols = st.columns(5)
            for idx, (code, lbl, _) in enumerate(chunk):
                active = code in sel_codes
                if cols[idx].button(lbl, type="primary" if active else "secondary", use_container_width=True, key=f"t_btn_{code}"):
                    sel_codes.discard(code) if active else sel_codes.add(code)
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
                chosen_idx = {int(x.split(".", 1)[0]) - 1 for x in chosen_lbls}
                sel_bk_bets = [settled[i] for i in sorted(chosen_idx) if 0 <= i < len(settled)]

        if is_running:
            _poll_tournoi_progress(jobs)
            if st.button("⏹️ Arrêter", use_container_width=True, key="stop_tournoi"):
                cur_t["stop"], cur_t["run"] = True, False
                st.rerun(scope="fragment")
            return

        if st.button("🚀 Lancer le Tournoi", type="primary", use_container_width=True, key="btn_start_tournoi"):
            moteurs_actifs = [(c, l, sh) for c, l, sh in all_moteurs if c in sel_codes]
            if len(moteurs_actifs) < 2:
                st.warning("Sélectionne au moins 2 modèles.")
                return
            df_virt = None
            if mode_lig.startswith("📋"):
                if not sel_bk_bets:
                    st.warning("Sélectionne au moins un match de ta bankroll.")
                    return
                df_virt = build_bankroll_virtual_league(sel_bk_bets)
                if df_virt.empty:
                    st.warning("Impossible de charger les scores finaux pour ces matchs.")
                    return
                ligs, zone_lbl = [f"📋 Bankroll ({len(sel_bk_bets)} matchs)"], f"📋 Bankroll ({len(sel_bk_bets)} matchs)"
            elif mode_lig.startswith("🎯") and lig_cible:
                ligs, zone_lbl = [lig_cible], lig_cible
            else:
                ligs = random.sample(list(CHAMPIONNATS.keys()), min(nb_rand, tot_ligues))
                zone_lbl = f"🎲 Aléatoire ({len(ligs)})"

            job_obj = {"run": True, "stop": False, "pct": 5, "msg": "Initialisation...", "res": None, "err": ""}
            jobs["active_tournoi"] = job_obj
            threading.Thread(target=run_tournoi_worker, args=(job_obj, dict(db), moteurs_actifs, ligs, zone_lbl, False, df_virt, None), daemon=False).start()
            st.rerun(scope="fragment")

    if isinstance(cur_t, dict) and cur_t.get("err"): st.error(f"⚠️ Erreur Tournoi : {cur_t['err']}")
    if isinstance(cur_t, dict) and isinstance(cur_t.get("res"), dict):
        st.session_state["last_tournoi_res"] = cur_t["res"]
        last_tr = cur_t["res"]
    if isinstance(last_tr, dict) and last_tr.get("classement"):
        show_tournoi_res(last_tr)
        

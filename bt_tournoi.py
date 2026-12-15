import random
import threading
import streamlit as st
from moteur import CHAMPIONNATS
from bt_core import LIGUES_EU
from bt_tournoi_bg import run_tournoi_worker, show_tournoi_res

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

def render_tournoi(db: dict, jobs: dict):
    all_moteurs = [
        ("V9", "🧬 V9", "🧬V9"),
        ("V8", "🌌 V8", "🌌V8"),
        ("V7", "👑 V7", "👑V7"),
        ("V6", "⚛️ V6", "⚛️V6"),
        ("V5", "🦖 V5", "🦖V5"),
        ("V4", "🤖 V4", "🤖V4"),
        ("TONY2", "🧬 Tv2", "🧬Tv2"),
        ("TONY", "📐 Tv1", "📐Tv1"),
    ]
    st.session_state.setdefault("t_sel_codes", {"V9", "V8", "V7", "V5", "TONY2"})
    sel_codes = st.session_state["t_sel_codes"]

    with st.container(border=True):
        st.markdown("**🏟️ Tournoi Multi-IA**")

        r1 = st.columns(4)
        for idx, (code, lbl, _) in enumerate(all_moteurs[:4]):
            active = code in sel_codes
            if r1[idx].button(lbl, type="primary" if active else "secondary", use_container_width=True, key=f"t_btn_{code}"):
                if active:
                    sel_codes.discard(code)
                else:
                    sel_codes.add(code)
                st.rerun()

        r2 = st.columns(4)
        for idx, (code, lbl, _) in enumerate(all_moteurs[4:]):
            active = code in sel_codes
            if r2[idx].button(lbl, type="primary" if active else "secondary", use_container_width=True, key=f"t_btn_{code}"):
                if active:
                    sel_codes.discard(code)
                else:
                    sel_codes.add(code)
                st.rerun()

        mode_lig = st.selectbox(
            "🏟️ Format",
            ["🎯 Ligue simple", "🇪🇺 Multiples (5 ligues)", "🎲 Aléatoires (5 ligues)"],
            label_visibility="collapsed",
            key="t_fmt_sel",
        )

        lig_cible = None
        if mode_lig.startswith("🎯"):
            lig_cible = st.selectbox("Championnat", list(CHAMPIONNATS.keys()), label_visibility="collapsed", key="t_single_lig")

        cur_t = jobs.get("active_tournoi")
        if isinstance(cur_t, dict) and cur_t.get("run"):
            _poll_tournoi_progress(jobs)
            if st.button("⏹️ Arrêter", use_container_width=True, key="stop_tournoi"):
                cur_t["stop"] = True
                cur_t["run"] = False
                st.rerun()
            return

        if st.button("🚀 Lancer le Tournoi", type="primary", use_container_width=True, key="btn_start_tournoi"):
            moteurs_actifs = [(c, l, sh) for c, l, sh in all_moteurs if c in sel_codes]
            if len(moteurs_actifs) < 2:
                st.warning("Sélectionne au moins 2 modèles.")
                return
            if mode_lig.startswith("🎯") and lig_cible:
                ligs = [lig_cible]
                zone_lbl = lig_cible
            elif mode_lig.startswith("🎲"):
                pool = list(CHAMPIONNATS.keys())
                ligs = random.sample(pool, min(5, len(pool)))
                zone_lbl = "🎲 Aléatoire (5)"
            else:
                ligs = list(LIGUES_EU)[:5]
                zone_lbl = "🇪🇺 Europe (5)"

            job_obj = {"run": True, "stop": False, "pct": 5, "msg": "Initialisation...", "res": None, "err": ""}
            jobs["active_tournoi"] = job_obj
            th = threading.Thread(
                target=run_tournoi_worker,
                args=(job_obj, dict(db), moteurs_actifs, ligs, zone_lbl, False),
                daemon=False,
            )
            th.start()
            st.rerun()

    if isinstance(cur_t, dict) and cur_t.get("err"):
        st.error(f"⚠️ Erreur Tournoi : {cur_t['err']}")
    if isinstance(cur_t, dict) and isinstance(cur_t.get("res"), dict):
        st.session_state["last_tournoi_res"] = cur_t["res"]

    last_tr = st.session_state.get("last_tournoi_res") or (db.get("_v4_meta", {}).get("_last_tournoi") if isinstance(db.get("_v4_meta"), dict) else None)
    if isinstance(last_tr, dict) and last_tr.get("classement"):
        show_tournoi_res(last_tr)
                

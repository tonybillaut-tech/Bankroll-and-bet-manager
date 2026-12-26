import random
import time
import streamlit as st
from database import load_db, save_db
from cloud_io import push_sb
from moteur import CHAMPIONNATS
from bt_tournoi_bg import show_tournoi_res, get_user_settled_bets

def render_tr_step1_models(all_moteurs: list, all_codes: set, sel_codes: set):
    with st.container(border=True):
        c_tit, c_all = st.columns([3, 2])
        c_tit.markdown("**1️⃣ Étape 1/3 • Modèles IA**")
        all_on = (sel_codes == all_codes)
        if c_all.button("🧹 Tout vider" if all_on else "✅ Tous (10)", use_container_width=True, key="t_btn_toggle_all"):
            st.session_state["t_sel_codes"] = set() if all_on else set(all_codes)
            st.rerun(scope="fragment")

        for chunk in (all_moteurs[:5], all_moteurs[5:]):
            cols = st.columns(5)
            for idx, (code, lbl, _) in enumerate(chunk):
                active = code in sel_codes
                if cols[idx].button(lbl, type="primary" if active else "secondary", use_container_width=True, key=f"t_btn_{code}"):
                    nxt = set(sel_codes)
                    nxt.discard(code) if active else nxt.add(code)
                    st.session_state["t_sel_codes"] = nxt
                    st.rerun(scope="fragment")

        nb_sel = len(sel_codes)
        if nb_sel < 2:
            st.warning("Sélectionne au moins 2 modèles pour continuer.")
            return

        if st.button(f"➡️ Continuer ({nb_sel} modèles)", type="primary", use_container_width=True, key="tr_next_s2"):
            st.session_state["tr_step"] = 2
            st.rerun(scope="fragment")

def render_tr_step2_arena(db: dict, all_moteurs: list, sel_codes: set, trigger_gha_fn):
    tot_ligues = len(CHAMPIONNATS)
    moteurs = [(c, l, sh) for c, l, sh in all_moteurs if c in sel_codes]
    engaged_lbl = " • ".join(sh for _, _, sh in moteurs)

    with st.container(border=True):
        st.markdown("**2️⃣ Étape 2/3 • Terrain & Lancement**")
        st.caption(f"🤖 **{len(moteurs)} modèles :** {engaged_lbl}")

        mode_lig = st.selectbox(
            "🏟️ Mode",
            ["🎯 Ligue simple", f"🎲 Aléatoire (2 à {tot_ligues} ligues)", "📋 Historique Bankroll"],
            label_visibility="collapsed",
            key="t_fmt_sel",
        )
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

        c_back, c_run = st.columns([1, 2])
        if c_back.button("← Retour", use_container_width=True, key="tr_back_s1"):
            st.session_state["tr_step"] = 1
            st.rerun(scope="fragment")

        if c_run.button("🚀 Lancer le Tournoi", type="primary", use_container_width=True, key="btn_start_tournoi"):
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

            ok, msg = trigger_gha_fn()
            st.session_state["tr_step"] = 3
            if ok:
                st.session_state["_tr_live_track"] = {"active": True, "started_ts": time.time(), "nb_items": nb_items, "zone_lbl": zone_lbl}
            else:
                st.session_state["_tr_manual_msg"] = f"💾 Configuration enregistrée ({zone_lbl}). Lance le workflow **Tournoi Multi-IA** dans l'onglet Actions ({msg})."
            st.rerun()

def render_tr_step3_results(last_tr: dict | None, is_running: bool, live_tracker_fn):
    if is_running:
        live_tracker_fn()
        return

    manual_msg = st.session_state.get("_tr_manual_msg")
    if manual_msg:
        st.info(manual_msg)

    if isinstance(last_tr, dict) and last_tr.get("classement"):
        show_tournoi_res(last_tr)

    st.divider()
    if st.button("🔄 Nouveau tournoi", type="primary", use_container_width=True, key="tr_new_cycle_btn"):
        st.session_state.pop("last_tournoi_res", None)
        st.session_state.pop("_tr_manual_msg", None)
        st.session_state["_tr_live_track"] = {"active": False}
        st.session_state["tr_step"] = 1
        st.rerun()

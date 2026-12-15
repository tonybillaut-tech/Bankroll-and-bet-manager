import random, requests
import streamlit as st
from datetime import datetime
from database import load_db, save_db
from cloud_io import push_sb
from moteur import CHAMPIONNATS
from bt_tournoi_bg import show_tournoi_res, get_user_settled_bets, build_bankroll_virtual_league, _build_snapshot
from bt_core import simuler_duel_rapide

ALL_MOTEURS = [
    ("V9", "🧬 V9", "🧬V9"), ("V8", "🌌 V8", "🌌V8"), ("V7", "👑 V7", "👑V7"), ("V6", "⚛️ V6", "⚛️V6"), ("V5", "🦖 V5", "🦖V5"),
    ("V4", "🤖 V4", "🤖V4"), ("V3", "🧬 V3", "🧬V3"), ("V2", "⚡ V2", "⚡V2"), ("TONY2", "🧬 Tv2", "🧬Tv2"), ("TONY", "📐 Tv1", "📐Tv1"),
]

def _trigger_gha() -> tuple[bool, str]:
    tok = st.secrets.get("GH_TOKEN", "")
    repo = st.secrets.get("GH_REPO", "tonybillaut-tech/Bankroll-and-bet-manager")
    if not tok:
        return False, "Ajoute GH_TOKEN dans les Secrets Streamlit."
    try:
        host = ".".join(["api", "github", "com"])
        url = f"https://{host}/repos/{repo}/actions/workflows/tournoi.yml/dispatches"
        r = requests.post(url, headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}, json={"ref": "main"}, timeout=10)
        return (True, "OK") if r.status_code in (200, 201, 204) else (False, f"HTTP {r.status_code}")
    except Exception as e:
        return False, str(e)

@st.fragment
def render_tournoi(db: dict, jobs: dict):
    if not isinstance(st.session_state.get("t_sel_codes"), set):
        st.session_state["t_sel_codes"] = {"V9", "V8", "V7", "V5", "TONY2"}
    sel_codes, tot_ligues = st.session_state["t_sel_codes"], len(CHAMPIONNATS)

    with st.container(border=True):
        st.markdown("**🏟️ Tournoi Multi-IA**")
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
                with st.spinner("Calcul..."):
                    df_v = build_bankroll_virtual_league(sel_bk_bets)
                    if df_v.empty:
                        st.warning("Scores finaux introuvables.")
                        return
                    sim = simuler_duel_rapide(df_v, 100.0, 10.0, False, tuple(k for k, _, _ in moteurs), {"_v9_migrants": db.get("_v4_meta", {}).get("_v9_migrants", [])})
                    scores = {k: {"nom": n, "pts": 0, "cap": 0.0, "rois": [], "paris": 0} for k, n, _ in moteurs}
                    hist_caps = {n: [0.0] for _, n, _ in moteurs}
                    pts_bar = [len(moteurs) - 1 - i for i in range(len(moteurs))]
                    res_j = sorted([(sim[k][0], sim[k][1], sim[k][2], k, n, sh) for k, n, sh in moteurs if k in sim], key=lambda x: (x[0], x[1]), reverse=True)
                    for pos, (cf, rf, np, k, n, _) in enumerate(res_j):
                        scores[k]["pts"] += pts_bar[pos]
                        scores[k]["cap"] = round(scores[k]["cap"] + float(cf), 2)
                        scores[k]["rois"].append(float(rf))
                        scores[k]["paris"] += int(np)
                        hist_caps[n].append(round(float(cf) - 100.0, 2))
                    j_txt = [f"**1. Bankroll** : " + " | ".join(f"{sh} **{cf:.1f}€** (+{pts_bar[pos]}pt)" for pos, (cf, _, _, _, _, sh) in enumerate(res_j))]
                    snap = _build_snapshot(f"📋 Bankroll ({len(sel_bk_bets)})", False, ["Bankroll"], [], moteurs, scores, j_txt, hist_caps)
                    fresh = load_db() or db
                    fresh.setdefault("_v4_meta", {})["_last_tournoi"] = snap
                    save_db(fresh)
                    push_sb(fresh["_v4_meta"])
                    st.session_state["last_tournoi_res"] = snap
                st.rerun(scope="fragment")

            ligs = [lig_cible] if (mode_lig.startswith("🎯") and lig_cible) else random.sample(list(CHAMPIONNATS.keys()), min(nb_rand, tot_ligues))
            zone_lbl = lig_cible if mode_lig.startswith("🎯") else f"🎲 Aléatoire ({len(ligs)})"
            fresh = load_db() or db
            fresh.setdefault("_v4_meta", {})["_pending_tournoi"] = {"moteurs": [list(m) for m in moteurs], "ligs": ligs, "zone_lbl": zone_lbl, "dnb": False}
            save_db(fresh)
            push_sb(fresh["_v4_meta"])

            ok, msg = _trigger_gha()
            if ok:
                st.success(f"☁️ **Tournoi envoyé dans GitHub Actions ({zone_lbl}) !** Verrouille ton écran tranquille, puis clique sur Actualiser.")
            else:
                st.info(f"💾 Configuration enregistrée ({zone_lbl}). Lance le workflow **Tournoi Multi-IA** dans l'onglet Actions ({msg}).")

    if st.button("🔄 Actualiser les résultats", use_container_width=True, key="btn_refresh_gha_tr"):
        try:
            st.cache_data.clear()
        except Exception:
            pass
        st.session_state.pop("last_tournoi_res", None)
        st.rerun(scope="fragment")

    last_tr = st.session_state.get("last_tournoi_res")
    if not isinstance(last_tr, dict):
        meta = (load_db() or {}).get("_v4_meta", {})
        last_tr = meta.get("_last_tournoi") if isinstance(meta, dict) else None
        if isinstance(last_tr, dict):
            st.session_state["last_tournoi_res"] = last_tr
    if isinstance(last_tr, dict) and last_tr.get("classement"):
        show_tournoi_res(last_tr)
        

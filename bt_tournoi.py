import random, requests
import streamlit as st
from database import load_db, save_db
from cloud_io import push_sb
from moteur import CHAMPIONNATS
from bt_tournoi_bg import show_tournoi_res, get_user_settled_bets

ALL_MOTEURS = [
    ("V9", "🧬 V9", "🧬V9"), ("V8", "🌌 V8", "🌌V8"), ("V7", "🧪 V7", "🧪V7"), ("V6", "⚛️ V6", "⚛️V6"), ("V5", "🦖 V5", "🦖V5"),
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
                payload = {"moteurs": [list(m) for m in moteurs], "bankroll_bets": sel_bk_bets, "zone_lbl": zone_lbl, "dnb": False}
            else:
                ligs = [lig_cible] if (mode_lig.startswith("🎯") and lig_cible) else random.sample(list(CHAMPIONNATS.keys()), min(nb_rand, tot_ligues))
                zone_lbl = lig_cible if mode_lig.startswith("🎯") else f"🎲 Aléatoire ({len(ligs)})"
                payload = {"moteurs": [list(m) for m in moteurs], "ligs": ligs, "zone_lbl": zone_lbl, "dnb": False}

            fresh = load_db() or db
            fresh.setdefault("_v4_meta", {})["_pending_tournoi"] = payload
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
        

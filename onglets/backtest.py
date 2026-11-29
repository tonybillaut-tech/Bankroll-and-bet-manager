import operator, threading, time
import streamlit as st
import pandas as pd
import requests
from database import load_db, SUPABASE_URL, _sb_headers
from moteur import CHAMPIONNATS, get_v4_params
try:
    from onglets.bt_core import LIGUES_EU, fetch_odds_df, simuler_df, entrainer_ligue
except ImportError:
    from bt_core import LIGUES_EU, fetch_odds_df, simuler_df, entrainer_ligue

@st.cache_resource
def _bg_tasks():
    return {}

def _pick_menu(titre: str, options: list, key: str, default_idx: int = 0):
    if key not in st.session_state or st.session_state[key] not in options:
        st.session_state[key] = options[min(default_idx, len(options) - 1)]
    st.caption(titre)
    with st.popover(f"{st.session_state[key]} ▾", use_container_width=True):
        choix = st.radio(titre, options, index=options.index(st.session_state[key]), key=f"rad_{key}", label_visibility="collapsed")
        if choix != st.session_state[key]:
            st.session_state[key] = choix
            st.rerun()
    return st.session_state[key]

def render_backtest():
    st.subheader("📊 Backtest & Arène IA")
    db, tasks = load_db(), _bg_tasks()
    mode = st.radio("Mode", ["⚔️ Duel IA", "🧠 Entraîner", "🏆 Top 10"], horizontal=True, label_visibility="collapsed")

    if mode == "🏆 Top 10":
        rows = []
        for n, c in CHAMPIONNATS.items():
            cfg = get_v4_params(db, c)
            r4, r5, r6, r7 = round(float(cfg.get("roi_bt", 0)), 1), cfg.get("darwin_roi"), cfg.get("quant_roi"), cfg.get("apex_roi")
            cands_l = [(r4, "🤖 V4")] + ([(float(r5), "🦖 V5")] if r5 is not None else []) + ([(float(r6), "⚛️ V6")] if r6 is not None else []) + ([(float(r7), "👑 V7")] if r7 is not None else [])
            rows.append({"Ligue": n, "🤖 V4": r4, "🦖 V5": r5, "⚛️ V6": r6, "👑 V7": r7, "Leader": operator.itemgetter(1)(max(cands_l))})
        df_top = pd.DataFrame(rows).sort_values("👑 V7", ascending=False)
        podium = sorted([(round(float(df_top[k].dropna().mean()), 1) if df_top[k].notna().any() else 0.0, k) for k in ("🤖 V4", "🦖 V5", "⚛️ V6", "👑 V7")], reverse=True)[:3]
        st.caption("🏆 Podium Moyenne Globale (10 championnats)")
        for col, med, (val, nom) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium):
            col.metric(f"{med} {nom}", f"{val:+.1f}%")
        st.dataframe(df_top, use_container_width=True, hide_index=True)
        return

    custom_df = st.session_state.get("custom_df")
    has_custom = isinstance(custom_df, pd.DataFrame) and len(custom_df) >= 65
    ligue = _pick_menu("🏟️ Cible", (["📂 Ligue Perso (CSV)"] if has_custom else []) + ["🌍 Toutes les ligues (Portefeuille EU)"] + list(CHAMPIONNATS.keys()), "bt_ligue", 0)
    is_all, is_custom = ligue.startswith("🌍"), ligue.startswith("📂")

    with st.expander("⚙️ Paramètres (100€ • Marge 10% • DNB)", expanded=False):
        c1, c2 = st.columns(2)
        cap_init = c1.number_input("💰 Capital (€)", 10.0, 10000.0, 100.0, step=10.0)
        marge_pct = c2.slider("🛡️ Marge (%)", 0, 25, 10, step=2)
        dnb = st.toggle("🔄 DNB", value=True)

    fd_code = None if (is_all or is_custom) else CHAMPIONNATS.get(ligue)
    v4_cfg = get_v4_params(db, "CUSTOM_CSV" if is_custom else fd_code) if not is_all else {}
    t_key = f"{'tr' if mode == '🧠 Entraîner' else 'du'}:{ligue}:{cap_init}:{marge_pct}:{dnb}"
    job = tasks.get(t_key)

    if job and job.get("running"):
        st.progress(job.get("pct", 10), text=f"⏳ Tâche de fond : {job.get('msg', 'En cours...')} (tu peux changer d'app !)")
        time.sleep(1.5)
        st.rerun()

    if mode == "🧠 Entraîner":
        if st.button(f"🧠 Lancer l'entraînement ({ligue})", type="primary", use_container_width=True):
            st_job = {"running": True, "pct": 10, "msg": "Démarrage...", "res": None}
            tasks[t_key], snap_db, snap_cdf = st_job, dict(db), (custom_df.copy() if is_custom else None)
            def _w_tr():
                try:
                    if is_all:
                        for idx, nom_l in enumerate(LIGUES_EU):
                            st_job.update(pct=int((idx / len(LIGUES_EU)) * 95), msg=f"🧠 {nom_l}...")
                            codes_l = CHAMPIONNATS.get(nom_l)
                            df_l = fetch_odds_df(codes_l)
                            if len(df_l) >= 65: entrainer_ligue(snap_db, next(iter(codes_l)), df_l, cap_init, marge_pct, dnb)
                        requests.patch(f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq._v4_meta", headers=_sb_headers(), json={"v4_meta": snap_db["_v4_meta"]}, timeout=10)
                        st_job["res"] = {"ligue": ligue, "multi": True}
                    else:
                        df_w = snap_cdf if is_custom else fetch_odds_df(fd_code)
                        if len(df_w) >= 65:
                            bilan = entrainer_ligue(snap_db, "CUSTOM_CSV" if is_custom else next(iter(fd_code)), df_w, cap_init, marge_pct, dnb)
                            if not is_custom: requests.patch(f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq._v4_meta", headers=_sb_headers(), json={"v4_meta": snap_db["_v4_meta"]}, timeout=8)
                            if bilan: st_job["res"] = {**bilan, "ligue": ligue}
                finally:
                    st_job.update(running=False, pct=100, msg="✅ Terminé !")
            threading.Thread(target=_w_tr, daemon=True).start()
            st.rerun()
        lt = job.get("res") if isinstance(job, dict) else None
        if isinstance(lt, dict) and lt.get("ligue") == ligue:
            st.info(f"🛡️ **Élitisme actif :** candidat (`{lt['try_v5']:+.1f}%`) < champion (`{lt['roi_v5']:+.1f}%`).") if lt.get("kept_old") else st.success(f"✅ **{ligue}** : record enregistré !")
            if not lt.get("multi"):
                for col, lbl, rk, pk in zip(st.columns(3), ("🦖 V5", "⚛️ V6", "👑 V7"), ("roi_v5", "roi_v6", "roi_v7"), ("p_v5", "p_v6", "p_v7")):
                    col.metric(lbl, f"{lt.get(rk, 0):+.1f}%", delta=f"{lt.get(pk, 0)}p")
                if lt.get("hist_v5"): st.line_chart(pd.DataFrame({"🦖 Candidat (€)": lt["hist_v5"]}))
        return

    if st.button(f"⚔️ Lancer le Duel ({ligue})", type="primary", use_container_width=True):
        st_job = {"running": True, "pct": 10, "msg": "Initialisation...", "res": None, "courbes": None}
        tasks[t_key], snap_db, snap_cdf = st_job, dict(db), (custom_df.copy() if is_custom else None)
        def _w_du():
            try:
                keys_m, lbls = ("V2", "V3", "V4", "V5", "V6", "V7"), {"V2": "⚡ V2", "V3": "🧬 V3", "V4": "🤖 V4", "V5": "🦖 V5", "V6": "⚛️ V6", "V7": "👑 V7"}
                if is_all:
                    tot_p, tot_g, cap_l, hists = {k: 0 for k in keys_m}, {k: 0.0 for k in keys_m}, cap_init / len(LIGUES_EU), {k: [] for k in keys_m}
                    for idx, nom_l in enumerate(LIGUES_EU):
                        st_job.update(pct=int((idx / len(LIGUES_EU)) * 90) + 5, msg=f"⏳ {nom_l} ({idx + 1}/{len(LIGUES_EU)})...")
                        codes_l = CHAMPIONNATS.get(nom_l)
                        cfg_l, df_l = get_v4_params(snap_db, codes_l), fetch_odds_df(codes_l)
                        if len(df_l) >= 65:
                            for m_n, cv, av, gv, qv, axv in [("V2", 0.5, 0.8, None, None, None), ("V3", 0.5, 0.8, None, None, None), ("V4", cfg_l.get("C", 0.5), cfg_l.get("alpha", 0.8), None, None, None), ("V5", 0.5, 0.8, cfg_l.get("darwin_genes"), None, None), ("V6", 0.5, 0.8, None, cfg_l.get("quant_params"), None), ("V7", 0.5, 0.8, cfg_l.get("darwin_genes"), cfg_l.get("quant_params"), cfg_l.get("apex_params"))]:
                                pm, _, cf, _, hm = simuler_df(df_l, cap_l, marge_pct, dnb, m_n, cv, av, gv, step_v4=45, quant_params=qv, apex_params=axv)
                                tot_p[m_n], tot_g[m_n] = tot_p[m_n] + pm, tot_g[m_n] + (cf - cap_l)
                                hists[m_n].append(hm)
                    res = {k: (lbls[k], round(cap_init + tot_g[k], 2), round((tot_g[k]/cap_init)*100, 1), tot_p[k]) for k in keys_m}
                    min_l = min((len(x) for ml in hists.values() for x in ml if len(x) > 0), default=0)
                    courbes = {lbls[k]: [round(sum(c), 2) for c in zip(*[x[-min_l:] for x in hists[k] if len(x) >= min_l])] for k in keys_m if min_l > 0}
                else:
                    st_job.update(pct=35, msg=f"⏳ {ligue}...")
                    df_w = snap_cdf if is_custom else fetch_odds_df(fd_code)
                    sims = {"V2": simuler_df(df_w, cap_init, marge_pct, dnb, "V2"), "V3": simuler_df(df_w, cap_init, marge_pct, dnb, "V3"), "V4": simuler_df(df_w, cap_init, marge_pct, dnb, "V4", v4_cfg.get("C", 0.5), v4_cfg.get("alpha", 0.8)), "V5": simuler_df(df_w, cap_init, marge_pct, dnb, "V5", darwin_genes=v4_cfg.get("darwin_genes")), "V6": simuler_df(df_w, cap_init, marge_pct, dnb, "V6", quant_params=v4_cfg.get("quant_params")), "V7": simuler_df(df_w, cap_init, marge_pct, dnb, "V7", darwin_genes=v4_cfg.get("darwin_genes"), quant_params=v4_cfg.get("quant_params"), apex_params=v4_cfg.get("apex_params"))}
                    gp, gc, gr, gh = operator.itemgetter(0), operator.itemgetter(2), operator.itemgetter(3), operator.itemgetter(4)
                    m = min(len(gh(v)) for v in sims.values())
                    res = {k: (lbls[k], gc(sims[k]), gr(sims[k]), gp(sims[k])) for k in keys_m}
                    courbes = {lbls[k]: gh(sims[k])[-m:] for k in keys_m}
                st_job.update(res=res, courbes=courbes)
            finally:
                st_job.update(running=False, pct=100, msg="✅ Terminé !")
        threading.Thread(target=_w_du, daemon=True).start()
        st.rerun()

    if isinstance(job, dict) and job.get("res"):
        res, courbes = job["res"], job["courbes"]
        for grp in (("V7", "V5", "V6"), ("V2", "V3", "V4")):
            for col, k in zip(st.columns(3), grp):
                t, cf, rf, np_ = res[k]
                col.metric(t, f"{cf:.2f} €", delta=f"{rf:+.1f}% ({np_}p)")
                if courbes: st.line_chart(pd.DataFrame(courbes))
    

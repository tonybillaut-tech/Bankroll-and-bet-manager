import operator
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import requests
from database import load_db, SUPABASE_URL, _sb_headers
from moteur import CHAMPIONNATS, get_v4_params
try:
    from onglets.bt_core import LIGUES_EU, fetch_odds_df, simuler_df, entrainer_ligue
except ImportError:
    from bt_core import LIGUES_EU, fetch_odds_df, simuler_df, entrainer_ligue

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

def scroll_to(anchor):
    components.html(f"<script>const el=window.parent.document.getElementById('{anchor}');if(el)el.scrollIntoView({{behavior:'smooth',block:'start'}});</script>", height=0)

def render_backtest():
    st.subheader("📊 Backtest & Arène IA")
    db = load_db()
    mode = st.radio("Mode", ["⚔️ Duel IA", "🧠 Entraîner", "🏆 Top 10"], horizontal=True, label_visibility="collapsed")

    if mode == "🏆 Top 10":
        rows = []
        for n, c in CHAMPIONNATS.items():
            cfg = get_v4_params(db, c)
            r4, r5, r6, r7 = round(float(cfg.get("roi_bt", 0)), 1), cfg.get("darwin_roi"), cfg.get("quant_roi"), cfg.get("apex_roi")
            cands_l = [(r4, "🤖 V4")] + ([(float(r5), "🦖 V5")] if r5 is not None else []) + ([(float(r6), "⚛️ V6")] if r6 is not None else []) + ([(float(r7), "👑 V7")] if r7 is not None else [])
            _, best_lbl = max(cands_l)
            rows.append({"Ligue": n, "🤖 V4": r4, "🦖 V5": r5, "⚛️ V6": r6, "👑 V7": r7, "Leader": best_lbl})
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
    zone_prog = st.empty()

    with st.expander("⚙️ Paramètres (100€ • Marge 10% • DNB)", expanded=False):
        c1, c2 = st.columns(2)
        cap_init = c1.number_input("💰 Capital (€)", 10.0, 10000.0, 100.0, step=10.0)
        marge_pct = c2.slider("🛡️ Marge (%)", 0, 25, 10, step=2)
        dnb = st.toggle("🔄 DNB", value=True)

    fd_code = None if (is_all or is_custom) else CHAMPIONNATS.get(ligue)
    v4_cfg = get_v4_params(db, "CUSTOM_CSV" if is_custom else fd_code) if not is_all else {}

    if mode == "🧠 Entraîner":
        if st.button(f"🧠 Lancer l'entraînement ({ligue})", type="primary", use_container_width=True):
            bar = zone_prog.progress(10, text=f"Entraînement ({ligue})...")
            if is_all:
                for idx, nom_l in enumerate(LIGUES_EU):
                    bar.progress(int((idx / len(LIGUES_EU)) * 95), text=f"🧠 {nom_l}...")
                    codes_l = CHAMPIONNATS.get(nom_l)
                    df_l = fetch_odds_df(codes_l)
                    if len(df_l) >= 65: entrainer_ligue(db, next(iter(codes_l)), df_l, cap_init, marge_pct, dnb)
                requests.patch(f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq._v4_meta", headers=_sb_headers(), json={"v4_meta": db["_v4_meta"]}, timeout=10)
                st.session_state["last_train"] = {"ligue": ligue, "multi": True}
            else:
                df = custom_df.copy() if is_custom else fetch_odds_df(fd_code)
                if len(df) >= 65:
                    bilan = entrainer_ligue(db, "CUSTOM_CSV" if is_custom else next(iter(fd_code)), df, cap_init, marge_pct, dnb, bar=bar)
                    if not is_custom: requests.patch(f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq._v4_meta", headers=_sb_headers(), json={"v4_meta": db["_v4_meta"]}, timeout=8)
                    if bilan: st.session_state["last_train"] = {**bilan, "ligue": ligue}
            bar.progress(100, text="✅ Terminé !")
            st.rerun()

        lt = st.session_state.get("last_train")
        if isinstance(lt, dict) and lt.get("ligue") == ligue:
            st.markdown('<div id="res-bt"></div>', unsafe_allow_html=True)
            st.info(f"🛡️ **Élitisme actif :** candidat (`{lt['try_v5']:+.1f}%`) < champion (`{lt['roi_v5']:+.1f}%`), ancien ADN conservé.") if lt.get("kept_old") else st.success(f"✅ **{ligue}** : record enregistré !")
            if not lt.get("multi"):
                for col, lbl, rk, pk in zip(st.columns(3), ("🦖 V5", "⚛️ V6", "👑 V7"), ("roi_v5", "roi_v6", "roi_v7"), ("p_v5", "p_v6", "p_v7")):
                    col.metric(lbl, f"{lt.get(rk, 0):+.1f}%", delta=f"{lt.get(pk, 0)}p")
                if lt.get("hist_v5"): st.line_chart(pd.DataFrame({"🦖 Candidat (€)": lt["hist_v5"]}))
            scroll_to("res-bt")
        return

    if st.button(f"⚔️ Lancer le Duel ({ligue})", type="primary", use_container_width=True):
        bar = zone_prog.progress(10, text="Simulation en cours...")
        keys_m = ("V2", "V3", "V4", "V5", "V6", "V7")
        lbls = {"V2": "⚡ V2", "V3": "🧬 V3", "V4": "🤖 V4", "V5": "🦖 V5", "V6": "⚛️ V6", "V7": "👑 V7"}
        if is_all:
            tot_p, tot_g, cap_l, hists = {k: 0 for k in keys_m}, {k: 0.0 for k in keys_m}, cap_init / len(LIGUES_EU), {k: [] for k in keys_m}
            for idx, nom_l in enumerate(LIGUES_EU):
                bar.progress(int((idx / len(LIGUES_EU)) * 90), text=f"⏳ {nom_l} ({idx + 1}/{len(LIGUES_EU)})...")
                codes_l = CHAMPIONNATS.get(nom_l)
                cfg_l, df_l = get_v4_params(db, codes_l), fetch_odds_df(codes_l)
                if len(df_l) >= 65:
                    for m_n, cv, av, gv, qv, axv in [("V2", 0.5, 0.8, None, None, None), ("V3", 0.5, 0.8, None, None, None), ("V4", cfg_l.get("C", 0.5), cfg_l.get("alpha", 0.8), None, None, None), ("V5", 0.5, 0.8, cfg_l.get("darwin_genes"), None, None), ("V6", 0.5, 0.8, None, cfg_l.get("quant_params"), None), ("V7", 0.5, 0.8, cfg_l.get("darwin_genes"), cfg_l.get("quant_params"), cfg_l.get("apex_params"))]:
                        pm, _, cf, _, hm = simuler_df(df_l, cap_l, marge_pct, dnb, m_n, cv, av, gv, step_v4=45, quant_params=qv, apex_params=axv)
                        tot_p[m_n], tot_g[m_n] = tot_p[m_n] + pm, tot_g[m_n] + (cf - cap_l)
                        hists[m_n].append(hm)
            res = {k: (lbls[k], round(cap_init + tot_g[k], 2), round((tot_g[k]/cap_init)*100, 1), tot_p[k]) for k in keys_m}
            min_l = min((len(x) for ml in hists.values() for x in ml if len(x) > 0), default=0)
            courbes = {lbls[k]: [round(sum(c), 2) for c in zip(*[x[-min_l:] for x in hists[k] if len(x) >= min_l])] for k in keys_m if min_l > 0}
        else:
            df = custom_df.copy() if is_custom else fetch_odds_df(fd_code)
            sims = {
                "V2": simuler_df(df, cap_init, marge_pct, dnb, "V2"),
                "V3": simuler_df(df, cap_init, marge_pct, dnb, "V3"),
                "V4": simuler_df(df, cap_init, marge_pct, dnb, "V4", v4_cfg.get("C", 0.5), v4_cfg.get("alpha", 0.8)),
                "V5": simuler_df(df, cap_init, marge_pct, dnb, "V5", darwin_genes=v4_cfg.get("darwin_genes")),
                "V6": simuler_df(df, cap_init, marge_pct, dnb, "V6", quant_params=v4_cfg.get("quant_params")),
                "V7": simuler_df(df, cap_init, marge_pct, dnb, "V7", darwin_genes=v4_cfg.get("darwin_genes"), quant_params=v4_cfg.get("quant_params"), apex_params=v4_cfg.get("apex_params")),
            }
            get_p, get_cap, get_roi, get_hist = operator.itemgetter(0), operator.itemgetter(2), operator.itemgetter(3), operator.itemgetter(4)
            m = min(len(get_hist(v)) for v in sims.values())
            res = {k: (lbls[k], get_cap(sims[k]), get_roi(sims[k]), get_p(sims[k])) for k in keys_m}
            courbes = {lbls[k]: get_hist(sims[k])[-m:] for k in keys_m}
        bar.progress(100, text="✅ Terminé !")
        st.session_state["last_duel"] = {"ligue": ligue, "res": res, "courbes": courbes, "sc": True}

    ld = st.session_state.get("last_duel")
    if isinstance(ld, dict) and ld.get("ligue") == ligue:
        res, courbes = ld["res"], ld["courbes"]
        st.markdown('<div id="res-bt"></div>', unsafe_allow_html=True)
        for grp in (("V7", "V5", "V6"), ("V2", "V3", "V4")):
            for col, k in zip(st.columns(3), grp):
                t, cf, rf, np_ = res[k]
                col.metric(t, f"{cf:.2f} €", delta=f"{rf:+.1f}% ({np_}p)")
        if courbes: st.line_chart(pd.DataFrame(courbes))
        if ld.get("sc"):
            ld["sc"] = False
            scroll_to("res-bt")
    

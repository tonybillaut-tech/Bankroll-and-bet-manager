import streamlit as st
from moteur import CHAMPIONNATS, fetch_matches
from custom_algo import DEFAULT_GENES, backtest_custom_algo
from algo_studio_io import mobile_download_link, persist_custom_algos, render_json_box

def _clamp(val, lo, hi, default):
    try:
        v = float(val)
        return v if lo <= v <= hi else default
    except (TypeError, ValueError):
        return default

def _reset_studio_fields(fr: bool):
    st.session_state["_st_loaded_name"] = ""
    st.session_state["st_algo_name"] = "Mon Modèle #1" if fr else "My Model #1"
    st.session_state["st_win"] = int(DEFAULT_GENES["window"])
    st.session_state["st_vnd"] = int(round(DEFAULT_GENES["vnd_weight"] * 100))
    st.session_state["st_home"] = float(DEFAULT_GENES["home_boost"])
    st.session_state["st_draw"] = float(DEFAULT_GENES["draw_sens"])
    st.session_state["st_dec"] = float(DEFAULT_GENES["decay"])
    st.session_state["st_minp"] = float(DEFAULT_GENES["min_prob"])
    st.session_state.pop("st_in_minp_v2", None)

def render_algo_studio(db: dict, ukey: str, u_data: dict, fr: bool):
    st.markdown("### 🧬 Créateur d'Algorithme Personnel" if fr else "### 🧬 Custom Algorithm Builder")
    st.caption(
        "Configure tes paramètres dans les limites indiquées sous chaque case, teste ton modèle sur une ligue réelle puis enregistre-le."
        if fr else
        "Configure your parameters within the limits shown below each box, backtest on a real league, then save it."
    )

    saved_algos = dict(u_data.get("custom_algos") or {})
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        saved_algos.update(st.session_state["_local_custom_algos"])

    if st.session_state.get("_st_flash"):
        st.success(st.session_state.pop("_st_flash"))

    opt_new = "✨ Nouveau modèle vierge" if fr else "✨ New blank model"
    c_sel, c_new = st.columns([3, 1], vertical_alignment="bottom")
    sel_edit = c_sel.selectbox(f"📂 {'Mes algorithmes' if fr else 'My algorithms'} ({len(saved_algos)})", [opt_new] + list(saved_algos.keys()), key="st_edit_sel")

    def _on_new_click():
        _reset_studio_fields(fr)
        st.session_state["st_edit_sel"] = opt_new

    c_new.button("➕ Nouveau" if fr else "➕ New", use_container_width=True, key="st_btn_new", on_click=_on_new_click)

    if sel_edit in saved_algos and st.session_state.get("_st_loaded_name") != sel_edit:
        st.session_state["_st_loaded_name"] = sel_edit
        st.session_state["st_algo_name"] = sel_edit
        g_load = {**DEFAULT_GENES, **saved_algos[sel_edit]}
        st.session_state["st_win"] = int(_clamp(g_load["window"], 5, 16, 10))
        st.session_state["st_vnd"] = int(_clamp(round(float(g_load["vnd_weight"]) * 100), 0, 100, 60))
        st.session_state["st_home"] = _clamp(g_load["home_boost"], 0.80, 1.50, 1.15)
        st.session_state["st_draw"] = _clamp(g_load["draw_sens"], 0.70, 1.35, 1.00)
        st.session_state["st_dec"] = _clamp(g_load["decay"], 0.85, 1.00, 0.94)
        st.session_state["st_minp"] = _clamp(g_load["min_prob"], 45.0, 65.0, 50.0)
        st.session_state.pop("st_in_minp_v2", None)

    v_win = int(_clamp(st.session_state.get("st_win"), 5, 16, 10))
    v_vnd = int(_clamp(st.session_state.get("st_vnd"), 0, 100, 60))
    v_home = _clamp(st.session_state.get("st_home"), 0.80, 1.50, 1.15)
    v_draw = _clamp(st.session_state.get("st_draw"), 0.70, 1.35, 1.00)
    v_dec = _clamp(st.session_state.get("st_dec"), 0.85, 1.00, 0.94)
    v_minp = _clamp(st.session_state.get("st_minp"), 45.0, 65.0, 50.0)
    st.session_state["st_minp"] = v_minp

    with st.form("st_studio_form", border=True):
        algo_name_in = st.text_input("🏷️ Nom de ton algorithme" if fr else "🏷️ Algorithm name", value=st.session_state.get("st_algo_name", "Mon Modèle #1" if fr else "My Model #1"))

        c1, c2 = st.columns(2, vertical_alignment="top")
        with c1:
            win_n = st.number_input("📅 Fenêtre matchs" if fr else "📅 Match window", 5, 16, value=v_win, step=1)
            st.caption("Limites : **5 à 16** matchs" if fr else "Limits: **5 to 16** matches")
        with c2:
            vnd_pct = st.number_input("⚖️ Poids V/N/D (%)" if fr else "⚖️ W/D/L weight (%)", 0, 100, value=v_vnd, step=5)
            st.caption("Limites : **0 % à 100 %** (résultats vs buts)" if fr else "Limits: **0% to 100%** (W/D/L vs goals)")

        c3, c4 = st.columns(2, vertical_alignment="top")
        with c3:
            home_b = st.number_input("🏠 Avantage Domicile" if fr else "🏠 Home Boost", 0.80, 1.50, value=v_home, step=0.05, format="%.2f")
            st.caption("Limites : **0.80 à 1.50** (1.00 = neutre)" if fr else "Limits: **0.80 to 1.50** (1.00 = neutral)")
        with c4:
            draw_s = st.number_input("🤝 Sensibilité Nul" if fr else "🤝 Draw Sensitivity", 0.70, 1.35, value=v_draw, step=0.05, format="%.2f")
            st.caption("Limites : **0.70 à 1.35** (1.00 = normal)" if fr else "Limits: **0.70 to 1.35** (1.00 = normal)")

        c5, c6 = st.columns(2, vertical_alignment="top")
        with c5:
            decay = st.number_input("⏳ Oubli temporel" if fr else "⏳ Time Decay", 0.85, 1.00, value=v_dec, step=0.01, format="%.2f")
            st.caption("Limites : **0.85 à 1.00** (1.00 = poids égal)" if fr else "Limits: **0.85 to 1.00** (1.00 = equal weight)")
        with c6:
            min_p = st.number_input("🎯 Proba minimale (%)" if fr else "🎯 Min Probability (%)", 45.0, 65.0, value=v_minp, step=1.0, format="%.1f", key="st_in_minp_v2")
            st.caption("Limites : **45.0 % à 65.0 %** (50.0 % conseillé)" if fr else "Limits: **45.0% to 65.0%** (50.0% advised)")

        lig_test = st.selectbox("🏟️ Ligue de test (150 matchs)" if fr else "🏟️ Test league (150 matches)", list(CHAMPIONNATS.keys()), key="st_test_lig")

        fb1, fb2 = st.columns(2)
        sub_test = fb1.form_submit_button("▶️ Tester" if fr else "▶️ Backtest", use_container_width=True)
        sub_save = fb2.form_submit_button("💾 Enregistrer" if fr else "💾 Save", type="primary", use_container_width=True)

    algo_name = str(algo_name_in or "").strip()
    genes_cur = {
        "window": int(_clamp(win_n, 5, 16, 10)),
        "vnd_weight": round(_clamp(vnd_pct, 0, 100, 60) / 100.0, 2),
        "home_boost": round(_clamp(home_b, 0.80, 1.50, 1.15), 2),
        "draw_sens": round(_clamp(draw_s, 0.70, 1.35, 1.00), 2),
        "decay": round(_clamp(decay, 0.85, 1.00, 0.94), 2),
        "min_prob": round(_clamp(min_p, 45.0, 65.0, 50.0), 1),
    }

    if sub_test or sub_save:
        st.session_state.update({"st_algo_name": algo_name, "st_win": genes_cur["window"], "st_vnd": int(round(genes_cur["vnd_weight"] * 100)), "st_home": genes_cur["home_boost"], "st_draw": genes_cur["draw_sens"], "st_dec": genes_cur["decay"], "st_minp": genes_cur["min_prob"]})

    if sub_test:
        with st.spinner("Simulation..." if fr else "Simulating..."):
            df_t, _ = fetch_matches(CHAMPIONNATS.get(lig_test))
            res_bt = backtest_custom_algo(df_t, genes_cur)
        st.session_state["st_last_bt"] = (lig_test, res_bt)

    if isinstance(st.session_state.get("st_last_bt"), tuple):
        lg_b, rb = st.session_state["st_last_bt"]
        with st.container(border=True):
            st.caption(f"📊 **{'Résultat test' if fr else 'Backtest result'} : {lg_b}**")
            m1, m2, m3 = st.columns(3)
            m1.metric("Paris" if fr else "Bets", f"{rb['paris']}")
            m2.metric("Réussite" if fr else "Win Rate", f"{rb['wr']:.1f}%")
            m3.metric("ROI / Gain" if fr else "ROI / Profit", f"{rb['roi']:+.1f}%", f"{rb['gain']:+.2f} €")

    if sub_save:
        if not algo_name:
            st.warning("⚠️ Donne un nom à ton algorithme." if fr else "⚠️ Please name your algorithm.")
        else:
            saved_algos[algo_name] = genes_cur
            st.session_state["_st_loaded_name"] = algo_name
            persist_custom_algos(db, ukey, saved_algos)
            st.session_state["_st_flash"] = f"✅ Algorithme **{algo_name}** enregistré !" if fr else f"✅ Algorithm **{algo_name}** saved!"
            st.rerun()

    if algo_name in saved_algos:
        def _on_del_click():
            saved_algos.pop(algo_name, None)
            _reset_studio_fields(fr)
            st.session_state["st_edit_sel"] = opt_new
            persist_custom_algos(db, ukey, saved_algos)

        st.button("🗑️ Supprimer ce modèle" if fr else "🗑️ Delete this model", use_container_width=True, key="st_btn_del", on_click=_on_del_click)

    render_json_box(db, ukey, saved_algos, algo_name, genes_cur, fr)
            

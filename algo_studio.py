import base64
import json
import streamlit as st
from database import save_db
from moteur import CHAMPIONNATS, fetch_matches
from custom_algo import DEFAULT_GENES, backtest_custom_algo

def mobile_download_link(raw_str: str, filename: str, label: str, mime: str = "text/csv"):
    b64 = base64.b64encode(raw_str.encode("utf-8-sig")).decode("ascii")
    href = f"data:{mime};charset=utf-8;base64,{b64}"
    st.markdown(
        f'<a href="{href}" download="{filename}" style="display:block;text-align:center;padding:0.55rem 1rem;'
        f'background:#1e293b;color:#f8fafc;border:1px solid #475569;border-radius:0.5rem;'
        f'text-decoration:none;font-weight:600;margin-bottom:0.5rem;">{label}</a>',
        unsafe_allow_html=True,
    )

def _reset_studio_fields(fr: bool):
    st.session_state["_st_loaded_name"] = ""
    st.session_state["st_algo_name"] = "Mon Modèle #1" if fr else "My Model #1"
    st.session_state["st_win"] = int(DEFAULT_GENES["window"])
    st.session_state["st_vnd"] = int(round(DEFAULT_GENES["vnd_weight"] * 100))
    st.session_state["st_home"] = float(DEFAULT_GENES["home_boost"])
    st.session_state["st_draw"] = float(DEFAULT_GENES["draw_sens"])
    st.session_state["st_dec"] = float(DEFAULT_GENES["decay"])
    st.session_state["st_minp"] = float(DEFAULT_GENES["min_prob"])

def render_algo_studio(db: dict, ukey: str, u_data: dict, fr: bool):
    st.markdown("### 🧬 Créateur d'Algorithme Personnel" if fr else "### 🧬 Custom Algorithm Builder")
    st.caption(
        "Configure tes propres facteurs, teste ton modèle sur une ligue réelle puis enregistre-le dans ton espace personnel pour l'utiliser dans **Analyse**."
        if fr else
        "Configure your own factors, backtest on a real league, then save it to your personal space to use in **Analysis**."
    )

    saved_algos = dict(u_data.get("custom_algos") or {})
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        saved_algos.update(st.session_state["_local_custom_algos"])

    if st.session_state.get("_st_flash"):
        st.success(st.session_state.pop("_st_flash"))

    opt_new = "✨ Nouveau modèle vierge" if fr else "✨ New blank model"
    opts_list = [opt_new] + list(saved_algos.keys())
    c_sel, c_new = st.columns([3, 1], vertical_alignment="bottom")
    sel_edit = c_sel.selectbox(
        f"📂 {'Mes algorithmes' if fr else 'My algorithms'} ({len(saved_algos)})",
        opts_list,
        key="st_edit_sel",
    )

    def _on_new_click():
        _reset_studio_fields(fr)
        st.session_state["st_edit_sel"] = opt_new

    c_new.button("➕ Nouveau" if fr else "➕ New", use_container_width=True, key="st_btn_new", on_click=_on_new_click)

    if sel_edit in saved_algos and st.session_state.get("_st_loaded_name") != sel_edit:
        st.session_state["_st_loaded_name"] = sel_edit
        st.session_state["st_algo_name"] = sel_edit
        g_load = {**DEFAULT_GENES, **saved_algos[sel_edit]}
        st.session_state["st_win"] = int(g_load["window"])
        st.session_state["st_vnd"] = int(round(g_load["vnd_weight"] * 100))
        st.session_state["st_home"] = float(g_load["home_boost"])
        st.session_state["st_draw"] = float(g_load["draw_sens"])
        st.session_state["st_dec"] = float(g_load["decay"])
        st.session_state["st_minp"] = float(g_load["min_prob"])

    with st.form("st_studio_form", border=True):
        algo_name_in = st.text_input(
            "🏷️ Nom de ton algorithme" if fr else "🏷️ Algorithm name",
            value=st.session_state.get("st_algo_name", "Mon Modèle #1" if fr else "My Model #1"),
        )

        c1, c2 = st.columns(2, vertical_alignment="bottom")
        win_n = c1.number_input("📅 Fenêtre (m)" if fr else "📅 Window (m)", 5, 16, int(st.session_state.get("st_win") or 10), step=1)
        vnd_pct = c2.number_input("⚖️ Poids V/N/D (%)" if fr else "⚖️ W/D/L (%)", 0, 100, int(st.session_state.get("st_vnd") if st.session_state.get("st_vnd") is not None else 60), step=5)

        c3, c4 = st.columns(2, vertical_alignment="bottom")
        home_b = c3.number_input("🏠 Avantage Dom." if fr else "🏠 Home Boost", 0.80, 1.50, float(st.session_state.get("st_home") or 1.15), step=0.05, format="%.2f")
        draw_s = c4.number_input("🤝 Sensibilité Nul" if fr else "🤝 Draw Sens.", 0.70, 1.35, float(st.session_state.get("st_draw") or 1.00), step=0.05, format="%.2f")

        c5, c6 = st.columns(2, vertical_alignment="bottom")
        decay = c5.number_input("⏳ Oubli (Decay)" if fr else "⏳ Decay", 0.85, 1.00, float(st.session_state.get("st_dec") or 0.94), step=0.01, format="%.2f")
        min_p = c6.number_input("🎯 Proba min (%)" if fr else "🎯 Min Prob (%)", 45.0, 65.0, float(st.session_state.get("st_minp") or 50.0), step=1.0, format="%.1f")

        lig_test = st.selectbox("🏟️ Ligue de test (150 matchs)" if fr else "🏟️ Test league (150 matches)", list(CHAMPIONNATS.keys()), key="st_test_lig")

        fb1, fb2 = st.columns(2)
        sub_test = fb1.form_submit_button("▶️ Tester" if fr else "▶️ Backtest", use_container_width=True)
        sub_save = fb2.form_submit_button("💾 Enregistrer" if fr else "💾 Save", type="primary", use_container_width=True)

    algo_name = str(algo_name_in or "").strip()
    genes_cur = {
        "window": int(win_n if win_n is not None else 10),
        "vnd_weight": round(float(vnd_pct if vnd_pct is not None else 60) / 100.0, 2),
        "home_boost": round(float(home_b if home_b is not None else 1.15), 2),
        "draw_sens": round(float(draw_s if draw_s is not None else 1.00), 2),
        "decay": round(float(decay if decay is not None else 0.94), 2),
        "min_prob": round(float(min_p if min_p is not None else 50.0), 1),
    }

    if sub_test or sub_save:
        st.session_state["st_algo_name"] = algo_name
        st.session_state["st_win"] = genes_cur["window"]
        st.session_state["st_vnd"] = int(round(genes_cur["vnd_weight"] * 100))
        st.session_state["st_home"] = genes_cur["home_boost"]
        st.session_state["st_draw"] = genes_cur["draw_sens"]
        st.session_state["st_dec"] = genes_cur["decay"]
        st.session_state["st_minp"] = genes_cur["min_prob"]

    if sub_test:
        fd = CHAMPIONNATS.get(lig_test)
        with st.spinner("Simulation..." if fr else "Simulating..."):
            df_t, _ = fetch_matches(fd)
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
            st.session_state["_local_custom_algos"] = saved_algos
            st.session_state["_st_loaded_name"] = algo_name
            if ukey and isinstance(db.get(ukey), dict):
                db[ukey]["custom_algos"] = saved_algos
                save_db({ukey: db[ukey]})
            st.session_state["_st_flash"] = (
                f"✅ Algorithme **{algo_name}** enregistré !"
                if fr else
                f"✅ Algorithm **{algo_name}** saved!"
            )
            st.rerun()

    if algo_name in saved_algos:
        def _on_del_click():
            saved_algos.pop(algo_name, None)
            st.session_state["_local_custom_algos"] = saved_algos
            _reset_studio_fields(fr)
            st.session_state["st_edit_sel"] = opt_new
            if ukey and isinstance(db.get(ukey), dict):
                db[ukey]["custom_algos"] = saved_algos
                save_db({ukey: db[ukey]})

        st.button("🗑️ Supprimer ce modèle" if fr else "🗑️ Delete this model", use_container_width=True, key="st_btn_del", on_click=_on_del_click)

    with st.expander("📤 Exporter ou Importer un algorithme (.json)" if fr else "📤 Export or Import an algorithm (.json)"):
        export_payload = json.dumps({"name": algo_name or "Custom_IA", "genes": genes_cur}, indent=2, ensure_ascii=False)
        safe_fn = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in (algo_name or "custom_ia")) + ".json"
        mobile_download_link(
            export_payload,
            safe_fn,
            "⬇️ Télécharger ce modèle (.json)" if fr else "⬇️ Download this model (.json)",
            mime="application/json",
        )
        up_json = st.file_uploader("📥 Importer un fichier .json" if fr else "📥 Upload a .json file", type=["json"], key="st_up_json")
        if up_json is not None:
            try:
                data_j = json.loads(up_json.getvalue().decode("utf-8", errors="ignore"))
                j_name = str(data_j.get("name") or up_json.name.replace(".json", "")).strip()
                j_genes = {**DEFAULT_GENES, **(data_j.get("genes") or data_j)}
                saved_algos[j_name] = j_genes
                st.session_state["_local_custom_algos"] = saved_algos
                if ukey and isinstance(db.get(ukey), dict):
                    db[ukey]["custom_algos"] = saved_algos
                    save_db({ukey: db[ukey]})
                st.success(f"✅ Modèle **{j_name}** importé et sauvegardé !" if fr else f"✅ Model **{j_name}** imported and saved!")
            except Exception as e:
                st.error(f"Erreur JSON : {e}")
            

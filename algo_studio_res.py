import streamlit as st
import pandas as pd
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_io import persist_custom_algos, render_json_box

def clamp_val(val, lo, hi, default):
    try:
        v = float(val)
        return v if lo <= v <= hi else default
    except (TypeError, ValueError):
        return default

def apply_genes_to_state(g: dict):
    f_code = str(g.get("formula", "hybrid"))
    st.session_state["st_formula"] = f_code if f_code in FORMULA_LABELS else "hybrid"
    st.session_state["st_win"] = int(clamp_val(g.get("window"), 5, 16, 10))
    st.session_state["st_vnd"] = int(clamp_val(round(float(g.get("vnd_weight", 0.6)) * 100), 0, 100, 60))
    st.session_state["st_home"] = clamp_val(g.get("home_boost"), 0.80, 1.50, 1.15)
    st.session_state["st_draw"] = clamp_val(g.get("draw_sens"), 0.70, 1.35, 1.00)
    st.session_state["st_dec"] = clamp_val(g.get("decay"), 0.85, 1.00, 0.94)
    st.session_state["st_minp"] = clamp_val(g.get("min_prob"), 45.0, 65.0, 50.0)
    st.session_state.pop("st_in_minp_v2", None)

def reset_studio_fields(fr: bool):
    st.session_state["_st_loaded_name"] = ""
    st.session_state["st_algo_name"] = "Mon Modèle #1" if fr else "My Model #1"
    apply_genes_to_state(DEFAULT_GENES)

def render_studio_results_and_actions(db: dict, ukey: str, saved_algos: dict, algo_name: str, genes_cur: dict, sub_save: bool, opt_new: str, fr: bool):
    f_cur = FORMULA_LABELS.get(genes_cur.get("formula", "hybrid"), "⚖️ Hybride Linéaire")
    st.caption(f"🧮 **{'Formule active' if fr else 'Active formula'} :** {f_cur}")

    if isinstance(st.session_state.get("st_last_bk"), tuple):
        m_nm, bkr = st.session_state["st_last_bk"]
        with st.container(border=True):
            if not bkr or bkr.get("valid_matches", 0) == 0:
                st.info("Aucun match terminé avec 3 cotes trouvé dans ta bankroll." if fr else "No settled matches with 3 odds found in your bankroll.")
            else:
                st.caption(f"📋 **{'Duel sur tes' if fr else 'Benchmark on your'} {bkr['valid_matches']} {'matchs réels' if fr else 'real matches'}**")
                df_cmp = pd.DataFrame([
                    {"Modèle" if fr else "Model": f"🛠️ {m_nm}", "Paris" if fr else "Bets": bkr["custom"]["paris"], "%": f"{bkr['custom']['wr']:.0f}%", "ROI (%)": bkr["custom"]["roi"], "Gain (€)": bkr["custom"]["gain"]},
                    {"Modèle" if fr else "Model": "📐 Tony (v1)", "Paris" if fr else "Bets": bkr["tony1"]["paris"], "%": f"{bkr['tony1']['wr']:.0f}%", "ROI (%)": bkr["tony1"]["roi"], "Gain (€)": bkr["tony1"]["gain"]},
                    {"Modèle" if fr else "Model": "🤖 V4 Méta-IA", "Paris" if fr else "Bets": bkr["v4"]["paris"], "%": f"{bkr['v4']['wr']:.0f}%", "ROI (%)": bkr["v4"]["roi"], "Gain (€)": bkr["v4"]["gain"]},
                ]).sort_values(by="Gain (€)", ascending=False)
                st.dataframe(df_cmp, use_container_width=True, hide_index=True)

    if isinstance(st.session_state.get("st_last_bt"), tuple):
        lg_b, rb = st.session_state["st_last_bt"]
        with st.container(border=True):
            st.caption(f"📊 **{'Résultat ligue' if fr else 'League result'} : {lg_b}**")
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
            reset_studio_fields(fr)
            st.session_state["st_edit_sel"] = opt_new
            persist_custom_algos(db, ukey, saved_algos)

        st.button("🗑️ Supprimer ce modèle" if fr else "🗑️ Delete this model", use_container_width=True, key="st_btn_del", on_click=_on_del_click)

    render_json_box(db, ukey, saved_algos, algo_name, genes_cur, fr)

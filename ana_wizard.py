import streamlit as st
from database import save_db
from ana_core import pick_opt, eval_match
from ana_algo_picker import select_analysis_algo
from ana_draft import save_ana_draft, clear_ana_draft
from ana_ui import render_match_banner
import ana_view

def render_ana_step1_match(eqs: list, fr: bool):
    with st.container(border=True):
        st.markdown(f"**1️⃣ {'Étape 1/3 • Choix des équipes' if fr else 'Step 1/3 • Select Teams'}**")
        c_eq1, c_eq2 = st.columns(2)
        with c_eq1:
            eq1 = pick_opt("🏠 Dom." if fr else "🏠 Home", eqs, "a_eq1", 0)
        with c_eq2:
            eq2 = pick_opt("✈️ Ext." if fr else "✈️ Away", eqs, "a_eq2", 1)
        if eq1 == eq2:
            st.warning("Choisis deux équipes différentes." if fr else "Please pick two different teams.")
            return
        if st.button("➡️ Continuer vers les cotes" if fr else "➡️ Next: Odds & AI Engine", key="ana_next_s2", type="primary", use_container_width=True):
            st.session_state["ana_step"] = 2
            st.rerun()

def render_ana_step2_odds(db: dict, user: str, u: dict, is_pro: bool, essai: int, df, v4c: dict, code_fd: str, ligue: str, eq1: str, eq2: str, custom_algos: dict, fr: bool):
    with st.container(border=True):
        st.markdown(f"**2️⃣ {'Étape 2/3 • Cotes & Moteur IA' if fr else 'Step 2/3 • Odds & AI Engine'}**")
        kc1, kcn, kc2 = st.session_state.get("_keep_cotes", (None, None, None))
        ko_prev = str(st.session_state.get("_keep_kickoff", "") or "").strip()
        render_match_banner(ligue, eq1, eq2, cotes=(kc1, kcn, kc2), kickoff=ko_prev)

        algo = select_analysis_algo(ligue, v4c, custom_algos, is_pro, fr)
        st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = ligue, algo

        st.session_state.setdefault("ana_ko_in", ko_prev)
        with st.form(f"ana_form_{code_fd}_{eq1}_{eq2}", clear_on_submit=False):
            k1, kn, k2 = st.columns(3)
            c1_b = k1.number_input("Cote 1", 1.01, 50.0, value=kc1, placeholder="2.10", step=0.05)
            cn_b = kn.number_input("Cote N", 1.01, 50.0, value=kcn, placeholder="3.30", step=0.05)
            c2_b = k2.number_input("Cote 2", 1.01, 50.0, value=kc2, placeholder="3.40", step=0.05)
            ko_in = st.text_input("🕒 Coup d'envoi" if fr else "🕒 Kickoff", key="ana_ko_in", placeholder="09/12 21:00")
            dnb = st.toggle("🔄 Remboursé si Nul" if fr else "🔄 Draw No Bet (DNB)", False)
            submitted = st.form_submit_button(f"🚀 {'Lancer l analyse avec' if fr else 'Analyze with'} {algo}", type="primary", use_container_width=True)

        if submitted:
            if not (c1_b and cn_b and c2_b):
                st.warning("⚠️ Saisis les 3 cotes avant de valider." if fr else "⚠️ Enter all 3 odds first.")
                return
            ko_final = str(ko_in or st.session_state.get("_keep_kickoff") or "").strip()
            st.session_state["_keep_kickoff"], st.session_state["_keep_cotes"] = ko_final, (float(c1_b), float(cn_b), float(c2_b))
            if not is_pro and essai >= 10:
                st.error("🔒 10 analyses gratuites épuisées." if fr else "🔒 10 free analyses used.")
                return
            if not is_pro and user:
                u["essai"] = essai + 1
                db[user] = u
                save_db(db)
            t1, tn, t2, l1, l2, q_info = eval_match(algo, df, eq1, eq2, float(c1_b), float(cn_b), float(c2_b), v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params"), v4c)
            st.session_state["last_ana"] = {"ligue": ligue, "eq1": eq1, "eq2": eq2, "code": code_fd, "kickoff": ko_final, "moteur": algo, "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2, "c1": float(c1_b), "cn": float(cn_b), "c2": float(c2_b), "dnb": dnb, "q_info": q_info}
            st.session_state["ana_step"] = 3
            save_ana_draft(db, user, u)
            st.rerun()

def render_ana_step3_verdict(db: dict, user: str, u: dict, cap: float, is_pro: bool, r_pct: float, dd_m: float, df, v4c: dict, code_fd: str, res: dict, fr: bool):
    ana_view.render_ana_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, code_fd, res)
    st.divider()
    if st.button("🔄 Nouvelle analyse" if fr else "🔄 New analysis", key="ana_new_cycle_btn", type="primary", use_container_width=True):
        st.session_state.pop("last_ana", None)
        st.session_state.pop("_keep_cotes", None)
        st.session_state.pop("_keep_kickoff", None)
        st.session_state["ana_step"] = 1
        clear_ana_draft(db, user, u)
        st.rerun()


import streamlit as st
from ocr_cotes import scan_bookmaker_image, match_teams_in_league
from ana_core import pick_opt

def inject_analyse_css():
    st.markdown("""
    <style>
    div[data-testid="stHorizontalBlock"] div[data-testid="stExpander"] details summary {
        height: 46px !important;
        min-height: 46px !important;
        max-height: 46px !important;
        display: flex !important;
        align-items: center !important;
        white-space: nowrap !important;
        overflow: hidden !important;
    }
    div[data-testid="stHorizontalBlock"] div[data-testid="stExpander"] details summary p {
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        margin: 0 !important;
        font-size: 0.92rem !important;
    }
    </style>
    """, unsafe_allow_html=True)

def render_ocr_box(fr):
    with st.expander("📸 Remplissage express par capture bookmaker" if fr else "📸 Express fill via bookmaker screenshot", expanded=False):
        cap_img = st.file_uploader("Importer une capture d'écran" if fr else "Upload a screenshot", type=["png", "jpg", "jpeg", "webp"], key="ocr_img_up")
        if cap_img is not None and st.button("⚡ Extraire Ligue, Équipes & Cotes" if fr else "⚡ Extract League, Teams & Odds", type="primary", use_container_width=True):
            res_ocr = scan_bookmaker_image(cap_img.getvalue(), cap_img.type)
            if res_ocr.get("err"):
                st.error(res_ocr["err"])
            else:
                st.session_state.pop("last_ana", None)
                if res_ocr.get("ligue"):
                    st.session_state["a_lig"] = res_ocr["ligue"]
                st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
                st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
                st.session_state["_keep_cotes"] = (res_ocr["c1"], res_ocr["cn"], res_ocr["c2"])
                st.rerun()

def render_teams_and_odds(fr, eqs, code_fd):
    ocr_t = st.session_state.pop("_ocr_teams", None)
    if isinstance(ocr_t, tuple) and len(ocr_t) >= 2:
        m1, m2 = match_teams_in_league(ocr_t[0], ocr_t[1], eqs)
        if m1: st.session_state["a_eq1"] = m1
        if m2: st.session_state["a_eq2"] = m2
        ko_txt = f" • 🕒 **{ocr_t[2]}**" if (len(ocr_t) >= 3 and ocr_t[2]) else ""
        st.success(f"📸 **Capture reconnue :** {m1 or ocr_t[0]} vs {m2 or ocr_t[1]}{ko_txt}" if fr else f"📸 **Screenshot recognized:** {m1 or ocr_t[0]} vs {m2 or ocr_t[1]}{ko_txt}")

    c_eq1, c_eq2 = st.columns(2)
    with c_eq1:
        eq1 = pick_opt("🏠 Dom." if fr else "🏠 Home", eqs, "a_eq1", 0)
    with c_eq2:
        eq2 = pick_opt("✈️ Ext." if fr else "✈️ Away", eqs, "a_eq2", 1)

    kc1, kcn, kc2 = st.session_state.get("_keep_cotes", (None, None, None))
    ko_cur = str(st.session_state.get("_keep_kickoff", "") or "")
    if ko_cur:
        st.caption(f"🕒 **{'Coup d\'envoi détecté' if fr else 'Detected kickoff'} :** {ko_cur}")

    form_key = f"ana_form_{code_fd}_{eq1}_{eq2}"
    with st.form(form_key, clear_on_submit=False):
        k1, kn, k2 = st.columns(3)
        c1_b = k1.number_input("Cote 1" if fr else "Odds 1 (Home)", 1.01, 50.0, value=kc1, placeholder="2.10", step=0.05)
        cn_b = kn.number_input("Cote N" if fr else "Odds X (Draw)", 1.01, 50.0, value=kcn, placeholder="3.30", step=0.05)
        c2_b = k2.number_input("Cote 2" if fr else "Odds 2 (Away)", 1.01, 50.0, value=kc2, placeholder="3.40", step=0.05)
        dnb = st.toggle("🔄 Remboursé si Nul (DNB)" if fr else "🔄 Draw No Bet (DNB)", False)
        submitted = st.form_submit_button("🚀 Lancer l'analyse & détecter les Value Bets" if fr else "🚀 Run Analysis & Detect Value Bets", type="primary", use_container_width=True)

    return eq1, eq2, ko_cur, c1_b, cn_b, c2_b, dnb, submitted
  

import time
import streamlit as st
import pandas as pd
from database import load_db, save_db
from moteur import CHAMPIONNATS, fetch_matches, get_cap, get_v4_params
from ana_core import pick_opt, eval_match
from ana_cup import render_cup
from ana_view import render_ana_result
from ocr_cotes import scan_bookmaker_image, match_teams_in_league
from i18n import get_lang

def _dd_factor(u):
    dd_on = bool(st.session_state.get("anti_drawdown", u.get("anti_drawdown", False)))
    st_k = 0
    for p in reversed(u.get("paris") or []):
        if not isinstance(p, dict): continue
        s = str(p.get("Statut", ""))
        if "❌" in s or "Perdu" in s: st_k += 1
        elif "✅" in s or "Gagné" in s: break
    return (0.5 if (dd_on and st_k >= 3) else 1.0), st_k

def render_analyse(*args):
    fr = (get_lang() == "fr")
    db = load_db()
    user, is_pro_f, cap_arg = "", False, None
    if isinstance(db, dict):
        vu = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in vu: user = vu[v.strip().lower()]; break
    for a in args:
        if a is True or (isinstance(a, dict) and a.get("is_pro")): is_pro_f = True
        elif isinstance(a, (int, float)) and not isinstance(a, bool): cap_arg = float(a)
    u = db.get(user, {}) if user else {}
    cap, is_pro, essai = (cap_arg if cap_arg is not None else get_cap(u)), bool(is_pro_f or u.get("is_pro", False)), int(u.get("essai", 0))
    r_pct = float(st.session_state.get("risque_max", u.get("risque_max") or 5.0))
    dd_m, dd_s = _dd_factor(u)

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

    draft = st.session_state.pop("edit_draft", None)
    if isinstance(draft, dict):
        st.session_state.pop("last_ana", None)
        code_to_lig = {next(iter(v)): k for k, v in CHAMPIONNATS.items()}
        if draft.get("code") in code_to_lig: st.session_state["a_lig"] = code_to_lig[draft["code"]]
        if draft.get("eq1"): st.session_state["a_eq1"] = draft["eq1"]
        if draft.get("eq2"): st.session_state["a_eq2"] = draft["eq2"]
        st.session_state["_keep_kickoff"] = draft.get("kickoff", "")
        c3 = draft.get("c3") or [None, None, None]
        st.session_state["_keep_cotes"] = (c3[0], c3[1], c3[2])
        st.info(f"✏️ **Match rouvert : {draft.get('eq1', '')} vs {draft.get('eq2', '')}**" if fr else f"✏️ **Match reopened: {draft.get('eq1', '')} vs {draft.get('eq2', '')}**")

    st.subheader("⚽ Analyse Prédictive & Value Bets" if fr else "⚽ Predictive Analysis & Value Bets")
    if dd_m < 1.0:
        st.warning(f"🛡️ **Bouclier Anti-Drawdown ({dd_s} pertes)** : mises à **50 %**." if fr else f"🛡️ **Anti-Drawdown Shield ({dd_s} losses)**: stakes at **50%**.")

    with st.expander("📸 Remplissage express par capture bookmaker" if fr else "📸 Express fill via bookmaker screenshot", expanded=False):
        cap_img = st.file_uploader("Importer une capture d'écran" if fr else "Upload a screenshot", type=["png", "jpg", "jpeg", "webp"], key="ocr_img_up")
        if cap_img is not None and st.button("⚡ Extraire Ligue, Équipes & Cotes" if fr else "⚡ Extract League, Teams & Odds", type="primary", use_container_width=True):
            res_ocr = scan_bookmaker_image(cap_img.getvalue(), cap_img.type)
            if res_ocr.get("err"): st.error(res_ocr["err"])
            else:
                st.session_state.pop("last_ana", None)
                if res_ocr.get("ligue"): st.session_state["a_lig"] = res_ocr["ligue"]
                st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
                st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
                st.session_state["_keep_cotes"] = (res_ocr["c1"], res_ocr["cn"], res_ocr["c2"])
                st.rerun()

    if st.toggle("🏆 Mode Coupe (2 championnats / divisions)" if fr else "🏆 Cup Mode (2 leagues / divisions)", False, key="tgl_cup"):
        render_cup(db, user, u, cap, is_pro, essai, dd_m); return

    cdf = st.session_state.get("custom_df")
    c_lbl = "📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)"
    ligue = pick_opt("🏟️ Compétition" if fr else "🏟️ Competition", ([c_lbl] if isinstance(cdf, pd.DataFrame) and len(cdf) >= 10 else []) + list(CHAMPIONNATS.keys()), "a_lig")
    if ligue.startswith("📂"): df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), ""
    else:
        fd = CHAMPIONNATS.get(ligue)
        code_fd, v4c = next(iter(fd)), get_v4_params(db, fd)
        with st.spinner("Chargement..." if fr else "Loading..."): df, err = fetch_matches(fd)
        if df.empty: st.error(f"⚠️ Flux indisponible ({err})." if fr else f"⚠️ Feed unavailable ({err})."); return
        st.caption(f"✅ **{len(df)} matchs** • Calibration IA active" if fr else f"✅ **{len(df)} matches** • AI calibration active")

    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))

    ocr_t = st.session_state.pop("_ocr_teams", None)
    if isinstance(ocr_t, tuple) and len(ocr_t) >= 2:
        m1, m2 = match_teams_in_league(ocr_t[0], ocr_t[1], eqs)
        if m1: st.session_state["a_eq1"] = m1
        if m2: st.session_state["a_eq2"] = m2
        ko_txt = f" • 🕒 **{ocr_t[2]}**" if (len(ocr_t) >= 3 and ocr_t[2]) else ""
        st.success(f"📸 **Capture reconnue :** {m1 or ocr_t[0]} vs {m2 or ocr_t[1]}{ko_txt}" if fr else f"📸 **Screenshot recognized:** {m1 or ocr_t[0]} vs {m2 or ocr_t[1]}{ko_txt}")

    lv8, lv7, lv6 = ("🌌 V8 Oracle" if is_pro else "🔒 🌌 V8 Oracle (VIP)"), ("👑 V7 Apex" if is_pro else "🔒 👑 V7 Apex (VIP)"), ("⚛️ V6 Quant" if is_pro else "🔒 ⚛️ V6 Quant (VIP)")
    m4, m2 = ("🤖 V4 Méta-IA" if fr else "🤖 V4 Meta-AI"), ("⚡ V2 Classique" if fr else "⚡ V2 Classic")
    moteurs = [lv8, lv7, lv6, "🦖 V5 Darwin", m4, "🧬 V3 Dixon-Coles", m2]
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5 Darwin"), (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, m4)]
    if is_pro: cb.extend([(float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, lv6), (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, lv7), (float(v4c["oracle_roi"]) if v4c.get("oracle_roi") is not None else -999.0, lv8)])
    _, best_m = max(cb)
    if st.session_state.get("_ana_last_lig") != ligue or st.session_state.get("ana_moteur") not in moteurs: st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = ligue, best_m
    algo = st.selectbox(f"🧠 {'Moteur IA' if fr else 'AI Engine'} (🏆 Leader : {best_m})", moteurs, key="ana_moteur")

    c_eq1, c_eq2 = st.columns(2)
    with c_eq1: eq1 = pick_opt("🏠 Dom." if fr else "🏠 Home", eqs, "a_eq1", 0)
    with c_eq2: eq2 = pick_opt("✈️ Ext." if fr else "✈️ Away", eqs, "a_eq2", 1)
    if eq1 == eq2: st.warning("Choisis deux équipes différentes." if fr else "Select two different teams."); return

    kc1, kcn, kc2 = st.session_state.get("_keep_cotes", (None, None, None))
    ko_cur = str(st.session_state.get("_keep_kickoff", "") or "")
    if ko_cur: st.caption(f"🕒 **{'Coup d\'envoi détecté' if fr else 'Detected kickoff'} :** {ko_cur}")

    form_key = f"ana_form_{code_fd}_{eq1}_{eq2}"
    with st.form(form_key, clear_on_submit=False):
        k1, kn, k2 = st.columns(3)
        c1_b = k1.number_input("Cote 1" if fr else "Odds 1 (Home)", 1.01, 50.0, value=kc1, placeholder="2.10", step=0.05)
        cn_b = kn.number_input("Cote N" if fr else "Odds X (Draw)", 1.01, 50.0, value=kcn, placeholder="3.30", step=0.05)
        c2_b = k2.number_input("Cote 2" if fr else "Odds 2 (Away)", 1.01, 50.0, value=kc2, placeholder="3.40", step=0.05)
        dnb = st.toggle("🔄 Remboursé si Nul (DNB)" if fr else "🔄 Draw No Bet (DNB)", False)
        submitted = st.form_submit_button("🚀 Lancer l'analyse & détecter les Value Bets" if fr else "🚀 Run Analysis & Detect Value Bets", type="primary", use_container_width=True)

    if submitted:
        if not (c1_b and cn_b and c2_b): st.warning("⚠️ Saisis les 3 cotes avant de valider." if fr else "⚠️ Enter all 3 odds."); return
        st.session_state["_keep_cotes"] = (float(c1_b), float(cn_b), float(c2_b))
        if any(x in algo for x in ("V6", "V7", "V8")) and not is_pro: st.warning("🔒 Réservé aux VIP Pro !" if fr else "🔒 VIP Pro only!"); return
        if not is_pro and essai >= 10: st.error("🔒 10 analyses gratuites épuisées." if fr else "🔒 10 free analyses used up."); return
        if not is_pro and user: u["essai"] = essai + 1; db[user] = u; save_db(db)
        bar = st.progress(0.35, text=f"🧠 {'Exécution' if fr else 'Running'} {' '.join(algo.split()[:2])}...")
        time.sleep(0.10)
        t1, tn, t2, l1, l2, q_info = eval_match(algo, df, eq1, eq2, float(c1_b), float(cn_b), float(c2_b), dg, qc, ac, v4c)
        bar.empty()
        st.session_state["last_ana"] = {"eq1": eq1, "eq2": eq2, "code": code_fd, "kickoff": ko_cur, "moteur": " ".join(algo.split()[:2]), "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2, "c1": float(c1_b), "cn": float(cn_b), "c2": float(c2_b), "dnb": dnb, "q_info": q_info}

                   

import importlib, time, streamlit as st, pandas as pd
from database import load_db, save_db
from moteur import CHAMPIONNATS, fetch_matches, get_cap, get_v4_params
from ana_core import pick_opt, eval_match
from ana_cup import render_cup
import ana_blocks, ana_view
from ana_ui import inject_analyse_css
from ana_algo_picker import select_analysis_algo
from ocr_cotes import match_teams_in_league, scan_bookmaker_image, render_ocr_box
from i18n import get_lang

def _dd_factor(u):
    dd_on, st_k = bool(st.session_state.get("anti_drawdown", u.get("anti_drawdown", False))), 0
    for p in reversed(u.get("paris") or []):
        if isinstance(p, dict):
            s = str(p.get("Statut", ""))
            if "❌" in s or "Perdu" in s: st_k += 1
            elif "✅" in s or "Gagné" in s: break
    return (0.5 if (dd_on and st_k >= 3) else 1.0), st_k

def render_analyse(*args):
    importlib.reload(ana_blocks)
    importlib.reload(ana_view)
    fr, db = (get_lang() == "fr"), load_db()
    user, is_pro_f, cap_arg = "", False, None
    if len(args) >= 2 and isinstance(args[1], str) and args[1].strip():
        user = args[1].strip()
    if isinstance(db, dict):
        vu = {k.lower(): k for k in db if k != "_v4_meta"}
        if user and user.lower() in vu:
            user = vu[user.lower()]
        elif not user:
            for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
                if isinstance(v, str) and v.strip().lower() in vu:
                    user = vu[v.strip().lower()]
                    break
    for a in args:
        if a is True or (isinstance(a, dict) and (a.get("is_pro") or a.get("vip"))): is_pro_f = True
        elif isinstance(a, (int, float)) and not isinstance(a, bool): cap_arg = float(a)
    u = db.get(user, {}) if user else {}
    ss_pro = bool(st.session_state.get("is_pro") or st.session_state.get("is_vip") or st.session_state.get("vip"))
    u_pro = bool(u.get("is_pro") or u.get("vip") or str(u.get("plan") or "").upper() in ("PRO", "VIP", "ORACLE+"))
    is_pro = bool(is_pro_f or ss_pro or u_pro or user.lower() == "frexitony")
    cap, essai = (cap_arg if cap_arg is not None else get_cap(u)), int(u.get("essai", 0))
    r_pct, (dd_m, dd_s) = float(st.session_state.get("risque_max", u.get("risque_max") or 5.0)), _dd_factor(u)
    inject_analyse_css()

    flash = st.session_state.pop("flash_msg", None)
    if flash:
        st.toast(flash, icon="✅")
        st.success(flash)

    draft = st.session_state.pop("edit_draft", None)
    if isinstance(draft, dict):
        st.session_state.pop("last_ana", None)
        d_code = str(draft.get("code") or "").strip().upper()
        is_cup_draft = bool(draft.get("is_cup") or d_code == "CUP" or "CUP" in d_code)
        st.session_state["tgl_cup"] = is_cup_draft
        c2l = {next(iter(v)): k for k, v in CHAMPIONNATS.items()}
        if not is_cup_draft and draft.get("code") in c2l:
            st.session_state["a_lig"] = c2l[draft["code"]]
        if draft.get("eq1"): st.session_state["a_eq1"] = draft["eq1"]
        if draft.get("eq2"): st.session_state["a_eq2"] = draft["eq2"]
        ko_d = str(draft.get("kickoff") or "").strip()
        st.session_state["_keep_kickoff"] = ko_d
        st.session_state["ana_ko_in"] = ko_d
        c3 = draft.get("c3") or [None, None, None]
        st.session_state["_keep_cotes"] = (c3[0], c3[1], c3[2])
        st.session_state["_reopen_draft"] = draft
        st.info(f"✏️ **Match rouvert : {draft.get('eq1', '')} vs {draft.get('eq2', '')}**")

    st.subheader("⚽ Analyse Prédictive & Cotes Avantageuses" if fr else "⚽ Predictive Analysis & Value Bets")
    if dd_m < 1.0:
        st.warning(f"🛡️ **Bouclier Anti-Série Noire ({dd_s} pertes)** : mises à **50 %**." if fr else f"🛡️ **Anti-Drawdown Shield ({dd_s} losses)**: stakes set to **50%**.")
    render_ocr_box(fr)

    st.session_state.setdefault("tgl_cup", False)
    if st.toggle("🏆 Mode Coupe (2 championnats / divisions)" if fr else "🏆 Cup Mode", key="tgl_cup"):
        render_cup(db, user, u, cap, is_pro, essai, dd_m); return

    cdf, c_lbl = st.session_state.get("custom_df"), ("📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)")
    ligue = pick_opt("🏟️ Compétition" if fr else "🏟️ Competition", ([c_lbl] if isinstance(cdf, pd.DataFrame) and len(cdf) >= 10 else []) + list(CHAMPIONNATS.keys()), "a_lig")
    if ligue.startswith("📂"): df, v4c, code_fd = cdf.copy(), get_v4_params(db, "CUSTOM_CSV"), ""
    else:
        fd = CHAMPIONNATS.get(ligue); code_fd, v4c = next(iter(fd)), get_v4_params(db, fd)
        with st.spinner("Chargement..." if fr else "Loading..."): df, err = fetch_matches(fd)
        if df.empty: st.error(f"⚠️ Flux indisponible ({err})." if fr else f"⚠️ Feed unavailable ({err})."); return
        st.caption(f"✅ **{len(df)} matchs** • Calibration IA active" if fr else f"✅ **{len(df)} matches** • AI calibration active")

    custom_algos = dict(u.get("custom_algos") or {})
    if isinstance(st.session_state.get("_local_custom_algos"), dict):
        custom_algos.update(st.session_state["_local_custom_algos"])

    v4c = dict(v4c)
    v4c["_user_custom_algos"] = custom_algos
    if isinstance(db, dict) and isinstance(db.get("_v4_meta"), dict): v4c["_v9_migrants"] = db["_v4_meta"].get("_v9_migrants", [])
    dg, qc, ac, eqs = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params"), sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))

    ocr_t = st.session_state.pop("_ocr_teams", None)
    if isinstance(ocr_t, tuple) and len(ocr_t) >= 2:
        ko_ocr = str(ocr_t[2] if len(ocr_t) >= 3 else st.session_state.get("_keep_kickoff", "") or "").strip()
        if ko_ocr:
            st.session_state["_keep_kickoff"] = ko_ocr
            st.session_state["ana_ko_in"] = ko_ocr
        m1, m2 = match_teams_in_league(ocr_t[0], ocr_t[1], eqs)
        missing = ([ocr_t[0]] if not m1 else []) + ([ocr_t[1]] if not m2 else [])
        if missing:
            st.error(f"⚠️ **Équipe introuvable dans {ligue} :** {', '.join(missing)}." if fr else f"⚠️ **Team not found in {ligue}:** {', '.join(missing)}.")
        else:
            st.session_state["a_eq1"], st.session_state["a_eq2"] = m1, m2
            st.success(f"📸 **Capture reconnue :** {m1} vs {m2}" + (f" • 🕒 **{ko_ocr}**" if ko_ocr else ""))

    algo = select_analysis_algo(ligue, v4c, custom_algos, is_pro, fr)
    st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = ligue, algo
    st.caption(f"🎯 **{'Modèle sélectionné' if fr else 'Selected model'} :** `{algo}`")

    c_eq1, c_eq2 = st.columns(2)
    with c_eq1: eq1 = pick_opt("🏠 Dom." if fr else "🏠 Home", eqs, "a_eq1", 0)
    with c_eq2: eq2 = pick_opt("✈️ Ext." if fr else "✈️ Away", eqs, "a_eq2", 1)
    if eq1 == eq2: st.warning("Choisis deux équipes différentes." if fr else "Please pick two different teams."); return

    kc1, kcn, kc2 = st.session_state.get("_keep_cotes", (None, None, None))
    if "ana_ko_in" not in st.session_state:
        st.session_state["ana_ko_in"] = str(st.session_state.get("_keep_kickoff", "") or "")

    with st.form(f"ana_form_{code_fd}_{eq1}_{eq2}", clear_on_submit=False):
        st.info(f"🧠 **{'Moteur actif' if fr else 'Active engine'} :** `{algo}`")
        k1, kn, k2 = st.columns(3)
        c1_b, cn_b, c2_b = k1.number_input("Cote 1" if fr else "Odds 1", 1.01, 50.0, value=kc1, placeholder="2.10", step=0.05), kn.number_input("Cote N" if fr else "Odds X", 1.01, 50.0, value=kcn, placeholder="3.30", step=0.05), k2.number_input("Cote 2" if fr else "Odds 2", 1.01, 50.0, value=kc2, placeholder="3.40", step=0.05)
        ko_in = st.text_input("🕒 Coup d'envoi" if fr else "🕒 Kickoff", key="ana_ko_in", placeholder="09/12 21:00")
        dnb = st.toggle("🔄 Remboursé si Nul" if fr else "🔄 Draw No Bet (DNB)", False)
        submitted = st.form_submit_button(f"🚀 {'Analyser avec' if fr else 'Analyze with'} {algo}", type="primary", use_container_width=True)

    if submitted:
        if not (c1_b and cn_b and c2_b): st.warning("⚠️ Saisis les 3 cotes avant de valider." if fr else "⚠️ Enter all 3 odds before submitting."); return
        ko_final = str(ko_in or st.session_state.get("_keep_kickoff") or "").strip()
        st.session_state["_keep_kickoff"] = ko_final
        st.session_state["_keep_cotes"] = (float(c1_b), float(cn_b), float(c2_b))
        if not is_pro and essai >= 10: st.error("🔒 10 analyses gratuites épuisées." if fr else "🔒 10 free analyses used."); return
        if not is_pro and user: u["essai"] = essai + 1; db[user] = u; save_db(db)
        bar = st.progress(0.35, text=f"🧠 Exécution {algo}...")
        time.sleep(0.10)
        t1, tn, t2, l1, l2, q_info = eval_match(algo, df, eq1, eq2, float(c1_b), float(cn_b), float(c2_b), dg, qc, ac, v4c)
        bar.empty()
        st.session_state["last_ana"] = {"eq1": eq1, "eq2": eq2, "code": code_fd, "kickoff": ko_final, "moteur": algo, "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2, "c1": float(c1_b), "cn": float(cn_b), "c2": float(c2_b), "dnb": dnb, "q_info": q_info}

    res = st.session_state.get("last_ana")
    if isinstance(res, dict) and res.get("eq1") == eq1 and res.get("eq2") == eq2:
        ana_view.render_ana_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, code_fd, res)
        flash_after = st.session_state.pop("flash_msg", None)
        if flash_after:
            st.toast(flash_after, icon="✅")
            st.success(flash_after)

def selftest(db: dict, user: str, fr: bool): return ("⚽ SelfTest Analyse & Manuel", len(CHAMPIONNATS) >= 30 and callable(scan_bookmaker_image), f"{len(CHAMPIONNATS)} ligues")

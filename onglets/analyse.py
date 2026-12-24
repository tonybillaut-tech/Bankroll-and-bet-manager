import importlib, time, streamlit as st
from database import load_db, save_db
from moteur import CHAMPIONNATS, get_cap
from ana_core import pick_opt, eval_match
from ana_cup import render_cup
import ana_blocks, ana_view
from ana_sdb import load_league_and_bot_ui, try_sportsdb_fallback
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

def _resolve_user(db, args):
    user, is_pro_f, cap_arg = "", False, None
    if len(args) >= 2 and isinstance(args[1], str) and args[1].strip(): user = args[1].strip()
    if isinstance(db, dict):
        vu = {k.lower(): k for k in db if k != "_v4_meta"}
        if user and user.lower() in vu: user = vu[user.lower()]
        elif not user:
            for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
                if isinstance(v, str) and v.strip().lower() in vu: user = vu[v.strip().lower()]; break
    for a in args:
        if a is True or (isinstance(a, dict) and (a.get("is_pro") or a.get("vip"))): is_pro_f = True
        elif isinstance(a, (int, float)) and not isinstance(a, bool): cap_arg = float(a)
    u = db.get(user, {}) if user else {}
    u_pro = bool(u.get("is_pro") or u.get("vip") or str(u.get("plan") or "").upper() in ("PRO", "VIP", "ORACLE+"))
    is_pro = bool(is_pro_f or st.session_state.get("is_pro") or st.session_state.get("is_vip") or u_pro or user.lower() == "frexitony")
    return user, u, is_pro, (cap_arg if cap_arg is not None else get_cap(u)), int(u.get("essai", 0))

def render_analyse(*args):
    importlib.reload(ana_blocks); importlib.reload(ana_view)
    fr, db = (get_lang() == "fr"), load_db()
    user, u, is_pro, cap, essai = _resolve_user(db, args)
    r_pct, (dd_m, dd_s) = float(st.session_state.get("risque_max", u.get("risque_max") or 5.0)), _dd_factor(u)
    inject_analyse_css()
    if (flash := st.session_state.pop("flash_msg", None)): st.toast(flash, icon="✅"); st.success(flash)

    if isinstance((draft := st.session_state.pop("edit_draft", None)), dict):
        st.session_state.pop("last_ana", None)
        is_cup = bool(draft.get("is_cup") or "CUP" in str(draft.get("code") or "").upper())
        st.session_state["tgl_cup"] = is_cup
        c2l = {next(iter(v)): k for k, v in CHAMPIONNATS.items()}
        if not is_cup and draft.get("code") in c2l: st.session_state["a_lig"] = c2l[draft["code"]]
        if draft.get("eq1"): st.session_state["a_eq1"] = draft["eq1"]
        if draft.get("eq2"): st.session_state["a_eq2"] = draft["eq2"]
        ko_d = str(draft.get("kickoff") or "").strip()
        st.session_state["_keep_kickoff"] = st.session_state["ana_ko_in"] = ko_d
        c3 = draft.get("c3") or [None, None, None]
        st.session_state["_keep_cotes"], st.session_state["_reopen_draft"] = (c3[0], c3[1], c3[2]), draft

    st.subheader("⚽ Analyse Prédictive & Cotes Avantageuses" if fr else "⚽ Predictive Analysis & Value Bets")
    if dd_m < 1.0: st.warning(f"🛡️ **Bouclier Anti-Série Noire ({dd_s} pertes)** : mises à **50 %**." if fr else f"🛡️ **Anti-Drawdown Shield ({dd_s} losses)**: stakes set to **50%**.")
    render_ocr_box(fr)
    st.session_state.setdefault("tgl_cup", False)
    if st.toggle("🏆 Mode Coupe (2 championnats / divisions)" if fr else "🏆 Cup Mode", key="tgl_cup"):
        render_cup(db, user, u, cap, is_pro, essai, dd_m); return

    ligue, df, v4c, code_fd, c_lbl = load_league_and_bot_ui(db, fr)
    if df.empty: return
    custom_algos = {**(u.get("custom_algos") or {}), **(st.session_state.get("_local_custom_algos") or {})}
    v4c = {**v4c, "_user_custom_algos": custom_algos, "_v9_migrants": (db.get("_v4_meta") or {}).get("_v9_migrants", [])}
    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))

    if isinstance((ocr_t := st.session_state.pop("_ocr_teams", None)), tuple) and len(ocr_t) >= 2:
        ko_ocr = str(ocr_t[2] if len(ocr_t) >= 3 else st.session_state.get("_keep_kickoff", "") or "").strip()
        is_ext_sdb = bool(ocr_t[3]) if len(ocr_t) >= 4 else False
        if ko_ocr: st.session_state["_keep_kickoff"] = st.session_state["ana_ko_in"] = ko_ocr
        m1, m2 = match_teams_in_league(ocr_t[0], ocr_t[1], eqs)
        if is_ext_sdb or not m1 or not m2:
            ocr_hint = str((st.session_state.get("_ocr_msg") or ("", ""))[1]).split(":")[0].replace("🌐", "").strip()
            ok_fb = try_sportsdb_fallback(ocr_t[0], ocr_t[1], c_lbl, league_hint=ocr_hint)
            if not ok_fb:
                try:
                    import csv_builder_bot
                    csv_builder_bot._build_cached.clear()
                    csv_builder_bot._fetch_apifootball_rows.clear()
                    ok_fb = try_sportsdb_fallback(ocr_t[0], ocr_t[1], c_lbl, league_hint=ocr_hint)
                except Exception:
                    pass
            if ok_fb:
                st.session_state["flash_msg"] = f"🌐 Historique récupéré ({ocr_hint}) : {ocr_t[0]} vs {ocr_t[1]}"; st.rerun()
            diag = st.session_state.get("_sdb_last_diag", "")
            st.error(f"⚠️ **Fichier CSV introuvable** ({diag})." if fr else f"⚠️ **CSV file not found** ({diag}).")
        else:
            st.session_state["a_eq1"], st.session_state["a_eq2"] = m1, m2
            st.success(f"📸 **Capture reconnue :** {m1} vs {m2}")

    algo = select_analysis_algo(ligue, v4c, custom_algos, is_pro, fr)
    st.session_state["_ana_last_lig"], st.session_state["ana_moteur"] = ligue, algo
    c_eq1, c_eq2 = st.columns(2)
    eq1 = pick_opt("🏠 Dom." if fr else "🏠 Home", eqs, "a_eq1", 0)
    eq2 = pick_opt("✈️ Ext." if fr else "✈️ Away", eqs, "a_eq2", 1)
    if eq1 == eq2: st.warning("Choisis deux équipes différentes." if fr else "Please pick two different teams."); return

    kc1, kcn, kc2 = st.session_state.get("_keep_cotes", (None, None, None))
    st.session_state.setdefault("ana_ko_in", str(st.session_state.get("_keep_kickoff", "") or ""))
    with st.form(f"ana_form_{code_fd}_{eq1}_{eq2}", clear_on_submit=False):
        k1, kn, k2 = st.columns(3)
        c1_b, cn_b, c2_b = k1.number_input("Cote 1", 1.01, 50.0, value=kc1, placeholder="2.10", step=0.05), kn.number_input("Cote N", 1.01, 50.0, value=kcn, placeholder="3.30", step=0.05), k2.number_input("Cote 2", 1.01, 50.0, value=kc2, placeholder="3.40", step=0.05)
        ko_in = st.text_input("🕒 Coup d'envoi" if fr else "🕒 Kickoff", key="ana_ko_in", placeholder="09/12 21:00")
        dnb = st.toggle("🔄 Remboursé si Nul" if fr else "🔄 Draw No Bet (DNB)", False)
        submitted = st.form_submit_button(f"🚀 {'Analyser avec' if fr else 'Analyze with'} {algo}", type="primary", use_container_width=True)

    if submitted:
        if not (c1_b and cn_b and c2_b): st.warning("⚠️ Saisis les 3 cotes avant de valider."); return
        ko_final = str(ko_in or st.session_state.get("_keep_kickoff") or "").strip()
        st.session_state["_keep_kickoff"], st.session_state["_keep_cotes"] = ko_final, (float(c1_b), float(cn_b), float(c2_b))
        if not is_pro and essai >= 10: st.error("🔒 10 analyses gratuites épuisées."); return
        if not is_pro and user: u["essai"] = essai + 1; db[user] = u; save_db(db)
        t1, tn, t2, l1, l2, q_info = eval_match(algo, df, eq1, eq2, float(c1_b), float(cn_b), float(c2_b), v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params"), v4c)
        st.session_state["last_ana"] = {"eq1": eq1, "eq2": eq2, "code": code_fd, "kickoff": ko_final, "moteur": algo, "t1": t1, "tn": tn, "t2": t2, "l1": l1, "l2": l2, "c1": float(c1_b), "cn": float(cn_b), "c2": float(c2_b), "dnb": dnb, "q_info": q_info}

    if isinstance((res := st.session_state.get("last_ana")), dict) and res.get("eq1") == eq1 and res.get("eq2") == eq2:
        ana_view.render_ana_result(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, code_fd, res)

def selftest(db: dict, user: str, fr: bool): return ("⚽ SelfTest Analyse & Manuel", len(CHAMPIONNATS) >= 30 and callable(scan_bookmaker_image), f"{len(CHAMPIONNATS)} ligues")

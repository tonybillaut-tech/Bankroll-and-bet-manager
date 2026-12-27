import importlib, streamlit as st
from database import load_db
from moteur import CHAMPIONNATS, get_cap
from ana_cup import render_cup
import ana_blocks, ana_view
from ana_draft import restore_ana_draft_if_needed, save_ana_draft, clear_ana_draft
from ana_sdb import load_league_and_bot_ui, try_sportsdb_fallback
from ana_ui import inject_analyse_css, format_match_summary
from ana_wizard import render_ana_step1_match, render_ana_step2_odds, render_ana_step3_verdict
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

def _reset_to_step1(db=None, user="", u=None):
    for k in ("last_ana", "_keep_cotes", "_keep_kickoff", "_ocr_msg"):
        st.session_state.pop(k, None)
    st.session_state["ana_step"] = 1
    if db and user:
        clear_ana_draft(db, user, u or {})

def render_analyse(*args):
    importlib.reload(ana_blocks); importlib.reload(ana_view)
    fr, db = (get_lang() == "fr"), load_db()
    user, u, is_pro, cap, essai = _resolve_user(db, args)
    restore_ana_draft_if_needed(db, user, u)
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
        st.session_state["ana_step"] = 2

    st.subheader("⚽ Analyse Prédictive" if fr else "⚽ Predictive Analysis")
    if dd_m < 1.0: st.warning(f"🛡️ **Bouclier Anti-Série Noire ({dd_s} pertes)** : mises à **50 %**." if fr else f"🛡️ **Anti-Drawdown Shield ({dd_s} losses)**: stakes set to **50%**.")

    step = int(st.session_state.get("ana_step", 1))
    if step == 1:
        render_ocr_box(fr)
        st.session_state.setdefault("tgl_cup", False)
        if st.toggle("🏆 Mode Coupe (2 championnats / divisions)" if fr else "🏆 Cup Mode", key="tgl_cup"):
            render_cup(db, user, u, cap, is_pro, essai, dd_m); return
        ligue, df, v4c, code_fd, c_lbl = load_league_and_bot_ui(db, fr)
    else:
        c_back, c_new, c_prog = st.columns([1, 1.3, 2.2], vertical_alignment="center")
        if c_back.button("← Retour" if fr else "← Back", key="ana_wiz_back", use_container_width=True):
            st.session_state["ana_step"] = step - 1
            save_ana_draft(db, user, u)
            st.rerun()
        if c_new.button("🔄 Nouvelle analyse" if fr else "🔄 New analysis", key="ana_wiz_reset", use_container_width=True):
            _reset_to_step1(db, user, u)
            st.rerun()
        c_prog.progress(step / 3.0, text=f"{'Étape' if fr else 'Step'} **{step}/3**")
        ligue, df, v4c, code_fd, c_lbl = load_league_and_bot_ui(db, fr)

    if df.empty: return
    custom_algos = {**(u.get("custom_algos") or {}), **(st.session_state.get("_local_custom_algos") or {})}
    v4c = {**v4c, "_user_custom_algos": custom_algos, "_v9_migrants": (db.get("_v4_meta") or {}).get("_v9_migrants", [])}
    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))

    if isinstance((ocr_t := st.session_state.pop("_ocr_teams", None)), tuple) and len(ocr_t) >= 2:
        ko_ocr = str(ocr_t[2] if len(ocr_t) >= 3 else st.session_state.get("_keep_kickoff", "") or "").strip()
        is_ext_sdb = bool(ocr_t[3]) if len(ocr_t) >= 4 else False
        if ko_ocr: st.session_state["_keep_kickoff"] = st.session_state["ana_ko_in"] = ko_ocr
        c_ocr = st.session_state.get("_keep_cotes")
        m1, m2 = match_teams_in_league(ocr_t[0], ocr_t[1], eqs)
        if is_ext_sdb or not m1 or not m2:
            ocr_hint = str((st.session_state.get("_ocr_msg") or ("", ""))[1]).split(":")[0].replace("🌐", "").strip()
            ok_fb = try_sportsdb_fallback(ocr_t[0], ocr_t[1], c_lbl, league_hint=ocr_hint)
            if not ok_fb:
                try:
                    import sportsdb_bot
                    sportsdb_bot.auto_fetch_sportsdb_df.clear()
                    ok_fb = try_sportsdb_fallback(ocr_t[0], ocr_t[1], c_lbl, league_hint=ocr_hint)
                except Exception:
                    pass
            if ok_fb:
                st.session_state["ana_step"] = 2
                save_ana_draft(db, user, u)
                st.session_state["flash_msg"] = f"🌐 {format_match_summary(ocr_hint, ocr_t[0], ocr_t[1], cotes=c_ocr, kickoff=ko_ocr)}"; st.rerun()
            st.error(f"⚠️ **Fichier CSV introuvable** ({st.session_state.get('_sdb_last_diag', '')})." if fr else f"⚠️ **CSV file not found** ({st.session_state.get('_sdb_last_diag', '')}).")
        else:
            st.session_state["a_eq1"], st.session_state["a_eq2"], st.session_state["ana_step"] = m1, m2, 2
            save_ana_draft(db, user, u)
            st.session_state["flash_msg"] = f"📸 {format_match_summary(ligue, m1, m2, cotes=c_ocr, kickoff=ko_ocr)}"; st.rerun()

    eq1 = st.session_state.get("a_eq1") or eqs[0]
    eq2 = st.session_state.get("a_eq2") or (eqs[1] if len(eqs) > 1 else eqs[0])

    if step == 1:
        render_ana_step1_match(eqs, fr)
    elif step == 2:
        render_ana_step2_odds(db, user, u, is_pro, essai, df, v4c, code_fd, ligue, eq1, eq2, custom_algos, fr)
    elif step == 3:
        res = st.session_state.get("last_ana")
        if isinstance(res, dict):
            res.setdefault("ligue", ligue)
            render_ana_step3_verdict(db, user, u, cap, is_pro, r_pct, dd_m, df, v4c, code_fd, res, fr)
        else:
            _reset_to_step1(db, user, u)
            st.rerun()

    save_ana_draft(db, user, u)

def selftest(db: dict, user: str, fr: bool): return ("⚽ SelfTest Analyse & Manuel", len(CHAMPIONNATS) >= 30 and callable(scan_bookmaker_image), f"{len(CHAMPIONNATS)} ligues")

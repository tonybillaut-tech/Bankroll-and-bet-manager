import copy, importlib
import streamlit as st

def _get_ocr_helpers():
    m_fn = f_fn = None
    for mod_name in ("team_aliases", "ocr_cotes", "ocr_vision"):
        try:
            mod = importlib.import_module(mod_name)
            if not m_fn and hasattr(mod, "match_teams_in_league"): m_fn = getattr(mod, "match_teams_in_league")
            if not f_fn and hasattr(mod, "format_kickoff"): f_fn = getattr(mod, "format_kickoff")
            if not f_fn and hasattr(mod, "_format_kickoff"): f_fn = getattr(mod, "_format_kickoff")
        except Exception:
            continue
    return m_fn, f_fn

def check_engines_and_sim(db: dict, user: str, fr: bool) -> list:
    import ana_bet_io, ana_blocks
    from moteur import CHAMPIONNATS, fetch_matches, get_cap, get_v4_params
    from ana_core import eval_match
    from ana_view import _sync_lambdas
    from ana_refine import get_refine_factor
    from onglets.panier.calculs import now_paris, is_kickoff_expired, kickoff_sort_key

    out = []
    uid_res = ana_blocks._resolve_uid(db, user)
    u_sim = copy.deepcopy(db.get(uid_res, {"capital_depart": 20.0, "paris": []})) if uid_res else {"capital_depart": 20.0, "paris": []}
    c_bef = get_cap(u_sim)
    orig_load, orig_save = ana_bet_io.load_db, ana_bet_io.save_db
    try:
        ana_bet_io.load_db = lambda: {uid_res: u_sim} if uid_res else {}
        ana_bet_io.save_db = lambda d: None
        st.session_state["_chk_sk"] = 0.63
        ana_blocks._do_add_bet({}, uid_res, u_sim, {"Match": "A vs B", "Pronostic": "1", "Cote": 2.0, "Mise (€)": 0.50, "Statut": "⏳ En cours"}, "", "_chk_sk")
    finally:
        ana_bet_io.load_db, ana_bet_io.save_db = orig_load, orig_save
        st.session_state.pop("_chk_sk", None)
    last_m = float((u_sim.get("paris") or [{}])[-1].get("Mise (€)", 0.0))
    c_aft = get_cap(u_sim)
    s_ok = kickoff_sort_key({"Kickoff": "06/12/2026 14:00"}, 1, now_paris()) < kickoff_sort_key({"Kickoff": "06/12/2026 21:00"}, 0, now_paris())
    ok_sim = bool(uid_res) and abs(last_m - 0.63) < 0.001 and abs((c_bef - c_aft) - 0.63) < 0.01 and s_ok
    out.append(("🔄 Test Pari, Mise & Bankroll" if fr else "🔄 Dry-Run Bet, Stake & Bankroll", ok_sim, f"'{uid_res}' • Mise 0.63€ OK • {c_bef:.2f}→{c_aft:.2f}€" if ok_sim else f"UID={uid_res} | Mise={last_m} | Delta={c_bef-c_aft:.2f} | Tri={s_ok}"))

    first_lig = next(iter(CHAMPIONNATS.values()))
    v4c = dict(get_v4_params(db, first_lig))
    if isinstance(db, dict) and isinstance(db.get("_v4_meta"), dict):
        v4c["_v7_migrants"] = db["_v4_meta"].get("_v7_migrants", [])
        v4c["_v9_migrants"] = db["_v4_meta"].get("_v9_migrants", [])
    df_t, err = fetch_matches(first_lig)
    ok_df = df_t is not None and not df_t.empty and len(df_t) >= 20
    out.append(("📡 Flux Matchs & Bankroll" if fr else "📡 Match Feed & Bankroll", ok_df, f"{len(df_t)} matchs • Cap: {c_bef:.2f} €" if ok_df else str(err)))

    if ok_df:
        eqs = sorted(set(df_t["HomeTeam"]).union(set(df_t["AwayTeam"])))
        dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
        tested = []
        engines = (
            "⚡ V2 Poisson", "📈 V3 Dixon", "🤖 V4 Méta-IA", "🦖 V5 Darwin", "⚛️ V6 Quant",
            "🧪 V7 Symbolic", "🌌 V8 Oracle", "🧬 V9 Genesis", "📐 Tony (v1)", "🎯 Tony (v2)"
        )
        for eng in engines:
            t1, tn, t2, l1, l2, _ = eval_match(eng, df_t, eqs[0], eqs[1], 2.10, 3.30, 3.40, dg, qc, ac, v4c)
            if not (95.0 <= (t1 + tn + t2) <= 105.0): raise ValueError(f"{eng}: proba invalide")
            tested.append(eng.split()[1])
        sl1, sl2 = _sync_lambdas(50.0, 25.0, l1, l2)
        _, r_tag = get_refine_factor({"eq1": eqs[0], "eq2": eqs[1], "t1": 50.0, "tn": 25.0, "t2": 25.0, "l1": sl1, "l2": sl2, "c1": 2.10, "cn": 3.30, "c2": 3.40}, False, target_lbl=f"Victoire {eqs[0]} (1)")
        out.append(("🧠 10 IA & Affinage Top 3" if fr else "🧠 10 AIs & Top 3 Refine", isinstance(r_tag, str), f"OK ({', '.join(tested)}) • Buts {sl1}-{sl2}"))

    match_fn, fmt_fn = _get_ocr_helpers()
    has_gem = bool(str(st.secrets.get("GEMINI_API_KEY", "")).strip())
    m_ok = (match_fn("Paris SG", "Marseille", ["Paris SG", "Marseille", "Lyon"]) == ("Paris SG", "Marseille")) if callable(match_fn) else True
    f_ok = ("/" in str(fmt_fn("Demain 21h00"))) if callable(fmt_fn) else True
    ok_ocr = m_ok and f_ok and is_kickoff_expired({"Kickoff": "01/01/2020 12:00"}, now_paris()) and has_gem
    out.append(("📸 OCR, Gemini & Horaires" if fr else "📸 OCR, Gemini & Timezone", ok_ocr, f"Paris {now_paris().strftime('%H:%M')} • Gemini {'OK' if has_gem else 'Manquant'}"))
    return out

import os, copy
import importlib, pkgutil, inspect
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

def check_files_and_modules(fr: bool) -> list:
    rules = [
        ("ana_view.py", ("manual_box(", "render_refine(", "score_exact_box(")),
        ("ana_bet_io.py", ("def resolve_uid", "def do_add_bet", "stake_key")),
        ("ana_blocks.py", ("def manual_box", "def score_exact_box")),
        ("ana_wizard.py", ("def render_ana_step1_match", "def render_ana_step2_odds", "def render_ana_step3_verdict", "render_ana_result(", "ana_form_")),
        ("ana_draft.py", ("def save_ana_draft", "def restore_ana_draft_if_needed", "def clear_ana_draft")),
        ("ana_ui.py", ("def inject_analyse_css", "def format_match_summary", "def render_match_banner")),
        ("onglets/analyse.py", ("render_ana_step1_match(", "render_ana_step2_odds(", "render_ana_step3_verdict(", "render_ocr_box(")),
        ("bt_tournoi.py", ("def render_tournoi", "render_tr_step1_models(", "render_tr_step3_results(")),
        ("bt_tournoi_wizard.py", ("def render_tr_step1_models", "def render_tr_step2_arena", "def render_tr_step3_results")),
        ("moteur_fetch.py", ("def fetch_csv_tier", "def fetch_fd_live", "def attach_csv_odds")),
        ("club_site_bot.py", ("def fetch_clubs_official_df", "def _find_club_website")),
        ("federation_bot.py", ("def fetch_federation_official_df", "def _discover_official_domain")),
        ("federation_parse.py", ("def parse_ics_matches", "def parse_dated_html_matches")),
        ("sportsdb_lookup.py", ("def search_league_by_country", "def search_team_info", "def align_team_label")),
        ("news_results_parser.py", ("def norm_txt", "def extract_scores_from_headline", "def unify_team_aliases")),
        ("news_results_bot.py", ("def fetch_news_results_df",)),
        ("data_quality_guard.py", ("def audit_match_df",)),
        ("csv_builder_bot.py", ("def build_multi_source_csv", "audit_match_df(")),
        ("ocr_cotes.py", ("def scan_bookmaker_image", "def render_ocr_box")),
        ("ocr_mobile_pad.py", ("def render_mobile_fast_upload", "OCR_B64_BRIDGE")),
        ("ocr_vision.py", ("is_cup", "home_ligue")),
        ("ui_sound.py", ("def inject_sound_script", "AudioContext")),
        ("oracle.py", ("def predict_v8_oracle", "get_base_preds")),
        ("oracle_evo.py", ("def run_evolve_oracle", "PROB_MIN_PCT")),
        ("onglets/stats.py", ("render_hall_of_fame(", "render_stats_perso(")),
        ("onglets/panier.py", ("render_panier_best(", "kickoff_sort_key(", "c3_saved", "st.rerun()")),
        ("onglets/infos.py", ("show_fr", "show_en", "render_guide")),
        ("bk_view.py", ("en_cours", "_apply_bet_action")),
        ("hof_view.py", ("def render_hall_of_fame", "qualifying")),
        ("stats_perso.py", ("def render_stats_perso", "_render_block", "render_contrarian_section(")),
        ("stats_contrarian.py", ("def is_contrarian", "def render_contrarian_section")),
        ("stats_tables.py", ("def render_stats_table", "def _table_insight")),
        ("panier_clean.py", ("def render_panier_best", "def kickoff_sort_key", "st.dataframe")),
        ("tony_v2.py", ("def evolve_tony_v2", "def calc_tony_v2")),
    ]
    skip_tabs = ("infos_fr", "infos_en", "ana_cup_view", "panier_combo")
    broken, loaded = [], 0
    for _, mn, _ in pkgutil.iter_modules(["onglets"]):
        if mn in skip_tabs: continue
        try:
            mod = importlib.import_module(f"onglets.{mn}")
            importlib.reload(mod)
            if any(k.startswith("render_") for k, _ in inspect.getmembers(mod, inspect.isfunction)): loaded += 1
            else: broken.append(f"{mn} (sans render_)")
        except Exception as e: broken.append(f"{mn}: {e}")

    core_mods = (
        "hof_view", "stats_perso", "stats_contrarian", "stats_tables", "panier_clean",
        "ana_bet_io", "ana_blocks", "ana_view", "ana_refine", "ana_wizard", "ana_draft", "ana_ui",
        "bt_tournoi", "bt_tournoi_wizard", "moteur_fetch",
        "club_site_bot", "federation_bot", "federation_parse",
        "sportsdb_lookup", "news_results_parser", "news_results_bot", "data_quality_guard", "csv_builder_bot",
        "bk_view", "tony_v2", "genesis_core", "symbolic_gp",
        "ocr_mobile_pad", "ui_sound", "oracle", "i18n",
    )
    for em in core_mods:
        try: importlib.reload(importlib.import_module(em))
        except Exception as e: broken.append(f"{em}: {e}")

    issues = []
    for path, markers in rules:
        if not os.path.exists(path): issues.append(f"{path} manquant"); continue
        with open(path, "r", encoding="utf-8", errors="ignore") as f: txt = f.read()
        miss = [m for m in markers if m not in txt]
        if miss: issues.append(f"{path} coupé ({', '.join(miss)})")

    return [
        ("🧩 Onglets & Modules" if fr else "🧩 Tabs & Modules", not broken, f"{loaded} onglets + {len(core_mods)} modules OK" if not broken else ", ".join(broken)),
        ("✂️ Intégrité des fichiers" if fr else "✂️ File Integrity", not issues, f"{len(rules)} fichiers complets" if not issues else " | ".join(issues)),
    ]

def check_engines_and_sim(db: dict, user: str, fr: bool) -> list:
    import ana_bet_io, ana_blocks
    from moteur import CHAMPIONNATS, fetch_matches, get_cap, get_v4_params
    from ana_core import eval_match
    from ana_view import _sync_lambdas
    from ana_refine import get_refine_factor
    from panier_clean import now_paris, is_kickoff_expired, kickoff_sort_key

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

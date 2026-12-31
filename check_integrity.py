import os, importlib, pkgutil, inspect

def check_files_and_modules(fr: bool) -> list:
    rules = [
        ("ana_view.py", ("manual_box(", "render_refine(", "score_exact_box(")),
        ("ana_bet_io.py", ("def resolve_uid", "def do_add_bet", "stake_key")),
        ("ana_blocks.py", ("def manual_box", "def score_exact_box")),
        ("ana_wizard.py", ("def render_ana_step1_match", "def render_ana_step2_odds", "def render_ana_step3_verdict", "render_ana_result(", "ana_form_")),
        ("ana_draft.py", ("def save_ana_draft", "def restore_ana_draft_if_needed", "def clear_ana_draft")),
        ("ana_ui.py", ("def inject_analyse_css", "def format_match_summary", "def render_match_banner")),
        ("onglets/analyse.py", ("render_ana_step1_match(", "render_ana_step2_odds(", "render_ana_step3_verdict(", "render_ocr_box(")),
        ("algo_studio_loader.py", ("def list_local_datasets", "def load_dataset_df", "def render_csv_and_bot_loader")),
        ("algo_studio_prep.py", ("def resolve_prefix_df", "def prepare_studio_ctx", "st_eval_is_csv_a")),
        ("algo_studio_steps.py", ("def pick_no_kb", "def render_active_step_box", "st_sample_a_csv")),
        ("algo_studio_bg.py", ("def launch_studio_job", "def finalize_studio_job_if_done", "prepare_studio_ctx(")),
        ("persistent_df_cache.py", ("def save_cached_df", "def load_cached_df", "_SB_PREFIX")),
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
        ("onglets/panier/__init__.py", ("render_panier_best(", "kickoff_sort_key(", "render_combo_section(")),
        ("onglets/panier/composants.py", ("def render_panier_best", "c3_saved", "st.rerun()")),
        ("onglets/panier/calculs.py", ("def now_paris", "def kickoff_sort_key", "def eval_panier_item")),
        ("onglets/panier/combo.py", ("def apply_panier_pick", "def render_combo_section")),
        ("onglets/infos.py", ("show_fr", "show_en", "render_guide")),
        ("bk_view.py", ("en_cours", "_apply_bet_action")),
        ("hof_view.py", ("def render_hall_of_fame", "qualifying")),
        ("stats_perso.py", ("def render_stats_perso", "_render_block", "render_contrarian_section(")),
        ("stats_contrarian.py", ("def is_contrarian", "def render_contrarian_section")),
        ("stats_tables.py", ("def render_stats_table", "def _table_insight")),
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
        "hof_view", "stats_perso", "stats_contrarian", "stats_tables",
        "onglets.panier.calculs", "onglets.panier.composants", "onglets.panier.combo",
        "algo_studio_loader", "algo_studio_prep", "algo_studio_steps", "algo_studio_bg", "persistent_df_cache",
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

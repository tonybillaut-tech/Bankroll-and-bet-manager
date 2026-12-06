import os, time
import importlib, pkgutil, inspect
import streamlit as st
from database import load_db
from moteur import CHAMPIONNATS, fetch_matches, get_cap, get_v4_params
from ana_core import eval_match
from ocr_cotes import match_teams_in_league, _format_kickoff
from panier_clean import now_paris, is_kickoff_expired
from i18n import get_lang

def _check_file_integrity() -> list:
    rules = [
        ("ana_view.py", ("manual_box(", "render_refine(", "score_exact_box(")),
        ("ana_widgets.py", ("def do_add_bet", "def manual_box", "def score_exact_box")),
        ("onglets/stats.py", ("render_hall_of_fame(", "render_stats_perso(")),
        ("onglets/panier.py", ("render_panier_best(", "st.rerun()")),
        ("onglets/infos.py", ("Dixon-Coles", "Kelly")),
        ("bk_view.py", ("en_cours", "st.rerun()")),
        ("hof_view.py", ("def render_hall_of_fame", "qualifying")),
        ("stats_perso.py", ("def render_stats_perso", "_render_block")),
        ("panier_clean.py", ("def render_panier_best", "st.dataframe")),
    ]
    issues = []
    for path, markers in rules:
        if not os.path.exists(path):
            issues.append(f"{path} manquant")
            continue
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        missing = [m for m in markers if m not in txt]
        if missing:
            issues.append(f"{path} coupé (manque {', '.join(missing)})")
    return issues

def run_full_autocheck(user: str = ""):
    fr = (get_lang() == "fr")
    results = []
    t0 = time.time()

    # 1. Base de données
    try:
        db = load_db()
        ok_db = isinstance(db, dict) and len(db) > 0
        meta_ok = isinstance(db.get("_v4_meta"), dict) if ok_db else False
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", ok_db, f"{len(db)} entrées • Meta IA: {'OK' if meta_ok else 'Vide'}"))
    except Exception as e:
        db = {}
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", False, str(e)))

    # 2. Onglets & Sous-modules
    broken_mods = []
    loaded_tabs = 0
    for _, mn, _ in pkgutil.iter_modules(["onglets"]):
        if mn == "bt_core": continue
        try:
            mod = importlib.import_module(f"onglets.{mn}")
            importlib.reload(mod)
            fn = next((v for k, v in inspect.getmembers(mod, inspect.isfunction) if k.startswith("render_")), None)
            if fn: loaded_tabs += 1
            else: broken_mods.append(f"{mn} (sans render_)")
        except Exception as e:
            broken_mods.append(f"{mn}: {e}")
    for extra_m in ("hof_view", "stats_perso", "panier_clean", "ana_widgets", "ana_refine", "bk_view", "i18n"):
        try:
            m_obj = importlib.import_module(extra_m)
            importlib.reload(m_obj)
        except Exception as e:
            broken_mods.append(f"{extra_m}: {e}")
    results.append((
        "🧩 Onglets & Modules" if fr else "🧩 Tabs & Modules",
        len(broken_mods) == 0,
        f"{loaded_tabs} onglets + 7 modules OK" if not broken_mods else f"Erreur: {', '.join(broken_mods)}"
    ))

    # 3. Contrôle anti-troncature des fichiers
    try:
        trunc_issues = _check_file_integrity()
        results.append((
            "✂️ Intégrité des fichiers" if fr else "✂️ File Integrity (No Truncation)",
            len(trunc_issues) == 0,
            "Tous les fichiers complets jusqu'à la fin" if not trunc_issues else " | ".join(trunc_issues)
        ))
    except Exception as e:
        results.append(("✂️ Intégrité des fichiers" if fr else "✂️ File Integrity", False, str(e)))

    # 4. Flux Matchs & Bankroll
    df_test, v4c = None, {}
    try:
        first_lig = next(iter(CHAMPIONNATS.values()))
        v4c = get_v4_params(db, first_lig)
        df_test, err = fetch_matches(first_lig)
        u = db.get(user, {"capital_depart": 20.0, "paris": []})
        cap_val = get_cap(u)
        ok_df = df_test is not None and not df_test.empty and len(df_test) >= 20
        results.append((
            "📡 Flux Matchs & Bankroll" if fr else "📡 Match Feed & Bankroll",
            ok_df,
            f"{len(df_test)} matchs • Cap: {cap_val:.2f} €" if ok_df else f"Erreur flux: {err}"
        ))
    except Exception as e:
        results.append(("📡 Flux Matchs & Bankroll" if fr else "📡 Match Feed & Bankroll", False, str(e)))

    # 5. Moteurs IA (V2 à V8 Oracle)
    if df_test is not None and len(df_test) >= 20:
        try:
            eqs = sorted(set(df_test["HomeTeam"]).union(df_test["AwayTeam"]))
            eq1, eq2 = eqs[0], eqs[1]
            dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
            tested = []
            for eng in ("⚡ V2 Classique", "🧬 V3 Dixon-Coles", "🤖 V4 Méta-IA", "🦖 V5 Darwin", "⚛️ V6 Quant", "👑 V7 Apex", "🌌 V8 Oracle"):
                t1, tn, t2, l1, l2, _ = eval_match(eng, df_test, eq1, eq2, 2.10, 3.30, 3.40, dg, qc, ac, v4c)
                if not (95.0 <= (t1 + tn + t2) <= 105.0):
                    raise ValueError(f"{eng}: somme proba invalide ({t1+tn+t2:.1f}%)")
                tested.append(eng.split()[1])
            results.append((
                "🧠 7 Moteurs IA (V2→V8)" if fr else "🧠 7 AI Engines (V2→V8)",
                True,
                f"OK ({', '.join(tested)}) sur {eq1} vs {eq2}"
            ))
        except Exception as e:
            results.append(("🧠 7 Moteurs IA (V2→V8)" if fr else "🧠 7 AI Engines (V2→V8)", False, str(e)))
    else:
        results.append(("🧠 7 Moteurs IA (V2→V8)" if fr else "🧠 7 AI Engines (V2→V8)", False, "Données matchs indisponibles"))

    # 6. OCR, Gemini API & Horaires Paris
    try:
        m1, m2 = match_teams_in_league("Paris SG", "Marseille", ["Paris SG", "Marseille", "Lyon"])
        ko_fmt = _format_kickoff("Demain 21h00")
        exp_ok = is_kickoff_expired({"Kickoff": "01/01/2020 12:00", "Date": "01/01/2020 10:00"}, now_paris())
        has_gem = bool(str(st.secrets.get("GEMINI_API_KEY", "")).strip())
        ok_ocr = (m1 == "Paris SG" and m2 == "Marseille" and "/" in ko_fmt and exp_ok and has_gem)
        results.append((
            "📸 OCR, Gemini & Horaires" if fr else "📸 OCR, Gemini & Timezone",
            ok_ocr,
            f"Équipes OK • Paris {now_paris().strftime('%H:%M')} • Gemini {'OK' if has_gem else 'Clé manquante'}"
        ))
    except Exception as e:
        results.append(("📸 OCR, Gemini & Horaires" if fr else "📸 OCR, Gemini & Timezone", False, str(e)))

    # 7. Hall of Fame Hebdo
    try:
        active_w = sum(1 for k, v in (db or {}).items() if k != "_v4_meta" and isinstance(v, dict) and v.get("paris"))
        results.append((
            "🏆 Hall of Fame Hebdo" if fr else "🏆 Weekly Hall of Fame",
            True,
            f"{active_w} joueur(s) avec historique"
        ))
    except Exception as e:
        results.append(("🏆 Hall of Fame Hebdo" if fr else "🏆 Weekly Hall of Fame", False, str(e)))

    # 8. Journal Auto-Train Nocturne
    try:
        t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
        has_logs = isinstance(t_logs, list) and len(t_logs) > 0
        last_dt = f"{t_logs[0].get('date', '—')} ({len(t_logs)} cycles)" if has_logs else "Aucun log trouvé"
        results.append(("🧬 Auto-Train Nocturne" if fr else "🧬 Nightly Auto-Train", has_logs, last_dt))
    except Exception as e:
        results.append(("🧬 Auto-Train Nocturne" if fr else "🧬 Nightly Auto-Train", False, str(e)))

    elapsed = round(time.time() - t0, 2)
    return results, elapsed

def render_autocheck_panel(user: str = ""):
    fr = (get_lang() == "fr")
    with st.expander("🩺 Diagnostic & Auto-Check Système (Admin)" if fr else "🩺 System Health & Auto-Check (Admin)", expanded=False):
        st.caption(
            "Teste la base, les 9 onglets, l'intégrité des fichiers (anti-coupure), les 7 moteurs IA, l'OCR, le Hall of Fame et l'Auto-Train."
            if fr else
            "Tests database, all 9 tabs, file truncation integrity, all 7 AI engines, OCR, Hall of Fame, and Nightly Auto-Train."
        )
        if st.button("▶️ Lancer l'Auto-Check complet" if fr else "▶️ Run Full Auto-Check", type="primary", use_container_width=True, key="btn_run_autocheck"):
            with st.spinner("Diagnostic en cours..." if fr else "Running diagnostics..."):
                res, dt = run_full_autocheck(user)
            all_ok = all(r[1] for r in res)
            if all_ok:
                st.success(f"✅ **100 % opérationnel** ({len(res)}/{len(res)} tests réussis en {dt}s)" if fr else f"✅ **100% Operational** ({len(res)}/{len(res)} checks passed in {dt}s)")
            else:
                st.error("⚠️ **Anomalie détectée** — regarde le détail ci-dessous :" if fr else "⚠️ **Issue detected** — see details below:")
            for name, ok, detail in res:
                st.markdown(f"{'✅' if ok else '❌'} **{name}** : `{detail}`")
                        

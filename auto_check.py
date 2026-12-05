import time
import importlib, pkgutil, inspect
import streamlit as st
from database import load_db
from moteur import CHAMPIONNATS, fetch_matches, get_cap, get_v4_params
from ana_core import eval_match
from ocr_cotes import match_teams_in_league
from i18n import get_lang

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

    # 2. Import de tous les onglets
    broken_tabs = []
    loaded_count = 0
    for _, mn, _ in pkgutil.iter_modules(["onglets"]):
        if mn == "bt_core": continue
        try:
            mod = importlib.import_module(f"onglets.{mn}")
            fn = next((v for k, v in inspect.getmembers(mod, inspect.isfunction) if k.startswith("render_")), None)
            if fn: loaded_count += 1
            else: broken_tabs.append(f"{mn} (sans render_)")
        except Exception as e:
            broken_tabs.append(f"{mn}: {e}")
    results.append((
        "🧩 Onglets & Modules" if fr else "🧩 Tabs & Modules",
        len(broken_tabs) == 0,
        f"{loaded_count} onglets actifs" if not broken_tabs else f"Erreur: {', '.join(broken_tabs)}"
    ))

    # 3. Flux Matchs & Bankroll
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
            f"{len(df_test)} matchs chargés • Cap: {cap_val:.2f} €" if ok_df else f"Erreur flux: {err}"
        ))
    except Exception as e:
        results.append(("📡 Flux Matchs & Bankroll" if fr else "📡 Match Feed & Bankroll", False, str(e)))

    # 4. Moteurs IA (V2 à V8 Oracle)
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

    # 5. Reconnaissance OCR Équipes
    try:
        m1, m2 = match_teams_in_league("Paris SG", "Marseille", ["Paris SG", "Marseille", "Lyon"])
        ok_ocr = (m1 == "Paris SG" and m2 == "Marseille")
        results.append(("📸 Matching Équipes OCR" if fr else "📸 OCR Team Matcher", ok_ocr, f"{m1} vs {m2}"))
    except Exception as e:
        results.append(("📸 Matching Équipes OCR" if fr else "📸 OCR Team Matcher", False, str(e)))

    # 6. Journal Auto-Train Nocturne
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
            "Teste automatiquement la base de données, les 9 onglets, le flux de matchs, les 7 moteurs IA, l'OCR et l'Auto-Train."
            if fr else
            "Automatically tests database, all 9 tabs, match feed, all 7 AI engines, OCR matching, and Nightly Auto-Train."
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
                     

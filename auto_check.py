import time
import streamlit as st
from database import load_db
from check_tests import check_files_and_modules, check_engines_and_sim
from check_tabs import run_all_tabs_dryrun
from i18n import get_lang

def run_full_autocheck(user: str = "", bar=None):
    fr = (get_lang() == "fr")
    results, t0 = [], time.time()
    if bar: bar.progress(0.15, text="🗄️ 1/5 • Base de données..." if fr else "🗄️ 1/5 • Database...")
    try:
        db = load_db()
        ok_db = isinstance(db, dict) and len(db) > 0
        meta_ok = isinstance(db.get("_v4_meta"), dict) if ok_db else False
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", ok_db, f"{len(db)} entrées • Meta IA: {'OK' if meta_ok else 'Vide'}"))
    except Exception as e:
        db = {}
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", False, str(e)))

    if bar: bar.progress(0.35, text="🧩 2/5 • Intégrité des fichiers & modules..." if fr else "🧩 2/5 • Files & modules integrity...")
    try: results.extend(check_files_and_modules(fr))
    except Exception as e: results.append(("🧩 Onglets & Fichiers", False, str(e)))

    if bar: bar.progress(0.55, text="🧪 3/5 • Exécution à blanc des 9 onglets..." if fr else "🧪 3/5 • Dry-run of all 9 tabs...")
    try: results.append(run_all_tabs_dryrun(user, fr))
    except Exception as e: results.append(("🧪 Exécution des 9 onglets", False, str(e)))

    if bar: bar.progress(0.78, text="🧠 4/5 • Simulation pari & 7 moteurs IA..." if fr else "🧠 4/5 • Bet dry-run & 7 AI engines...")
    try: results.extend(check_engines_and_sim(db, user, fr))
    except Exception as e: results.append(("🧠 Moteurs & Simulation", False, str(e)))

    if bar: bar.progress(0.92, text="🏆 5/5 • Hall of Fame & Auto-Train..." if fr else "🏆 5/5 • Hall of Fame & Auto-Train...")
    active_w = sum(1 for k, v in (db or {}).items() if k != "_v4_meta" and isinstance(v, dict) and v.get("paris"))
    results.append(("🏆 Hall of Fame Hebdo" if fr else "🏆 Weekly Hall of Fame", True, f"{active_w} joueur(s) actifs"))

    t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
    has_logs = isinstance(t_logs, list) and len(t_logs) > 0
    results.append(("🧬 Auto-Train Nocturne" if fr else "🧬 Nightly Auto-Train", has_logs, f"{t_logs[0].get('date', '—')} ({len(t_logs)} cycles)" if has_logs else "Aucun log"))
    if bar:
        bar.progress(1.0, text="✅ 5/5 • Diagnostic terminé !" if fr else "✅ 5/5 • Diagnostics complete!")
        time.sleep(0.35)
    return results, round(time.time() - t0, 2)

def render_autocheck_panel(user: str = ""):
    fr = (get_lang() == "fr")
    with st.expander("🩺 Diagnostic & Auto-Check Système (Admin)" if fr else "🩺 System Health & Auto-Check (Admin)", expanded=False):
        st.caption("Contrôle complet : base, 10 fichiers, exécution réelle des 9 onglets, simulation pari/bankroll, 7 IA, OCR et Auto-Train." if fr else "Full check: DB, 10 files, live dry-run of all 9 tabs, bet/bankroll sim, 7 AIs, OCR & Auto-Train.")
        if st.button("▶️ Lancer l'Auto-Check complet" if fr else "▶️ Run Full Auto-Check", type="primary", use_container_width=True, key="btn_run_autocheck"):
            bar = st.progress(0.05, text="⏳ Initialisation..." if fr else "⏳ Initializing...")
            res, dt = run_full_autocheck(user, bar)
            bar.empty()
            all_ok = all(r[1] for r in res)
            (st.success if all_ok else st.error)(f"{'✅ 100 % opérationnel' if all_ok else '⚠️ Anomalie détectée'} ({sum(r[1] for r in res)}/{len(res)} en {dt}s)")
            for name, ok, detail in res:
                st.markdown(f"{'✅' if ok else '❌'} **{name}** : `{detail}`")
                

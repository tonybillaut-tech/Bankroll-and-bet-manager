import time
import importlib
import pkgutil
import streamlit as st
import onglets
from database import load_db
from check_tests import check_files_and_modules, check_engines_and_sim
from check_tabs import run_all_tabs_dryrun
from i18n import get_lang

def _run_tabs_selftests(db: dict, user: str, fr: bool) -> list:
    results = []
    for _, mod_name, _ in sorted(pkgutil.iter_modules(onglets.__path__)):
        try:
            mod = importlib.import_module(f"onglets.{mod_name}")
            fn = getattr(mod, "selftest", None)
            if callable(fn):
                res = fn(db, user, fr)
                if isinstance(res, list):
                    results.extend(res)
                elif isinstance(res, tuple):
                    results.append(res)
        except Exception as e:
            results.append((f"🧩 SelfTest {mod_name}", False, str(e)))
    return results

def run_full_autocheck(user: str = "", bar=None):
    fr = (get_lang() == "fr")
    results, t0 = [], time.time()
    if bar: bar.progress(0.10, text="🗄️ 1/6 • Base de données..." if fr else "🗄️ 1/6 • Database...")
    try:
        db = load_db()
        ok_db = isinstance(db, dict) and len(db) > 0
        meta_ok = isinstance(db.get("_v4_meta"), dict) if ok_db else False
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", ok_db, f"{len(db)} entrées • Meta IA: {'OK' if meta_ok else 'Vide'}"))
    except Exception as e:
        db = {}
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", False, str(e)))

    if bar: bar.progress(0.28, text="🧩 2/6 • Intégrité des fichiers & modules..." if fr else "🧩 2/6 • Files & modules integrity...")
    try: results.extend(check_files_and_modules(fr))
    except Exception as e: results.append(("🧩 Onglets & Fichiers", False, str(e)))

    if bar: bar.progress(0.46, text="🧪 3/6 • Exécution à blanc des 9 onglets..." if fr else "🧪 3/6 • Dry-run of all 9 tabs...")
    st.session_state["_in_dryrun"] = True
    try: results.append(run_all_tabs_dryrun(user, fr))
    except Exception as e: results.append(("🧪 Exécution des 9 onglets", False, str(e)))
    finally: st.session_state.pop("_in_dryrun", None)

    if bar: bar.progress(0.64, text="🧠 4/6 • Simulation pari & 7 moteurs IA..." if fr else "🧠 4/6 • Bet dry-run & 7 AI engines...")
    try: results.extend(check_engines_and_sim(db, user, fr))
    except Exception as e: results.append(("🧠 Moteurs & Simulation", False, str(e)))

    if bar: bar.progress(0.82, text="🛡️ 5/6 • Self-Tests des onglets..." if fr else "🛡️ 5/6 • Tabs Self-Tests...")
    try: results.extend(_run_tabs_selftests(db, user, fr))
    except Exception as e: results.append(("🛡️ Self-Tests Onglets", False, str(e)))

    if bar: bar.progress(0.94, text="🏆 6/6 • Hall of Fame & Auto-Train..." if fr else "🏆 6/6 • Hall of Fame & Auto-Train...")
    active_w = sum(1 for k, v in (db or {}).items() if k != "_v4_meta" and isinstance(v, dict) and v.get("paris"))
    results.append(("🏆 Hall of Fame Hebdo" if fr else "🏆 Weekly Hall of Fame", True, f"{active_w} joueur(s) actifs"))

    t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
    has_logs = isinstance(t_logs, list) and len(t_logs) > 0
    results.append(("🧬 Auto-Train Nocturne" if fr else "🧬 Nightly Auto-Train", has_logs, f"{t_logs[0].get('date', '—')} ({len(t_logs)} cycles)" if has_logs else "Aucun log"))
    if bar:
        bar.progress(1.0, text="✅ 6/6 • Diagnostic terminé !" if fr else "✅ 6/6 • Diagnostics complete!")
        time.sleep(0.35)
    return results, round(time.time() - t0, 2)

def render_autocheck_panel(user: str = ""):
    if st.session_state.get("_in_dryrun"):
        return
    fr = (get_lang() == "fr")
    with st.expander("🩺 Diagnostic & Auto-Check Système (Admin)" if fr else "🩺 System Health & Auto-Check (Admin)", expanded=False):
        st.caption("Contrôle auto-découverte : base, fichiers, 9 onglets, self-tests par onglet, 7 IA, OCR et Auto-Train." if fr else "Auto-discovery check: DB, files, 9 tabs, per-tab self-tests, 7 AIs, OCR & Auto-Train.")
        clicked = st.button("▶️ Lancer l'Auto-Check complet" if fr else "▶️ Run Full Auto-Check", type="primary", use_container_width=True, key="btn_run_autocheck")
        bar_slot = st.empty()
        if clicked:
            bar = bar_slot.progress(0.05, text="⏳ Initialisation..." if fr else "⏳ Initializing...")
            res, dt = run_full_autocheck(user, bar)
            bar_slot.empty()
            all_ok = all(r[1] for r in res)
            (st.success if all_ok else st.error)(f"{'✅ 100 % opérationnel' if all_ok else '⚠️ Anomalie détectée'} ({sum(r[1] for r in res)}/{len(res)} en {dt}s)")
            for name, ok, detail in res:
                st.markdown(f"{'✅' if ok else '❌'} **{name}** : `{detail}`")
                

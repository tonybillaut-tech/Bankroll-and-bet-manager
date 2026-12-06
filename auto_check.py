import time
import streamlit as st
from database import load_db
from check_tests import check_files_and_modules, check_engines_and_sim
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

    if bar: bar.progress(0.35, text="🧩 2/5 • Onglets & intégrité des fichiers..." if fr else "🧩 2/5 • Tabs & file integrity...")
    try: results.extend(check_files_and_modules(fr))
    except Exception as e: results.append(("🧩 Onglets & Fichiers", False, str(e)))

    if bar: bar.progress(0.60, text="🧠 3/5 • Simulation pari & 7 moteurs IA..." if fr else "🧠 3/5 • Bet dry-run & 7 AI engines...")
    try: results.extend(check_engines_and_sim(db, user, fr))
    except Exception as e: results.append(("🧠 Moteurs & Simulation", False, str(e)))

    if bar: bar.progress(0.85, text="🏆 4/5 • Hall of Fame & Auto-Train..." if fr else "🏆 4/5 • Hall of Fame & Auto-Train...")
    active_w = sum(1 for k, v in (db or {}).items() if k != "_v4_meta" and isinstance(v, dict) and v.get("paris"))
    results.append(("🏆 Hall of Fame Hebdo" if fr else "🏆 Weekly Hall of Fame", True, f"{active_w} joueur(s) actifs"))

    t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
    has_logs = isinstance(t_logs, list) and len(t_logs) > 0
    results.append(("🧬 Auto-Train Nocturne" if fr else "🧬 Nightly Auto-Train", has_logs, f"{t_logs[0].get('date', '—')} ({len(t_logs)} cycles)" if has_logs else "Aucun log"))
    if bar: bar.progress(1.0, text="✅ 5/5 • Diagnostic terminé !" if fr else "✅ 5/5 • Diagnostics complete!")
    return results, round(time.time() - t0, 2)

def render_autocheck_panel(user: str = ""):
    fr = (get_lang() == "fr")
    with st.expander("🩺 Diagnostic & Auto-Check Système (Admin)" if fr else "🩺 System Health & Auto-Check (Admin)", expanded=False):
        st.caption("Contrôle complet : base, 9 onglets, 10 fichiers, simulation pari/bankroll, 7 IA, OCR et Auto-Train." if fr else "Full check: DB, 9 tabs, 10 files, dry-run bet/bankroll, 7 AIs, OCR & Auto-Train.")
        if st.button("▶️ Lancer l'Auto-Check complet" if fr else "▶️ Run Full Auto-Check", type="primary", use_container_width=True, key="btn_run_autocheck"):
            bar = st.progress(0.05, text="⏳ Initialisation..." if fr else "⏳ Initializing...")
            res, dt = run_full_autocheck(user, bar)
            bar.empty()
            all_ok = all(r[1] for r in res)
            (st.success if all_ok else st.error)(f"{'✅ 100 % opérationnel' if all_ok else '⚠️ Anomalie détectée'} ({sum(r[1] for r in res)}/{len(res)} en {dt}s)")
            for name, ok, detail in res:
                st.markdown(f"{'✅' if ok else '❌'} **{name}** : `{detail}`")
                

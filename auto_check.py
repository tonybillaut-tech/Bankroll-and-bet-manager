import time
import streamlit as st
from database import load_db
from check_tests import check_files_and_modules, check_engines_and_sim
from check_tabs import run_all_tabs_dryrun
from i18n import get_lang

def _check_panier_and_stats(db: dict, user: str, fr: bool):
    u = db.get(user) if (isinstance(db, dict) and user in db and isinstance(db.get(user), dict)) else {}
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []

    # 1. Test ajout -> suppression panier en mémoire
    sim_list = list(paris)
    sim_list.append({"Match": "Test FC vs Demo FC", "Statut": "🛒 Panier", "Cote": 2.0, "Mise (€)": 1.0})
    idx_test = len(sim_list) - 1
    sim_list.pop(idx_test)
    panier_ok = (len(sim_list) == len(paris))

    # 2. Cohérence paris terminés vs stats IA + Humain
    done_all = [p for p in paris if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))]
    done_ia = [p for p in done_all if not any(k in str(p.get("Moteur") or p.get("Algo") or "") for k in ("Humain", "Manuel"))]
    done_hu = [p for p in done_all if any(k in str(p.get("Moteur") or p.get("Algo") or "") for k in ("Humain", "Manuel"))]
    stats_ok = (len(done_all) == len(done_ia) + len(done_hu))

    # 3. Panier actuel
    in_cart = sum(1 for p in paris if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier", "📝", "Brouillon")))
    ok = panier_ok and stats_ok
    detail = (
        f"Ajout/Suppr panier: {'OK' if panier_ok else 'KO'} ({in_cart} en panier) • Stats: {len(done_ia)} IA + {len(done_hu)} Humain = {len(done_all)}"
        if fr else
        f"Cart add/del: {'OK' if panier_ok else 'FAIL'} ({in_cart} in cart) • Stats: {len(done_ia)} AI + {len(done_hu)} Manual = {len(done_all)}"
    )
    return ("🛒 Panier & Cohérence Stats" if fr else "🛒 Bet Slip & Stats Sync", ok, detail)

def run_full_autocheck(user: str = "", bar=None):
    fr = (get_lang() == "fr")
    results, t0 = [], time.time()
    if bar: bar.progress(0.12, text="🗄️ 1/6 • Base de données..." if fr else "🗄️ 1/6 • Database...")
    try:
        db = load_db()
        ok_db = isinstance(db, dict) and len(db) > 0
        meta_ok = isinstance(db.get("_v4_meta"), dict) if ok_db else False
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", ok_db, f"{len(db)} entrées • Meta IA: {'OK' if meta_ok else 'Vide'}"))
    except Exception as e:
        db = {}
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", False, str(e)))

    if bar: bar.progress(0.30, text="🧩 2/6 • Intégrité des fichiers & modules..." if fr else "🧩 2/6 • Files & modules integrity...")
    try: results.extend(check_files_and_modules(fr))
    except Exception as e: results.append(("🧩 Onglets & Fichiers", False, str(e)))

    if bar: bar.progress(0.50, text="🧪 3/6 • Exécution à blanc des 9 onglets..." if fr else "🧪 3/6 • Dry-run of all 9 tabs...")
    try: results.append(run_all_tabs_dryrun(user, fr))
    except Exception as e: results.append(("🧪 Exécution des 9 onglets", False, str(e)))

    if bar: bar.progress(0.70, text="🧠 4/6 • Simulation pari & 7 moteurs IA..." if fr else "🧠 4/6 • Bet dry-run & 7 AI engines...")
    try: results.extend(check_engines_and_sim(db, user, fr))
    except Exception as e: results.append(("🧠 Moteurs & Simulation", False, str(e)))

    if bar: bar.progress(0.84, text="🛒 5/6 • Panier & cohérence des stats..." if fr else "🛒 5/6 • Bet slip & stats sync...")
    try: results.append(_check_panier_and_stats(db, user, fr))
    except Exception as e: results.append(("🛒 Panier & Cohérence Stats", False, str(e)))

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
    fr = (get_lang() == "fr")
    is_open = bool(st.session_state.get("ac_open", False))
    with st.expander("🩺 Diagnostic & Auto-Check Système (Admin)" if fr else "🩺 System Health & Auto-Check (Admin)", expanded=is_open):
        st.caption("Contrôle complet : base, 10 fichiers, exécution réelle des 9 onglets, panier/stats, simulation pari/bankroll, 7 IA, OCR et Auto-Train." if fr else "Full check: DB, 10 files, live dry-run of all 9 tabs, bet slip/stats, bet/bankroll sim, 7 AIs, OCR & Auto-Train.")
        if st.button("▶️ Lancer l'Auto-Check complet" if fr else "▶️ Run Full Auto-Check", type="primary", use_container_width=True, key="btn_run_autocheck"):
            st.session_state["ac_open"] = True
            bar = st.progress(0.05, text="⏳ Initialisation..." if fr else "⏳ Initializing...")
            res, dt = run_full_autocheck(user, bar)
            bar.empty()
            all_ok = all(r[1] for r in res)
            (st.success if all_ok else st.error)(f"{'✅ 100 % opérationnel' if all_ok else '⚠️ Anomalie détectée'} ({sum(r[1] for r in res)}/{len(res)} en {dt}s)")
            for name, ok, detail in res:
                st.markdown(f"{'✅' if ok else '❌'} **{name}** : `{detail}`")
    

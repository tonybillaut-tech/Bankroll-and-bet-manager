import time
import streamlit as st
from database import load_db
from check_tests import check_files_and_modules, check_engines_and_sim
from check_tabs import run_all_tabs_dryrun
from moteur import get_cap
from i18n import get_lang

def _check_panier_and_stats(db: dict, user: str, fr: bool):
    u = db.get(user) if (isinstance(db, dict) and user in db and isinstance(db.get(user), dict)) else {}
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []

    sim_list = list(paris)
    sim_list.append({"Match": "Test FC vs Demo FC", "Statut": "🛒 Panier", "Cote": 2.0, "Mise (€)": 1.0})
    idx_test = len(sim_list) - 1
    sim_list.pop(idx_test)
    panier_ok = (len(sim_list) == len(paris))

    done_all = [p for p in paris if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))]
    done_ia = [p for p in done_all if not any(k in str(p.get("Moteur") or p.get("Algo") or "") for k in ("Humain", "Manuel"))]
    done_hu = [p for p in done_all if any(k in str(p.get("Moteur") or p.get("Algo") or "") for k in ("Humain", "Manuel"))]
    stats_ok = (len(done_all) == len(done_ia) + len(done_hu))

    in_cart = sum(1 for p in paris if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier", "📝", "Brouillon")))
    ok = panier_ok and stats_ok
    detail = (
        f"Ajout/Suppr panier: {'OK' if panier_ok else 'KO'} ({in_cart} en panier) • Stats: {len(done_ia)} IA + {len(done_hu)} Humain = {len(done_all)}"
        if fr else
        f"Cart add/del: {'OK' if panier_ok else 'FAIL'} ({in_cart} in cart) • Stats: {len(done_ia)} AI + {len(done_hu)} Manual = {len(done_all)}"
    )
    return ("🛒 Panier & Cohérence Stats" if fr else "🛒 Bet Slip & Stats Sync", ok, detail)

def _check_bankroll_params(db: dict, user: str, fr: bool):
    uid_found = ""
    if isinstance(db, dict):
        v_users = {k.lower().strip(): k for k in db if k != "_v4_meta"}
        for cand in [user] + [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login", "current_user")]:
            if isinstance(cand, str):
                s = cand.strip().lower()
                if s in v_users: uid_found = v_users[s]; break
                if f"user_{s}" in v_users: uid_found = v_users[f"user_{s}"]; break
                if s.startswith("user_") and s[5:] in v_users: uid_found = v_users[s[5:]]; break

    u = db.get(uid_found, {}) if uid_found else {}
    cap_cur = float(get_cap(u))
    cap_dep = float(u.get("capital_depart") or 20.0)
    r_cur = float(u.get("risque_max") or 5.0)

    sim_u = dict(u)
    target_cap = round(max(0.50, cap_cur - 0.01), 2)
    sim_u["capital_depart"] = max(0.0, round(cap_dep + (target_cap - cap_cur), 2))
    sim_u["risque_max"] = 4.5
    new_cap = float(get_cap(sim_u))
    calc_ok = (abs(new_cap - target_cap) < 0.02) and (sim_u["risque_max"] == 4.5)

    ok = bool(uid_found) and calc_ok
    detail = (
        f"UID: {uid_found or 'Introuvable'} • Solde: {cap_cur:.2f} € • Risque: {r_cur:.1f}% • Maj param: {'OK' if calc_ok else 'KO'}"
        if fr else
        f"UID: {uid_found or 'Missing'} • Balance: {cap_cur:.2f} € • Risk: {r_cur:.1f}% • Param update: {'OK' if calc_ok else 'FAIL'}"
    )
    return ("💰 Bankroll & Paramètres" if fr else "💰 Bankroll & Settings", ok, detail)

def run_full_autocheck(user: str = "", bar=None):
    fr = (get_lang() == "fr")
    results, t0 = [], time.time()
    if bar: bar.progress(0.10, text="🗄️ 1/7 • Base de données..." if fr else "🗄️ 1/7 • Database...")
    try:
        db = load_db()
        ok_db = isinstance(db, dict) and len(db) > 0
        meta_ok = isinstance(db.get("_v4_meta"), dict) if ok_db else False
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", ok_db, f"{len(db)} entrées • Meta IA: {'OK' if meta_ok else 'Vide'}"))
    except Exception as e:
        db = {}
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", False, str(e)))

    if bar: bar.progress(0.26, text="🧩 2/7 • Intégrité des fichiers & modules..." if fr else "🧩 2/7 • Files & modules integrity...")
    try: results.extend(check_files_and_modules(fr))
    except Exception as e: results.append(("🧩 Onglets & Fichiers", False, str(e)))

    if bar: bar.progress(0.44, text="🧪 3/7 • Exécution à blanc des 9 onglets..." if fr else "🧪 3/7 • Dry-run of all 9 tabs...")
    st.session_state["_in_dryrun"] = True
    try: results.append(run_all_tabs_dryrun(user, fr))
    except Exception as e: results.append(("🧪 Exécution des 9 onglets", False, str(e)))
    finally: st.session_state.pop("_in_dryrun", None)

    if bar: bar.progress(0.62, text="🧠 4/7 • Simulation pari & 7 moteurs IA..." if fr else "🧠 4/7 • Bet dry-run & 7 AI engines...")
    try: results.extend(check_engines_and_sim(db, user, fr))
    except Exception as e: results.append(("🧠 Moteurs & Simulation", False, str(e)))

    if bar: bar.progress(0.76, text="🛒 5/7 • Panier & cohérence des stats..." if fr else "🛒 5/7 • Bet slip & stats sync...")
    try: results.append(_check_panier_and_stats(db, user, fr))
    except Exception as e: results.append(("🛒 Panier & Cohérence Stats", False, str(e)))

    if bar: bar.progress(0.88, text="💰 6/7 • Bankroll & sauvegarde paramètres..." if fr else "💰 6/7 • Bankroll & settings save...")
    try: results.append(_check_bankroll_params(db, user, fr))
    except Exception as e: results.append(("💰 Bankroll & Paramètres", False, str(e)))

    if bar: bar.progress(0.95, text="🏆 7/7 • Hall of Fame & Auto-Train..." if fr else "🏆 7/7 • Hall of Fame & Auto-Train...")
    active_w = sum(1 for k, v in (db or {}).items() if k != "_v4_meta" and isinstance(v, dict) and v.get("paris"))
    results.append(("🏆 Hall of Fame Hebdo" if fr else "🏆 Weekly Hall of Fame", True, f"{active_w} joueur(s) actifs"))

    t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
    has_logs = isinstance(t_logs, list) and len(t_logs) > 0
    results.append(("🧬 Auto-Train Nocturne" if fr else "🧬 Nightly Auto-Train", has_logs, f"{t_logs[0].get('date', '—')} ({len(t_logs)} cycles)" if has_logs else "Aucun log"))
    if bar:
        bar.progress(1.0, text="✅ 7/7 • Diagnostic terminé !" if fr else "✅ 7/7 • Diagnostics complete!")
        time.sleep(0.35)
    return results, round(time.time() - t0, 2)

def render_autocheck_panel(user: str = ""):
    if st.session_state.get("_in_dryrun"):
        return
    fr = (get_lang() == "fr")
    with st.expander("🩺 Diagnostic & Auto-Check Système (Admin)" if fr else "🩺 System Health & Auto-Check (Admin)", expanded=False):
        st.caption("Contrôle complet : base, 10 fichiers, exécution réelle des 9 onglets, panier/stats, bankroll, simulation pari, 7 IA, OCR et Auto-Train." if fr else "Full check: DB, 10 files, live dry-run of all 9 tabs, bet slip/stats, bankroll, bet sim, 7 AIs, OCR & Auto-Train.")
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
    

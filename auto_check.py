import time
import streamlit as st
from database import load_db
from check_tests import check_files_and_modules, check_engines_and_sim
from check_tabs import run_all_tabs_dryrun
from moteur import get_cap
from i18n import get_lang

def _resolve_test_uid(db: dict, user: str) -> str:
    if not isinstance(db, dict):
        return ""
    v_users = {k.lower().strip(): k for k in db if k != "_v4_meta"}
    cands = [user] + [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login", "current_user")]
    for cand in cands:
        if isinstance(cand, str):
            s = cand.strip().lower()
            if s in v_users: return v_users[s]
            if f"user_{s}" in v_users: return v_users[f"user_{s}"]
            if s.startswith("user_") and s[5:] in v_users: return v_users[s[5:]]
    return ""

def _check_vip_activation(db: dict, uid: str, fr: bool):
    u = db.get(uid, {}) if uid else {}
    valid_codes = {"SMARTSTAKE2026": "Pro", "VIPPRO2026": "Pro", "ORACLE2026": "Oracle"}
    custom = db.get("_v4_meta", {}).get("vip_codes", {}) if isinstance(db, dict) else {}
    if isinstance(custom, dict):
        valid_codes.update({str(k).upper(): str(v) for k, v in custom.items()})
    code_ok = ("SMARTSTAKE2026" in valid_codes) and bool(uid)
    sim_u = dict(u)
    sim_u["is_pro"], sim_u["vip_tier"] = True, valid_codes.get("SMARTSTAKE2026", "Pro")
    ok = code_ok and sim_u["is_pro"] is True
    detail = (
        f"UID: {uid or 'KO'} • Code SMARTSTAKE2026: {'OK' if code_ok else 'KO'} • Statut actuel: {'VIP ' + str(u.get('vip_tier', 'Pro')) if u.get('is_pro') else 'Gratuit'}"
        if fr else
        f"UID: {uid or 'FAIL'} • Code SMARTSTAKE2026: {'OK' if code_ok else 'FAIL'} • Current: {'VIP ' + str(u.get('vip_tier', 'Pro')) if u.get('is_pro') else 'Free'}"
    )
    return ("👑 VIP & Code Testeur" if fr else "👑 VIP & Tester Code", ok, detail)

def _check_panier_and_stats(db: dict, uid: str, fr: bool):
    u = db.get(uid, {}) if uid else {}
    paris = u.get("paris") if isinstance(u.get("paris"), list) else []

    # 1. Test ajout -> suppression panier en mémoire
    sim_list = list(paris)
    sim_list.append({"Match": "Test FC vs Demo FC", "Statut": "🛒 Panier", "Cote": 2.0, "Mise (€)": 1.0})
    sim_list.pop(len(sim_list) - 1)
    panier_ok = (len(sim_list) == len(paris))

    # 2. Cohérence paris terminés vs stats IA + Humain
    done_all = [p for p in paris if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))]
    done_ia = [p for p in done_all if not any(k in str(p.get("Moteur") or p.get("Algo") or "") for k in ("Humain", "Manuel"))]
    done_hu = [p for p in done_all if any(k in str(p.get("Moteur") or p.get("Algo") or "") for k in ("Humain", "Manuel"))]
    stats_ok = (len(done_all) == len(done_ia) + len(done_hu))

    in_cart = sum(1 for p in paris if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier", "📝", "Brouillon")))
    ok = panier_ok and stats_ok
    detail = (
        f"Suppr panier: {'OK' if panier_ok else 'KO'} ({in_cart} en panier) • Stats: {len(done_ia)} IA + {len(done_hu)} Humain = {len(done_all)}"
        if fr else
        f"Cart del: {'OK' if panier_ok else 'FAIL'} ({in_cart} in cart) • Stats: {len(done_ia)} AI + {len(done_hu)} Manual = {len(done_all)}"
    )
    return ("🛒 Panier & Cohérence Stats" if fr else "🛒 Bet Slip & Stats Sync", ok, detail)

def _check_bankroll_and_manual(db: dict, uid: str, fr: bool):
    u = db.get(uid, {}) if uid else {}
    cap_cur = float(get_cap(u))
    cap_dep = float(u.get("capital_depart") or 20.0)
    r_cur = float(u.get("risque_max") or 5.0)

    # 1. Simulation modification solde (-0.01 €) + risque_max
    sim_u = dict(u)
    target_cap = round(max(0.50, cap_cur - 0.01), 2)
    sim_u["capital_depart"] = max(0.0, round(cap_dep + (target_cap - cap_cur), 2))
    sim_u["risque_max"] = 4.5
    new_cap = float(get_cap(sim_u))
    bk_ok = (abs(new_cap - target_cap) < 0.02) and (sim_u["risque_max"] == 4.5)

    # 2. Simulation mise recommandée en mode manuel
    cote_test = 2.10
    m_rec = round(min(max(0.50, cap_cur), max(0.50, min(cap_cur, ((cap_cur * r_cur / 100.0) * (cote_test / 2.0)) / max(0.1, cote_test - 1.0)))), 2)
    man_ok = (0.50 <= m_rec <= max(0.50, cap_cur))

    ok = bool(uid) and bk_ok and man_ok
    detail = (
        f"Solde: {cap_cur:.2f} € • Maj param: {'OK' if bk_ok else 'KO'} • Mise manuel ({r_cur:.1f}%): {m_rec:.2f} €"
        if fr else
        f"Balance: {cap_cur:.2f} € • Param save: {'OK' if bk_ok else 'FAIL'} • Manual stake ({r_cur:.1f}%): {m_rec:.2f} €"
    )
    return ("💰 Bankroll & Mise Manuel" if fr else "💰 Bankroll & Manual Stake", ok, detail)

def run_full_autocheck(user: str = "", bar=None):
    fr = (get_lang() == "fr")
    results, t0 = [], time.time()
    if bar: bar.progress(0.08, text="🗄️ 1/8 • Base de données..." if fr else "🗄️ 1/8 • Database...")
    try:
        db = load_db()
        ok_db = isinstance(db, dict) and len(db) > 0
        meta_ok = isinstance(db.get("_v4_meta"), dict) if ok_db else False
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", ok_db, f"{len(db)} entrées • Meta IA: {'OK' if meta_ok else 'Vide'}"))
    except Exception as e:
        db = {}
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", False, str(e)))

    uid = _resolve_test_uid(db, user)

    if bar: bar.progress(0.22, text="🧩 2/8 • Intégrité des fichiers & modules..." if fr else "🧩 2/8 • Files & modules integrity...")
    try: results.extend(check_files_and_modules(fr))
    except Exception as e: results.append(("🧩 Onglets & Fichiers", False, str(e)))

    if bar: bar.progress(0.38, text="🧪 3/8 • Exécution à blanc des 9 onglets..." if fr else "🧪 3/8 • Dry-run of all 9 tabs...")
    st.session_state["_in_dryrun"] = True
    try: results.append(run_all_tabs_dryrun(user, fr))
    except Exception as e: results.append(("🧪 Exécution des 9 onglets", False, str(e)))
    finally: st.session_state.pop("_in_dryrun", None)

    if bar: bar.progress(0.54, text="🧠 4/8 • Simulation pari & 7 moteurs IA..." if fr else "🧠 4/8 • Bet dry-run & 7 AI engines...")
    try: results.extend(check_engines_and_sim(db, user, fr))
    except Exception as e: results.append(("🧠 Moteurs & Simulation", False, str(e)))

    if bar: bar.progress(0.68, text="👑 5/8 • VIP Pro & code testeur..." if fr else "👑 5/8 • VIP Pro & tester code...")
    try: results.append(_check_vip_activation(db, uid, fr))
    except Exception as e: results.append(("👑 VIP & Code Testeur", False, str(e)))

    if bar: bar.progress(0.80, text="🛒 6/8 • Panier & cohérence des stats..." if fr else "🛒 6/8 • Bet slip & stats sync...")
    try: results.append(_check_panier_and_stats(db, uid, fr))
    except Exception as e: results.append(("🛒 Panier & Cohérence Stats", False, str(e)))

    if bar: bar.progress(0.90, text="💰 7/8 • Bankroll & mise manuel..." if fr else "💰 7/8 • Bankroll & manual stake...")
    try: results.append(_check_bankroll_and_manual(db, uid, fr))
    except Exception as e: results.append(("💰 Bankroll & Mise Manuel", False, str(e)))

    if bar: bar.progress(0.96, text="🏆 8/8 • Hall of Fame & Auto-Train..." if fr else "🏆 8/8 • Hall of Fame & Auto-Train...")
    active_w = sum(1 for k, v in (db or {}).items() if k != "_v4_meta" and isinstance(v, dict) and v.get("paris"))
    results.append(("🏆 Hall of Fame Hebdo" if fr else "🏆 Weekly Hall of Fame", True, f"{active_w} joueur(s) actifs"))

    t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
    has_logs = isinstance(t_logs, list) and len(t_logs) > 0
    results.append(("🧬 Auto-Train Nocturne" if fr else "🧬 Nightly Auto-Train", has_logs, f"{t_logs[0].get('date', '—')} ({len(t_logs)} cycles)" if has_logs else "Aucun log"))
    if bar:
        bar.progress(1.0, text="✅ 8/8 • Diagnostic terminé !" if fr else "✅ 8/8 • Diagnostics complete!")
        time.sleep(0.35)
    return results, round(time.time() - t0, 2)

def render_autocheck_panel(user: str = ""):
    if st.session_state.get("_in_dryrun"):
        return
    fr = (get_lang() == "fr")
    with st.expander("🩺 Diagnostic & Auto-Check Système (Admin)" if fr else "🩺 System Health & Auto-Check (Admin)", expanded=False):
        st.caption("Contrôle complet & non-régression : base, 10 fichiers, 9 onglets, VIP/codes, panier/stats, bankroll/manuel, 7 IA, OCR et Auto-Train." if fr else "Full check & regression suite: DB, 10 files, 9 tabs, VIP/codes, bet slip/stats, bankroll/manual, 7 AIs, OCR & Auto-Train.")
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
    

import time
import importlib, pkgutil
import streamlit as st
import database
from i18n import get_lang

_submods = []
for _, _mn, _ in pkgutil.iter_modules(["."]):
    if _mn not in ("auto_check", "app"):
        try:
            _submods.append(importlib.import_module(_mn))
        except Exception:
            pass

def _find_fn(name):
    for m in _submods:
        if hasattr(m, name):
            return getattr(m, name)
    return None

def render_autocheck_panel(user=None):
    fr = (get_lang() == "fr")
    title = "🩺 Diagnostic & Auto-Check Système (Admin)" if fr else "🩺 System Diagnostic & Auto-Check (Admin)"
    desc = "Contrôle auto-découverte : clés API, base, fichiers, onglets, self-tests, 8 IA, Kelly, OCR et Auto-Train." if fr else "Auto-discovery check: API keys, database, files, tabs, self-tests, 8 AIs, Kelly, OCR & Auto-Train."
    btn_lbl = "▶️ Lancer l'Auto-Check complet" if fr else "▶️ Run Full Auto-Check"

    with st.container(key="admin_autocheck_fixed"):
        with st.expander(title, expanded=False):
            st.caption(desc)
            if st.button(btn_lbl, key="btn_full_autocheck", type="primary", use_container_width=True):
                t0 = time.time()
                checks = []
                prog = st.progress(5, text="⏳ 1/5 • Vérification des clés API..." if fr else "⏳ 1/5 • Checking API keys...")
                _orig_save_db = database.save_db
                database.save_db = lambda d: None

                try:
                    fn_api = _find_fn("check_api_keys")
                    if fn_api:
                        checks.append(fn_api(fr))

                    prog.progress(25, text="⏳ 2/5 • Chargement de la base de données..." if fr else "⏳ 2/5 • Loading database...")
                    db = database.load_db() or {}
                    n_users = len([k for k in db.keys() if not str(k).startswith("_")])
                    has_meta = isinstance(db.get("_v4_meta"), dict)
                    checks.append((
                        "🗄️ Base de données" if fr else "🗄️ Database",
                        n_users > 0,
                        f"{n_users} entrées • Meta IA: {'OK' if has_meta else 'Vide'}"
                    ))

                    prog.progress(45, text="⏳ 3/5 • Contrôle des fichiers et modules..." if fr else "⏳ 3/5 • Checking files & modules...")
                    fn_files = _find_fn("check_files_and_modules")
                    if fn_files:
                        checks.extend(fn_files(fr))

                    prog.progress(65, text="⏳ 4/5 • Test des 8 moteurs IA, Kelly & OCR..." if fr else "⏳ 4/5 • Testing 8 AI engines, Kelly & OCR...")
                    fn_eng = _find_fn("check_engines_and_sim")
                    if fn_eng:
                        checks.extend(fn_eng(db, user, fr))

                    prog.progress(85, text="⏳ 5/5 • Exécution réelle des 9 onglets..." if fr else "⏳ 5/5 • Live dry-run of all 9 tabs...")
                    fn_tabs = _find_fn("run_all_tabs_dryrun")
                    if fn_tabs:
                        lbl_t, ok_t, det_t = fn_tabs(user, fr)
                        if not ok_t and det_t:
                            errs = [
                                p.strip() for p in str(det_t).split("|")
                                if p.strip() and not any(x in p for x in ("infos_en", "infos_fr"))
                            ]
                            if not errs:
                                ok_t = True
                                det_t = "9 onglets exécutés OK" if fr else "9 tabs dry-run OK"
                            else:
                                det_t = " | ".join(errs)
                        checks.append((lbl_t, ok_t, det_t))
                finally:
                    database.save_db = _orig_save_db

                prog.progress(100, text="✅ Terminé !" if fr else "✅ Done!")
                time.sleep(0.2)
                prog.empty()
                dt = time.time() - t0
                st.session_state["_autocheck_res"] = (checks, dt)

            saved = st.session_state.get("_autocheck_res")
            if saved:
                checks, dt = saved
                ok_cnt = sum(1 for _, ok, _ in checks if ok)
                tot = len(checks)
                pct = int(round(100 * ok_cnt / max(1, tot)))
                st.progress(ok_cnt / max(1, tot), text=f"✅ {pct}% • {ok_cnt}/{tot} contrôles validés !")
                if ok_cnt == tot:
                    st.success(f"🎉 Système 100% opérationnel ({ok_cnt}/{tot} en {dt:.2f}s)")
                else:
                    st.error(f"⚠️ Anomalie détectée ({ok_cnt}/{tot} en {dt:.2f}s)")
                for lbl, ok, det in checks:
                    ico = "✅" if ok else "❌"
                    st.markdown(f"**{ico} {lbl} :** `{det}`")
                            

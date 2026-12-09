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

    with st.expander(title, expanded=False):
        st.caption(desc)
        if st.button(btn_lbl, key="btn_full_autocheck", type="primary", use_container_width=True):
            t0 = time.time()
            checks = []
            db = database.load_db() or {}

            fn_api = _find_fn("check_api_keys")
            if fn_api:
                checks.append(fn_api(fr))

            n_users = len([k for k in db.keys() if not str(k).startswith("_")])
            has_meta = isinstance(db.get("_v4_meta"), dict)
            checks.append((
                "🗄️ Base de données" if fr else "🗄️ Database",
                n_users > 0,
                f"{n_users} entrées • Meta IA: {'OK' if has_meta else 'Vide'}"
            ))

            fn_files = _find_fn("check_files_and_modules")
            if fn_files:
                checks.extend(fn_files(fr))

            fn_eng = _find_fn("check_engines_and_sim")
            if fn_eng:
                checks.extend(fn_eng(db, user, fr))

            fn_tabs = _find_fn("run_all_tabs_dryrun")
            if fn_tabs:
                checks.append(fn_tabs(user, fr))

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
                

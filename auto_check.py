import io, time, importlib, pkgutil
from PIL import Image, ImageDraw
import streamlit as st
import onglets
from database import load_db
from check_tests import check_files_and_modules, check_engines_and_sim
from check_tabs import run_all_tabs_dryrun
from i18n import get_lang

def _check_kelly_math(fr: bool) -> tuple:
    try:
        from ana_view import calc_weighted_kelly
        # Cote 1.30 (< 1.40, sans plancher), Proba 82%, Cote juste 1.22, Edge +6.56%, Cap 100€, Risque 5%
        mise, mkt_ratio, eff = calc_weighted_kelly(100.0, 5.0, 1.0, 82.0, 1.22, 1.30, 6.56, False)
        ok = (mise > 0.0) and (abs(mkt_ratio - (1.22 / 1.30)) < 0.01) and (eff == 0.5)
        detail = f"Cote 1.30 (sans plancher) → Mise {mise:.2f} € • Align. {mkt_ratio*100:.0f}%"
        return ("💎 Kelly Pondéré & Sans Plancher" if fr else "💎 Weighted Kelly & No Floor", ok, detail)
    except Exception as e:
        return ("💎 Kelly Pondéré & Sans Plancher" if fr else "💎 Weighted Kelly & No Floor", False, str(e))

def _check_ocr_pipeline(fr: bool) -> tuple:
    try:
        from ocr_cotes import scan_bookmaker_image
    except Exception as e:
        return ("📸 OCR & Remplissage Auto", False, f"Import ocr_cotes impossible : {e}")

    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    if not api_key:
        return ("📸 OCR & Remplissage Auto", False, "GEMINI_API_KEY absente dans Secrets")

    try:
        im = Image.new("RGB", (420, 140), color=(25, 30, 40))
        d = ImageDraw.Draw(im)
        d.text((15, 15), "Ligue des Champions - 08/12 21:00", fill=(255, 255, 255))
        d.text((15, 50), "AEK Athenes - Galatasaray", fill=(255, 255, 255))
        d.text((15, 90), "1: 2.48   N: 3.55   2: 2.82", fill=(255, 220, 100))
        buf = io.BytesIO()
        im.save(buf, format="PNG")

        t0 = time.time()
        res = scan_bookmaker_image(buf.getvalue(), "image/png")
        dt = round(time.time() - t0, 2)

        if res.get("err"):
            return ("📸 OCR & Remplissage Auto", False, f"Échec Gemini ({dt}s) : {res['err']}")

        lig = res.get("ligue") or "?"
        hl = res.get("home_ligue") or "Aucune"
        al = res.get("away_ligue") or "Aucune"
        c_ok = (res.get("c1") == 2.48 and res.get("cn") == 3.55 and res.get("c2") == 2.82)
        detail = f"OK ({dt}s) • Ligue: {lig} | L1: {hl} | L2: {al} | Cotes: {res.get('c1')}/{res.get('cn')}/{res.get('c2')}"
        return ("📸 OCR & Remplissage Auto", c_ok, detail)
    except Exception as e:
        return ("📸 OCR & Remplissage Auto", False, f"Erreur exécution Vision : {e}")

def _run_tabs_selftests(db: dict, user: str, fr: bool, bar=None) -> list:
    results = []
    mods = [m for _, m, _ in sorted(pkgutil.iter_modules(onglets.__path__)) if m not in ("panier_actions", "panier_clean", "bt_core")]
    total = max(1, len(mods))
    for i, mod_name in enumerate(mods):
        if bar:
            pct = int(68 + (i / total) * 20)
            bar.progress(pct / 100, text=f"🛡️ {pct}% • Self-Test : {mod_name}..." if fr else f"🛡️ {pct}% • Self-Test: {mod_name}...")
        try:
            mod = importlib.import_module(f"onglets.{mod_name}")
            fn = getattr(mod, "selftest", None)
            if callable(fn):
                res = fn(db, user, fr)
                results.extend(res if isinstance(res, list) else ([res] if isinstance(res, tuple) else []))
        except Exception as e:
            results.append((f"🧩 SelfTest {mod_name}", False, str(e)))
    return results

def run_full_autocheck(user: str = "", bar=None):
    fr = (get_lang() == "fr")
    results, t0 = [], time.time()
    if bar: bar.progress(0.10, text="🗄️ 10% • Base de données..." if fr else "🗄️ 10% • Database...")
    try:
        db = load_db()
        ok_db = isinstance(db, dict) and len(db) > 0
        meta_ok = isinstance(db.get("_v4_meta"), dict) if ok_db else False
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", ok_db, f"{len(db)} entrées • Meta IA: {'OK' if meta_ok else 'Vide'}"))
    except Exception as e:
        db = {}
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", False, str(e)))

    if bar: bar.progress(0.25, text="🧩 25% • Intégrité des fichiers & modules..." if fr else "🧩 25% • Files & modules integrity...")
    try: results.extend(check_files_and_modules(fr))
    except Exception as e: results.append(("🧩 Onglets & Fichiers", False, str(e)))

    if bar: bar.progress(0.42, text="🧪 42% • Exécution à blanc des 9 onglets..." if fr else "🧪 42% • Dry-run of all 9 tabs...")
    st.session_state["_in_dryrun"] = True
    try: results.append(run_all_tabs_dryrun(user, fr))
    except Exception as e: results.append(("🧪 Exécution des 9 onglets", False, str(e)))
    finally: st.session_state.pop("_in_dryrun", None)

    if bar: bar.progress(0.58, text="🧠 58% • Simulation pari, Kelly & 8 IA..." if fr else "🧠 58% • Bet dry-run, Kelly & 8 AIs...")
    try: results.extend(check_engines_and_sim(db, user, fr))
    except Exception as e: results.append(("🧠 Moteurs & Simulation", False, str(e)))
    results.append(_check_kelly_math(fr))

    try: results.extend(_run_tabs_selftests(db, user, fr, bar))
    except Exception as e: results.append(("🛡️ Self-Tests Onglets", False, str(e)))

    if bar: bar.progress(0.89, text="📸 89% • Test OCR Vision & Remplissage..." if fr else "📸 89% • OCR Vision & Auto-fill test...")
    try: results.append(_check_ocr_pipeline(fr))
    except Exception as e: results.append(("📸 OCR & Remplissage Auto", False, str(e)))

    if bar: bar.progress(0.95, text="🏆 95% • Hall of Fame & Auto-Train..." if fr else "🏆 95% • Hall of Fame & Auto-Train...")
    active_w = sum(1 for k, v in (db or {}).items() if k != "_v4_meta" and isinstance(v, dict) and v.get("paris"))
    results.append(("🏆 Hall of Fame Hebdo" if fr else "🏆 Weekly Hall of Fame", True, f"{active_w} joueur(s) actifs"))

    t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
    has_logs = isinstance(t_logs, list) and len(t_logs) > 0
    results.append(("🧬 Auto-Train Nocturne" if fr else "🧬 Nightly Auto-Train", has_logs, f"{t_logs[0].get('date', '—')} ({len(t_logs)} cycles)" if has_logs else "Aucun log"))
    if bar:
        bar.progress(1.0, text=f"✅ 100% • {sum(r[1] for r in results)}/{len(results)} contrôles validés !" if fr else f"✅ 100% • {sum(r[1] for r in results)}/{len(results)} checks passed!")
    return results, round(time.time() - t0, 2)

def render_autocheck_panel(user: str = ""):
    if st.session_state.get("_in_dryrun"): return
    fr = (get_lang() == "fr")
    with st.expander("🩺 Diagnostic & Auto-Check Système (Admin)" if fr else "🩺 System Health & Auto-Check (Admin)", expanded=False):
        st.caption("Contrôle auto-découverte : base, fichiers, 9 onglets, self-tests par onglet, 8 IA, Kelly, OCR et Auto-Train." if fr else "Auto-discovery check: DB, files, 9 tabs, per-tab self-tests, 8 AIs, Kelly, OCR & Auto-Train.")
        clicked = st.button("▶️ Lancer l'Auto-Check complet" if fr else "▶️ Run Full Auto-Check", type="primary", use_container_width=True, key="btn_run_autocheck")
        bar_slot = st.empty()
        if clicked:
            bar = bar_slot.progress(0.02, text="⏳ 2% • Initialisation..." if fr else "⏳ 2% • Initializing...")
            res, dt = run_full_autocheck(user, bar)
            all_ok = all(r[1] for r in res)
            (st.success if all_ok else st.error)(f"{'✅ 100 % opérationnel' if all_ok else '⚠️ Anomalie détectée'} ({sum(r[1] for r in res)}/{len(res)} en {dt}s)")
            for name, ok, detail in res:
                st.markdown(f"{'✅' if ok else '❌'} **{name}** : `{detail}`")

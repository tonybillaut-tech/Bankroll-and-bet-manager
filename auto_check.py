import io, time, importlib, pkgutil, requests
from PIL import Image, ImageDraw
import streamlit as st
import onglets
from database import load_db
from check_tests import check_files_and_modules, check_engines_and_sim
from check_tabs import run_all_tabs_dryrun
from i18n import get_lang

def _check_api_keys(fr: bool) -> tuple:
    label = "🔑 Clés API & Secrets" if fr else "🔑 API Keys & Secrets"
    cles = {
        "Gemini": str(st.secrets.get("GEMINI_API_KEY", "")).strip(),
        "FD": str(st.secrets.get("FD_TOKEN", "")).strip(),
        "Odds": str(st.secrets.get("ODDS_API_KEY", "")).strip(),
        "Supabase": str(st.secrets.get("SUPABASE_KEY", "")).strip(),
        "GitHub": str(st.secrets.get("GH_TOKEN", "")).strip(),
    }
    manquantes = [k for k, v in cles.items() if not v]
    if manquantes:
        return (label, False, f"Manquante(s) : {', '.join(manquantes)}")

    res, ok = [], True

    gk = cles["Gemini"]
    ep = (
        "https://googleapis.com"
        if gk.startswith("AQ.")
        else "https://googleapis.com"
    )
    try:
        r = requests.post(f"{ep}?key={gk}", json={"contents": [{"role": "user", "parts": [{"text": "OK"}]}]}, timeout=10)
        res.append("Gemini OK" if r.status_code == 200 else f"Gemini ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("Gemini (Timeout)")

    try:
        r = requests.get("https://football-data.org", headers={"X-Auth-Token": cles["FD"]}, timeout=8)
        res.append("FD OK" if r.status_code == 200 else f"FD ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("FD (Timeout)")

    try:
        r = requests.get(f"https://the-odds-api.com{cles['Odds']}", timeout=8)
        res.append("Odds OK" if r.status_code == 200 else f"Odds ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("Odds (Timeout)")

    try:
        r = requests.get("https://github.com", headers={"Authorization": f"Bearer {cles['GitHub']}"}, timeout=8)
        res.append("GH OK" if r.status_code == 200 else f"GH ({r.status_code})")
        if r.status_code != 200: ok = False
    except Exception:
        ok = False; res.append("GH (Timeout)")

    supa_id = str(st.secrets.get("SUPABASE_ID", "")).strip()
    if supa_id and cles["Supabase"].startswith("eyJ"):
        res.append("Supabase OK")
    else:
        ok = False; res.append("Supabase (Format)")

    return (label, ok, " • ".join(res))

def _check_kelly_math(fr: bool) -> tuple:
    try:
        from ana_view import calc_weighted_kelly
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

def _run_tabs_selftests(db: dict, user: str, fr: bool, bar=None, live_box=None) -> list:
    results = []
    mods = [m for _, m, _ in sorted(pkgutil.iter_modules(onglets.__path__)) if m not in ("panier_actions", "panier_clean", "bt_core")]
    total = max(1, len(mods))
    for i, mod_name in enumerate(mods):
        pct = int(68 + (i / total) * 20)
        msg = f"🛡️ {pct}% • Self-Test : {mod_name}..." if fr else f"🛡️ {pct}% • Self-Test: {mod_name}..."
        if bar: bar.progress(pct / 100, text=msg)
        if live_box: live_box.info(msg)
        try:
            mod = importlib.import_module(f"onglets.{mod_name}")
            fn = getattr(mod, "selftest", None)
            if callable(fn):
                res = fn(db, user, fr)
                results.extend(res if isinstance(res, list) else ([res] if isinstance(res, tuple) else []))
        except Exception as e:
            results.append((f"🧩 SelfTest {mod_name}", False, str(e)))
    return results

def run_full_autocheck(user: str = "", bar=None, live_box=None):
    fr = (get_lang() == "fr")
    results, t0 = [], time.time()

    def _step(p: float, txt: str):
        if bar: bar.progress(p, text=txt)
        if live_box: live_box.info(txt)

    _step(0.05, "🔑 5% • Vérification des clés API & Secrets..." if fr else "🔑 5% • Checking API keys & Secrets...")
    try: results.append(_check_api_keys(fr))
    except Exception as e: results.append(("🔑 Clés API & Secrets" if fr else "🔑 API Keys & Secrets", False, str(e)))

    _step(0.12, "🗄️ 12% • Contrôle de la base de données..." if fr else "🗄️ 12% • Checking database...")
    try:
        db = load_db()
        ok_db = isinstance(db, dict) and len(db) > 0
        meta_ok = isinstance(db.get("_v4_meta"), dict) if ok_db else False
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", ok_db, f"{len(db)} entrées • Meta IA: {'OK' if meta_ok else 'Vide'}"))
    except Exception as e:
        db = {}
        results.append(("🗄️ Base de données" if fr else "🗄️ Database", False, str(e)))

    _step(0.25, "🧩 25% • Intégrité des fichiers & modules..." if fr else "🧩 25% • Files & modules integrity...")
    try: results.extend(check_files_and_modules(fr))
    except Exception as e: results.append(("🧩 Onglets & Fichiers", False, str(e)))

    _step(0.42, "🧪 42% • Exécution à blanc des 10 onglets..." if fr else "🧪 42% • Dry-run of all 10 tabs...")
    st.session_state["_in_dryrun"] = True
    try: results.append(run_all_tabs_dryrun(user, fr))
    except Exception as e: results.append(("🧪 Exécution des 10 onglets", False, str(e)))
    finally: st.session_state.pop("_in_dryrun", None)

    _step(0.58, "🧠 58% • Simulation pari, Kelly & 8 moteurs IA..." if fr else "🧠 58% • Bet dry-run, Kelly & 8 AI engines...")
    try: results.extend(check_engines_and_sim(db, user, fr))
    except Exception as e: results.append(("🧠 Moteurs & Simulation", False, str(e)))
    results.append(_check_kelly_math(fr))

    try: results.extend(_run_tabs_selftests(db, user, fr, bar, live_box))
    except Exception as e: results.append(("🛡️ Self-Tests Onglets", False, str(e)))

    _step(0.89, "📸 89% • Test OCR Vision & Remplissage..." if fr else "📸 89% • OCR Vision & Auto-fill test...")
    try: results.append(_check_ocr_pipeline(fr))
    except Exception as e: results.append(("📸 OCR & Remplissage Auto", False, str(e)))

    _step(0.95, "🏆 95% • Hall of Fame & Auto-Train..." if fr else "🏆 95% • Hall of Fame & Auto-Train...")
    active_w = sum(1 for k, v in (db or {}).items() if k != "_v4_meta" and isinstance(v, dict) and v.get("paris"))
    results.append(("🏆 Hall of Fame Hebdo" if fr else "🏆 Weekly Hall of Fame", True, f"{active_w} joueur(s) actifs"))

    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    t_hist = meta.get("_train_logs") if isinstance(meta.get("_train_logs"), list) else meta.get("_train_history")
    has_hist = isinstance(t_hist, list) and len(t_hist) > 0
    detail_train = f"{t_hist[0].get('date', '—')} ({len(t_hist)} runs)" if has_hist else "Aucun run enregistré"
    results.append(("🧬 Auto-Train Nocturne" if fr else "🧬 Nightly Auto-Train", has_hist, detail_train))

    done_txt = f"✅ 100% • {sum(r[1] for r in results)}/{len(results)} contrôles validés !" if fr else f"✅ 100% • {sum(r[1] for r in results)}/{len(results)} checks passed!"
    if bar: bar.progress(1.0, text=done_txt)
    if live_box: live_box.empty()
    return results, round(time.time() - t0, 2)

def render_autocheck_panel(user: str = ""):
    if st.session_state.get("_in_dryrun"): return
    fr = (get_lang() == "fr")
    st.markdown("""<style>
    div[data-testid="stProgress"] > div > div { background-color: rgba(255,255,255,0.12) !important; height: 12px !important; border-radius: 6px !important; }
    div[data-testid="stProgress"] > div > div > div { background: linear-gradient(90deg, #f59e0b, #10b981) !important; border-radius: 6px !important; }
    </style>""", unsafe_allow_html=True)

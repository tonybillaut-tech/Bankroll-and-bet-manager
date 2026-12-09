import base64, hashlib, io, json, re, time, socket, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image
import streamlit as st
from moteur import CHAMPIONNATS
from database import load_db, save_db

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

requests.packages.urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET

def _shrink_image(img_bytes: bytes):
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    if max(im.size) > 520:
        im.thumbnail((520, 520))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=55, optimize=True)
    return buf.getvalue(), "image/jpeg"

def _format_kickoff(raw_ko: str) -> str:
    s = str(raw_ko or "").strip()
    if not s or s.lower() in ("null", "none", "n/a"):
        return ""
    now_p, low = datetime.now(ZoneInfo("Europe/Paris")), s.lower().replace("h", ":")
    mt = re.search(r"(\d{1,2}:\d{2})", low)
    t_str = mt.group(1) if mt else ""
    md = re.search(r"(\d{1,2})[/\-.](\d{1,2})", low)
    if md:
        return f"{int(md.group(1)):02d}/{int(md.group(2)):02d} {t_str}".strip()
    if any(w in low for w in ("demain", "tomorrow", "manana")):
        return f"{(now_p + timedelta(days=1)).strftime('%d/%m')} {t_str}".strip()
    return f"{now_p.strftime('%d/%m')} {t_str}" if t_str else s

def _match_league(raw_val: str, cutoff: float = 0.55):
    val = str(raw_val or "").strip()
    if not val or val.lower() in ("null", "none"):
        return None
    ligues = list(CHAMPIONNATS.keys())
    vl = re.sub(r"[^\w\s]", "", val).strip().lower()
    for l in ligues:
        ll = re.sub(r"[^\w\s]", "", l).strip().lower()
        if vl and (vl == ll or (len(vl) >= 5 and (vl in ll or ll in vl))):
            return l
    return _best_match(val, ligues, cutoff=cutoff)

def _call_gemini(parts: list) -> dict:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    if not api_key:
        return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}
    ligues_str = ", ".join(CHAMPIONNATS.keys())
    prompt = (
        f'Pari sportif 1N2. Identifie exactement le pays et la compétition affichés (ne devine JAMAIS un pays voisin). '
        f'Si la compétition ou les clubs ne font pas partie des ligues autorisées, mets null. '
        f'JSON strict uniquement : {{"ligue_raw": "pays et compétition réels", "ligue": "nom exact parmi: {ligues_str} ou null", '
        f'"is_cup": false, "home": "équipe domicile complète", "away": "équipe extérieur complète", '
        f'"home_ligue": "championnat national exact du club domicile parmi: {ligues_str} ou null", '
        f'"away_ligue": "championnat national exact du club extérieur parmi: {ligues_str} ou null", '
        f'"kickoff": "date heure ou null", "c1": 2.10, "cn": 3.30, "c2": 3.40}}.'
    )
    payload = {"contents": [{"parts": [{"text": prompt}] + parts}], "generationConfig": {"temperature": 0.0, "maxOutputTokens": 300, "responseMimeType": "application/json", "thinkingConfig": {"thinkingBudget": 0}}}
    models = ["gemini-3.1-flash-lite-preview", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]
    base = "https" + chr(58) + "//generativelanguage" + chr(46) + "googleapis" + chr(46) + "com"
    last_err, r = "", None
    for mod in models:
        try:
            resp = requests.post(f"{base}/v1beta/models/{mod}:generateContent", headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, json=payload, timeout=30)
            if resp.status_code == 200:
                r = resp
                break
            last_err = f"{mod} ({resp.status_code})"
        except Exception as e:
            last_err = f"{mod} (délai dépassé)" if "timed out" in str(e).lower() else str(e)
        time.sleep(0.3)
    if r is None:
        return {"err": f"Erreur réseau Gemini ({last_err})."}
    try:
        txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        m_json = re.search(r"\{.*\}", txt, re.S)
        data = json.loads(m_json.group(0) if m_json else txt)
        lig_raw = str(data.get("ligue_raw") or "").strip()
        lig_match = _match_league(data.get("ligue"), cutoff=0.58)
        home_lig = _match_league(data.get("home_ligue"), cutoff=0.58)
        away_lig = _match_league(data.get("away_ligue"), cutoff=0.58)
        is_cup = bool(data.get("is_cup")) or any(w in lig_raw.lower() for w in ("champions", "europa", "conference", "coupe", "cup", "pokal", "copa", "coppa", "taça"))

        if not lig_match and not (is_cup and home_lig and away_lig):
            det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette compétition"
            return {"err": f"⚠️ {det} indisponible dans les {len(CHAMPIONNATS)} ligues de SmartStake."}

        c1, cn, c2 = float(data.get("c1") or 0), float(data.get("cn") or 0), float(data.get("c2") or 0)
        if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50):
            return {"err": "Cotes 1N2 non détectées clairement."}
        return {
            "ligue": lig_match or home_lig,
            "is_cup": is_cup,
            "home_ligue": home_lig,
            "away_ligue": away_lig,
            "home_raw": str(data.get("home") or "").strip(),
            "away_raw": str(data.get("away") or "").strip(),
            "kickoff": _format_kickoff(data.get("kickoff")),
            "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2)
        }
    except Exception as e:
        return {"err": f"Erreur lecture Gemini : {e}"}

def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    small_bytes, clean_mime = _shrink_image(img_bytes)
    return _call_gemini([{"inline_data": {"mime_type": clean_mime, "data": base64.b64encode(small_bytes).decode("utf-8")}}])

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.58), _best_match(away_raw, eqs, 0.58)

def _auto_update_clv_from_ocr(res_ocr: dict) -> str:
    h_raw = str(res_ocr.get("home_raw") or "").strip()
    a_raw = str(res_ocr.get("away_raw") or "").strip()
    c1, cn, c2 = float(res_ocr.get("c1") or 0), float(res_ocr.get("cn") or 0), float(res_ocr.get("c2") or 0)
    if not (h_raw and a_raw and c1 > 1.0 and cn > 1.0 and c2 > 1.0):
        return ""
    db = load_db()
    if not isinstance(db, dict):
        return ""
    uid = ""
    vu = {k.lower(): k for k in db if k != "_v4_meta"}
    for val in st.session_state.values():
        if isinstance(val, str):
            s = val.strip().lower()
            if s in vu:
                uid = vu[s]
                break
            if f"user_{s}" in vu:
                uid = vu[f"user_{s}"]
                break
    if not uid or not isinstance(db.get(uid), dict):
        return ""
    plist = db[uid].get("paris")
    if not isinstance(plist, list):
        return ""
    updates = []
    for p in plist:
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        if any(k in st_p for k in ("✅", "❌", "Gagné", "Perdu", "Remboursé", "Annulé")):
            continue
        m_clean = re.sub(r"\s*\([^)]*\)\s*$", "", str(p.get("Match", ""))).strip()
        if " vs " not in m_clean:
            continue
        eq_h, eq_a = [x.strip() for x in m_clean.split(" vs ", 1)]
        if not (_best_match(h_raw, [eq_h], 0.58) and _best_match(a_raw, [eq_a], 0.58)):
            continue
        pr = str(p.get("Pronostic", ""))
        c_close = 0.0
        if "DNB" in pr:
            if "(1)" in pr or pr.startswith("1 "):
                c_close = round(c1 * (cn - 1.0) / cn, 2)
            elif "(2)" in pr or pr.startswith("2 "):
                c_close = round(c2 * (cn - 1.0) / cn, 2)
        elif "(1)" in pr:
            c_close = c1
        elif "(N)" in pr:
            c_close = cn
        elif "(2)" in pr:
            c_close = c2
        if c_close > 1.0:
            c_init = float(p.get("Cote_init") or p.get("Cote") or c_close)
            clv = round(((c_init / c_close) - 1.0) * 100.0, 2)
            p["Cote_init"] = round(c_init, 2)
            p["Cote_close"] = round(c_close, 2)
            p["clv_percent"] = clv
            if "Panier" in st_p or "🛒" in st_p:
                p["Cote"] = round(c_close, 2)
                p["Cotes3"] = [c1, cn, c2]
            updates.append(f"{eq_h} vs {eq_a} ({pr}) : {c_init:.2f} → {c_close:.2f} (CLV {clv:+.1f}%)")
    if updates:
        save_db(db)
        return " | ".join(updates)
    return ""

def _apply_ocr_result(res_ocr: dict):
    if res_ocr.get("err"):
        st.session_state["_ocr_msg"] = ("err", res_ocr["err"])
        return
    clv_info = _auto_update_clv_from_ocr(res_ocr)
    lig_det = res_ocr.get("ligue", "")
    is_coupe = bool(res_ocr.get("is_cup")) or any(w in lig_det.lower() for w in ("champions", "europa", "conference", "coupe", "cup"))
    ok_txt = f"{lig_det} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})"
    if clv_info:
        ok_txt += f"\n\n📈 **CLV actualisée automatiquement :** {clv_info}"
    st.session_state["_ocr_msg"] = ("ok", ok_txt)
    st.session_state.pop("last_ana", None)
    st.session_state.pop("last_cup", None)
    if lig_det:
        st.session_state["a_lig"] = lig_det
    if is_coupe:
        if res_ocr.get("home_ligue"):
            st.session_state["a_cup_l1"] = res_ocr["home_ligue"]
        if res_ocr.get("away_ligue"):
            st.session_state["a_cup_l2"] = res_ocr["away_ligue"]
        st.session_state["tgl_cup"] = True
    else:
        st.session_state["tgl_cup"] = False
    st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
    st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
    c1, cn, c2 = float(res_ocr["c1"]), float(res_ocr["cn"]), float(res_ocr["c2"])

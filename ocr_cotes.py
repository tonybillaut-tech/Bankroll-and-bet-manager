import base64, hashlib, io, json, re, time, socket, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image
import streamlit as st
from moteur import CHAMPIONNATS
from clv_bookmaker import auto_update_clv_from_ocr

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

requests.packages.urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET

def _shrink_image(img_bytes: bytes):
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    if max(im.size) > 520: im.thumbnail((520, 520))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=55, optimize=True)
    return buf.getvalue(), "image/jpeg"

def _format_kickoff(raw_ko: str) -> str:
    s = str(raw_ko or "").strip()
    if not s or s.lower() in ("null", "none", "n/a"): return ""
    now_p, low = datetime.now(ZoneInfo("Europe/Paris")), s.lower().replace("h", ":")
    mt = re.search(r"(\d{1,2}:\d{2})", low)
    t_str = mt.group(1) if mt else ""
    md = re.search(r"(\d{1,2})[/\-.](\d{1,2})", low)
    if md: return f"{int(md.group(1)):02d}/{int(md.group(2)):02d} {t_str}".strip()
    if any(w in low for w in ("demain", "tomorrow", "manana")): return f"{(now_p + timedelta(days=1)).strftime('%d/%m')} {t_str}".strip()
    return f"{now_p.strftime('%d/%m')} {t_str}" if t_str else s

def _match_league(raw_val: str, cutoff: float = 0.55):
    val = str(raw_val or "").strip()
    if not val or val.lower() in ("null", "none"): return None
    ligues = list(CHAMPIONNATS.keys())
    vl = re.sub(r"[^\w\s]", "", val).strip().lower()
    for l in ligues:
        ll = re.sub(r"[^\w\s]", "", l).strip().lower()
        if vl and (vl == ll or (len(vl) >= 5 and (vl in ll or ll in vl))): return l
    return _best_match(val, ligues, cutoff=cutoff)

def _call_gemini(parts: list) -> dict:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    if not api_key: return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}
    ligues_str = ", ".join(CHAMPIONNATS.keys())
    prompt = f'Pari sportif 1N2. Identifie exactement le pays et la compétition affichés. Si hors ligues autorisées, mets null. JSON strict : {{"ligue_raw": "pays et compétition", "ligue": "nom exact parmi: {ligues_str} ou null", "is_cup": false, "home": "domicile", "away": "extérieur", "home_ligue": "ligue domicile ou null", "away_ligue": "ligue extérieur ou null", "kickoff": "date heure ou null", "c1": 2.10, "cn": 3.30, "c2": 3.40}}.'
    payload = {"contents": [{"parts": [{"text": prompt}] + parts}], "generationConfig": {"temperature": 0.0, "maxOutputTokens": 2500, "responseMimeType": "application/json"}}
    models = ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash-lite"]
    base = "https://googleapis.com"
    last_err, r = "", None
    for mod in models:
        try:
            resp = requests.post(f"{base}/v1beta/models/{mod}:generateContent", headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, json=payload, timeout=30)
            if resp.status_code == 200: r = resp; break
            last_err = f"{mod} ({resp.status_code})"
        except Exception as e:
            last_err = f"{mod} (délai dépassé)" if "timed out" in str(e).lower() else str(e)
        time.sleep(0.2)
    if r is None:
        try:
            m_resp = requests.get(f"{base}/v1beta/models", headers={"x-goog-api-key": api_key}, timeout=15)
            if m_resp.status_code == 200:
                skip = ("image", "tts", "live", "audio", "embedding", "aqa", "imagen", "veo", "nano", "lyria", "robotics", "pro")
                avail = [m["name"].replace("models/", "") for m in m_resp.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", []) and "gemini" in m["name"].lower() and not any(s in m["name"].lower() for s in skip)]
                for mod in avail[:5]:
                    resp = requests.post(f"{base}/v1beta/models/{mod}:generateContent", headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, json=payload, timeout=30)
                    if resp.status_code == 200: r = resp; break
                    last_err = f"{mod} ({resp.status_code})"
            else:
                last_err = f"ListModels ({m_resp.status_code})"
        except Exception as e:
            last_err = f"ListModels ({e})"
    if r is None: return {"err": f"Erreur réseau Gemini ({last_err})."}
    try:
        cand = r.json()["candidates"][0]
        res_parts = cand.get("content", {}).get("parts", [])
        txt = "".join(p.get("text", "") for p in res_parts if not p.get("thought")) or "".join(p.get("text", "") for p in res_parts)
        m_json = re.search(r"\{.*\}", txt, re.S)
        if not m_json: return {"err": f"Réponse vide ({cand.get('finishReason', 'OK')}) : {txt[:80]}"}
        data = json.loads(m_json.group(0))
        lig_raw = str(data.get("ligue_raw") or "").strip()
        lig_match = _match_league(data.get("ligue"), cutoff=0.58)
        home_lig = _match_league(data.get("home_ligue"), cutoff=0.58)
        away_lig = _match_league(data.get("away_ligue"), cutoff=0.58)
        is_cup = bool(data.get("is_cup")) or any(w in lig_raw.lower() for w in ("champions", "europa", "conference", "coupe", "cup", "pokal", "copa", "coppa", "taça"))
        if not lig_match and not (is_cup and home_lig and away_lig):
            det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette compétition"
            return {"err": f"⚠️ {det} indisponible dans les {len(CHAMPIONNATS)} ligues de SmartStake."}
        c1, cn, c2 = float(data.get("c1") or 0), float(data.get("cn") or 0), float(data.get("c2") or 0)
        if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50): return {"err": "Cotes 1N2 non détectées clairement."}
        return {"ligue": lig_match or home_lig, "is_cup": is_cup, "home_ligue": home_lig, "away_ligue": away_lig, "home_raw": str(data.get("home") or "").strip(), "away_raw": str(data.get("away") or "").strip(), "kickoff": _format_kickoff(data.get("kickoff")), "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2)}
    except Exception as e:
        return {"err": f"Erreur lecture Gemini : {e}"}

def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    small_bytes, clean_mime = _shrink_image(img_bytes)
    return _call_gemini([{"inline_data": {"mime_type": clean_mime, "data": base64.b64encode(small_bytes).decode("utf-8")}}])

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.58), _best_match(away_raw, eqs, 0.58)

def _apply_ocr_result(res_ocr: dict):
    if res_ocr.get("err"): st.session_state["_ocr_msg"] = ("err", res_ocr["err"]); return
    clv_info = auto_update_clv_from_ocr(res_ocr)
    lig_det = res_ocr.get("ligue", "")
    is_coupe = bool(res_ocr.get("is_cup")) or any(w in lig_det.lower() for w in ("champions", "europa", "conference", "coupe", "cup"))
    ok_txt = f"{lig_det} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})"
    if clv_info: ok_txt += f"\n\n📈 **CLV actualisée :** {clv_info}"
    st.session_state["_ocr_msg"] = ("ok", ok_txt)
    st.session_state.pop("last_ana", None); st.session_state.pop("last_cup", None)
    if lig_det: st.session_state["a_lig"] = lig_det
    if is_coupe:
        if res_ocr.get("home_ligue"): st.session_state["a_cup_l1"] = res_ocr["home_ligue"]
        if res_ocr.get("away_ligue"): st.session_state["a_cup_l2"] = res_ocr["away_ligue"]
        st.session_state["tgl_cup"] = True
    else: st.session_state["tgl_cup"] = False
    st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
    st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
    c1, cn, c2 = float(res_ocr["c1"]), float(res_ocr["cn"]), float(res_ocr["c2"])
    st.session_state["_keep_cotes"] = (c1, cn, c2)
    st.session_state["cup_c1"], st.session_state["cup_cn"], st.session_state["cup_c2"] = c1, cn, c2
    st.rerun()

def render_ocr_box(fr: bool):
    cap_img = st.file_uploader("📸 Import express par capture bookmaker" if fr else "📸 Express fill via screenshot", key="ocr_img_up")
    if cap_img is not None:
        raw = cap_img.getvalue()
        sig = hashlib.md5(raw).hexdigest()
        if st.session_state.get("_last_ocr_sig") != sig:
            st.session_state["_last_ocr_sig"] = sig
            bar = st.progress(40, text="🤖 Analyse IA Vision..." if fr else "🤖 AI Vision reading...")
            res_ocr = scan_bookmaker_image(raw, cap_img.type or "image/jpeg")
            bar.empty(); _apply_ocr_result(res_ocr)
    c_txt, c_btn = st.columns((3, 1))
    raw_txt = c_txt.text_input("📋 Ou colle le texte du match" if fr else "📋 Or paste match text", key="ocr_txt_in", label_visibility="collapsed", placeholder="📋 Colle match + cotes" if fr else "📋 Paste match + odds")
    if c_btn.button("⚡ Remplir" if fr else "⚡ Fill", key="ocr_txt_go", use_container_width=True) and raw_txt.strip():
        bar = st.progress(40, text="🤖 Lecture IA..." if fr else "🤖 AI parsing...")
        res_ocr = _call_gemini([{"text": f"Texte bookmaker : {raw_txt.strip()}"}])
        bar.empty(); _apply_ocr_result(res_ocr)
    msg = st.session_state.get("_ocr_msg")
    if isinstance(msg, tuple):
        if msg[0] == "err":
            st.error(msg[1])
            if st.button("🔄 Réessayer" if fr else "🔄 Retry", key="ocr_retry_btn", type="primary", use_container_width=True):
                st.session_state.pop("_last_ocr_sig", None); st.session_state.pop("_ocr_msg", None); st.rerun()
        else: st.info(f"📋 {msg[1]}")

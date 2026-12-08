import base64, hashlib, io, json, re, time, socket, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image
import streamlit as st
import streamlit.components.v1 as components
from moteur import CHAMPIONNATS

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

def _match_league(raw_val: str, cutoff: float = 0.40):
    val = str(raw_val or "").strip()
    if not val or val.lower() in ("null", "none"): return None
    ligues = list(CHAMPIONNATS.keys())
    vl = re.sub(r"[^\w\s]", "", val).strip().lower()
    for l in ligues:
        ll = re.sub(r"[^\w\s]", "", l).strip().lower()
        if vl and (vl in ll or ll in vl): return l
    return _best_match(val, ligues, cutoff=cutoff)

def _call_gemini(parts: list) -> dict:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    if not api_key: return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}
    ligues_str = ", ".join(CHAMPIONNATS.keys())
    prompt = f'Pari sportif 1N2. Déduis aussi le championnat national D1 de chaque club. JSON strict uniquement : {{"ligue_raw": "pays et compétition", "ligue": "nom exact parmi: {ligues_str} ou null", "home": "équipe domicile complète", "away": "équipe extérieur complète", "home_ligue": "championnat national du club domicile parmi: {ligues_str}", "away_ligue": "championnat national du club extérieur parmi: {ligues_str}", "kickoff": "date heure ou null", "c1": 2.10, "cn": 3.30, "c2": 3.40}}.'
    payload = {"contents": [{"parts": [{"text": prompt}] + parts}], "generationConfig": {"temperature": 0.0, "maxOutputTokens": 280, "responseMimeType": "application/json", "thinkingConfig": {"thinkingBudget": 0}}}
    models = ["gemini-3.1-flash-lite-preview", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]
    base = "https" + chr(58) + "//https://googleapis.com"
    last_err, r = "", None
    for mod in models:
        try:
            resp = requests.post(f"{base}/v1beta/models/{mod}:generateContent", headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, json=payload, timeout=30)
            if resp.status_code == 200: r = resp; break
            last_err = f"{mod} ({resp.status_code})"
        except Exception as e:
            last_err = f"{mod} (délai dépassé)" if "timed out" in str(e).lower() else str(e)
        time.sleep(0.3)
    if r is None: return {"err": f"Erreur réseau Gemini ({last_err})."}
    try:
        txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        m_json = re.search(r"\{.*\}", txt, re.S)
        data = json.loads(m_json.group(0) if m_json else txt)
        lig_raw = str(data.get("ligue_raw") or "").strip()
        lig_match = _match_league(data.get("ligue"), cutoff=0.50)
        home_lig = _match_league(data.get("home_ligue"), cutoff=0.40)
        away_lig = _match_league(data.get("away_ligue"), cutoff=0.40)
        if not lig_match and not (home_lig and away_lig):
            det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette compétition"
            return {"err": f"⚠️ {det} indisponible dans les 37 ligues de SmartStake."}
        c1, cn, c2 = float(data.get("c1") or 0), float(data.get("cn") or 0), float(data.get("c2") or 0)
        if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50): return {"err": "Cotes 1N2 non détectées clairement."}
        return {"ligue": lig_match or home_lig, "home_ligue": home_lig, "away_ligue": away_lig, "home_raw": str(data.get("home") or "").strip(), "away_raw": str(data.get("away") or "").strip(), "kickoff": _format_kickoff(data.get("kickoff")), "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2)}
    except Exception as e:
        return {"err": f"Erreur lecture Gemini : {e}"}

def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    small_bytes, clean_mime = _shrink_image(img_bytes)
    return _call_gemini([{"inline_data": {"mime_type": clean_mime, "data": base64.b64encode(small_bytes).decode("utf-8")}}])

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.58), _best_match(away_raw, eqs, 0.58)

def _apply_ocr_result(res_ocr: dict):
    if res_ocr.get("err"):
        st.session_state["_ocr_msg"] = ("err", res_ocr["err"])
        return
    lig_det = res_ocr.get("ligue", "")
    is_coupe = any(w in lig_det.lower() for w in ("champions", "europa", "conference", "coupe", "cup"))
    st.session_state["_ocr_msg"] = ("ok", f"{lig_det} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})")
    st.session_state.pop("last_ana", None)
    st.session_state.pop("last_cup", None)
    if lig_det: st.session_state["a_lig"] = lig_det
    if res_ocr.get("home_ligue"): st.session_state["a_cup_l1"] = res_ocr["home_ligue"]
    if res_ocr.get("away_ligue"): st.session_state["a_cup_l2"] = res_ocr["away_ligue"]
    st.session_state["_ocr_force_cup"] = is_coupe
    st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
    st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
    c1, cn, c2 = float(res_ocr["c1"]), float(res_ocr["cn"]), float(res_ocr["c2"])
    st.session_state["_keep_cotes"] = (c1, cn, c2)
    st.session_state["cup_c1"], st.session_state["cup_cn"], st.session_state["cup_c2"] = c1, cn, c2
    st.rerun()

def render_ocr_box(fr: bool):
    # 1. Traitement automatique si une image compressée est arrivée via URL (contournement mobile)
    qp_img = st.query_params.get("ocr_b64", "")
    if qp_img:
        st.query_params.clear()
        bar = st.progress(30, text="🤖 Lecture IA de la capture..." if fr else "🤖 AI reading screenshot...")
        res_ocr = _call_gemini([{"inline_data": {"mime_type": "image/jpeg", "data": qp_img}}])
        bar.empty()
        _apply_ocr_result(res_ocr)

    # 2. Bouton mobile natif (compresse en JPEG 420px et recharge via URL sans dépendre de /_stcore/upload_file)
    btn_txt = "📸 Importer une capture bookmaker" if fr else "📸 Import bookmaker screenshot"
    html_up = '<label for="nat_up" style="display:block;width:100%;box-sizing:border-box;text-align:center;background:#1e293b;color:#f8fafc;border:1px solid #3b82f6;border-radius:8px;padding:11px;font-family:sans-serif;font-size:15px;font-weight:600;cursor:pointer;">' + btn_txt + '</label><input id="nat_up" type="file" accept="image/*" style="display:none;"><script>document.getElementById("nat_up").addEventListener("change",function(e){const f=e.target.files[0];if(!f)return;const r=new FileReader();r.onload=function(ev){const img=new Image();img.onload=function(){const c=document.createElement("canvas");const m=420;let w=img.width,h=img.height;if(Math.max(w,h)>m){if(w>h){h=Math.round(h*m/w);w=m;}else{w=Math.round(w*m/h);h=m;}}c.width=w;c.height=h;c.getContext("2d").drawImage(img,0,0,w,h);const b64=c.toDataURL("image/jpeg",0.50).split(",")[1];const u=new URL(window.parent.location.href);u.searchParams.set("ocr_b64",b64);window.parent.location.href=u.toString();};img.src=ev.target.result;};r.readAsDataURL(f);});</script>'
    components.html(html_up, height=50)

    c_txt, c_btn = st.columns((3, 1))
    raw_txt = c_txt.text_input("📋 Ou colle le texte du match" if fr else "📋 Or paste match text", key="ocr_txt_in", label_visibility="collapsed", placeholder="📋 Colle match + cotes (ex: Real - Barça 2.10 3.40 3.20)" if fr else "📋 Paste match + odds")
    if c_btn.button("⚡ Remplir" if fr else "⚡ Fill", key="ocr_txt_go", use_container_width=True) and raw_txt.strip():
        bar = st.progress(30, text="🤖 Lecture IA..." if fr else "🤖 AI parsing...")
        res_ocr = _call_gemini([{"text": f"Texte bookmaker : {raw_txt.strip()}"}])
        bar.empty()
        _apply_ocr_result(res_ocr)

    msg = st.session_state.get("_ocr_msg")
    if isinstance(msg, tuple):
        if msg[0] == "err":
            st.error(msg[1])
            if st.button("🔄 Réessayer" if fr else "🔄 Retry", key="ocr_retry_btn", type="primary", use_container_width=True):
                st.session_state.pop("_ocr_msg", None)
                st.rerun()
        else:
            st.info(f"📋 {msg[1]}")
        

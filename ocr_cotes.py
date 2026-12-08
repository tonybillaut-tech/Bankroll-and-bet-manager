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


def _match_league(raw_val: str, cutoff: float = 0.40) -> str | None:
    val = str(raw_val or "").strip()
    if not val or val.lower() in ("null", "none"):
        return None
    ligues = list(CHAMPIONNATS.keys())
    vl = re.sub(r"[^\w\s]", "", val).strip().lower()
    for l in ligues:
        ll = re.sub(r"[^\w\s]", "", l).strip().lower()
        if vl and (vl in ll or ll in vl):
            return l
    return _best_match(val, ligues, cutoff=cutoff)


def _call_gemini(parts: list) -> dict:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    if not api_key:
        return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}
    ligues_str = ", ".join(CHAMPIONNATS.keys())
    prompt = (
        "Pari sportif 1N2. Déduis aussi le championnat national D1 de chaque club. JSON strict uniquement : "
        f'{{"ligue_raw": "pays et compétition", "ligue": "nom exact parmi: {ligues_str} ou null", '
        '"home": "équipe domicile complète", "away": "équipe extérieur complète", '
        f'"home_ligue": "championnat national du club domicile parmi: {ligues_str}", '
        f'"away_ligue": "championnat national du club extérieur parmi: {ligues_str}", '
        '"kickoff": "date heure ou null", "c1": 2.10, "cn": 3.30, "c2": 3.40}.'
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}] + parts}],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 280,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    models = ["gemini-3.1-flash-lite-preview", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]
    base = "".join(["https", "://", "generativelanguage", ".", "googleapis", ".", "com"])
    last_err = ""
    r = None
    for mod in models:
        try:
            url = f"{base}/v1beta/models/{mod}:generateContent"
            resp = requests.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
                timeout=30,
            )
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
        lig_match = _match_league(data.get("ligue"), cutoff=0.50)
        home_lig = _match_league(data.get("home_ligue"), cutoff=0.40)
        away_lig = _match_league(data.get("away_ligue"), cutoff=0.40)

        if not lig_match and not (home_lig and away_lig):
            det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette compétition"
            return {"err": f"⚠️ {det} indisponible dans les 37 ligues de SmartStake."}

        c1, cn, c2 = float(data.get("c1") or 0), float(data.get("cn") or 0), float(data.get("c2") or 0)
        if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50):
            return {"err": "Cotes 1N2 non détectées clairement."}

        return {
            "ligue": lig_match or home_lig,
            "home_ligue": home_lig,
            "away_ligue": away_lig,
            "home_raw": str(data.get("home") or "").strip(),
            "away_raw": str(data.get("away") or "").strip(),
            "kickoff": _format_kickoff(data.get("kickoff")),
            "c1": round(c1, 2),
            "cn": round(cn, 2),
            "c2": round(c2, 2),
        }
    except Exception as e:
        return {"err": f"Erreur lecture Gemini : {e}"}


def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    small_bytes, clean_mime = _shrink_image(img_bytes)
    b64 = base64.b64encode(small_bytes).decode("utf-8")
    return _call_gemini([{"inline_data": {"mime_type": clean_mime, "data": b64}}])


def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.58), _best_match(away_raw, eqs, 0.58)


def _apply_ocr_result(res_ocr: dict):
    if res_ocr.get("err"):
        st.session_state["_ocr_msg"] = ("err", res_ocr["err"])
    else:
        lig_det = res_ocr.get("ligue", "")
        is_coupe = any(w in lig_det.lower() for w in ("champions", "europa", "conference", "coupe", "cup"))

        st.session_state["_ocr_msg"] = (
            "ok",
            f"{lig_det} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})",
        )
        st.session_state.pop("last_ana", None)
        st.session_state.pop("last_cup", None)
        if lig_det:
            st.session_state["a_lig"] = lig_det
        if res_ocr.get("home_ligue"):
            st.session_state["a_cup_l1"] = res_ocr["home_ligue"]
        if res_ocr.get("away_ligue"):
            st.session_state["a_cup_l2"] = res_ocr["away_ligue"]
        st.session_state["_ocr_force_cup"] = is_coupe

        st.session_state["_ocr_teams"] = (
            res_ocr.get("home_raw", ""),
            res_ocr.get("away_raw", ""),
            res_ocr.get("kickoff", ""),
        )
        st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
        c1, cn, c2 = float(res_ocr["c1"]), float(res_ocr["cn"]), float(res_ocr["c2"])
        st.session_state["_keep_cotes"] = (c1, cn, c2)
        st.session_state["cup_c1"] = c1
        st.session_state["cup_cn"] = cn
        st.session_state["cup_c2"] = c2
        st.rerun()


def render_ocr_box(fr: bool):
    # 1. Zone de collage direct d'image (presse-papiers Android / PC sans quitter le navigateur)
    paste_ph = "📋 Touche ici puis colle ta capture depuis ton clavier..." if fr else "📋 Tap here & paste screenshot from keyboard..."
    components.html(f"""
    <div style="font-family:sans-serif; margin-bottom:2px;">
      <div id="paste_zone" contenteditable="true"
        style="width:100%; box-sizing:border-box; text-align:center;
        background:#1e222d; color:#a3a8b8; border:1px dashed #5c637a; border-radius:8px;
        padding:11px 10px; font-size:14px; outline:none; cursor:text;">
        {paste_ph}
      </div>
    </div>
    <script>
    const pz = document.getElementById('paste_zone');
    function sendBlob(blob) {{
      pz.innerText = "⏳ Compression & envoi...";
      const reader = new FileReader();
      reader.onload = function(ev) {{
        const img = new Image();
        img.onload = function() {{
          const canvas = document.createElement('canvas');
          const maxS = 520;
          let w = img.width, h = img.height;
          if (Math.max(w, h) > maxS) {{
            if (w > h) {{ h = Math.round(h * maxS / w); w = maxS; }}
            else {{ w = Math.round(w * maxS / h); h = maxS; }}
          }}
          canvas.width = w; canvas.height = h;
          canvas.getContext('2d').drawImage(img, 0, 0, w, h);
          const b64 = canvas.toDataURL('image/jpeg', 0.65);
          const pInputs = window.parent.document.querySelectorAll('input[aria-label="OCR_B64_BRIDGE"]');
          if (pInputs.length > 0) {{
            const target = pInputs[0];
            const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            setter.call(target, b64);
            target.dispatchEvent(new Event('input', {{ bubbles: true }}));
            target.dispatchEvent(new Event('change', {{ bubbles: true }}));
            pz.innerText = "✅ Image transmise !";
          }}
        }};
        img.src = ev.target.result;
      }};
      reader.readAsDataURL(blob);
    }}
    pz.addEventListener('paste', function(e) {{
      const items = (e.clipboardData || e.originalEvent.clipboardData).items;
      for (let i = 0; i < items.length; i++) {{
        if (items[i].type.indexOf('image') !== -1) {{
          e.preventDefault();
          sendBlob(items[i].getAsFile());
          return;
        }}
      }}
    }});
    </script>
    """, height=50)

    # Champ pont caché recevant l'image collée
    st.markdown("""
    <style>
    div[data-testid="stTextInput"]:has(input[aria-label="OCR_B64_BRIDGE"]) {
        position: absolute !important;
        left: -9999px !important;
        height: 0 !important;
                    

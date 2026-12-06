import base64, io, json, re, difflib, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image
import streamlit as st
from moteur import CHAMPIONNATS

def _best_match(name: str, choices: list, cutoff: float = 0.45):
    if not name or not choices:
        return None
    nl = name.strip().lower()
    for c in choices:
        if nl in c.lower() or c.lower() in nl:
            return c
    m = difflib.get_close_matches(name.strip(), choices, n=1, cutoff=cutoff)
    return m[0] if m else None

def _shrink_image(img_bytes: bytes):
    try:
        im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        if max(im.size) > 768:
            im.thumbnail((768, 768))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=70, optimize=True)
        return buf.getvalue(), "image/jpeg"
    except Exception:
        return img_bytes, "image/png"

def _format_kickoff(raw_ko: str) -> str:
    s = str(raw_ko or "").strip()
    if not s or s.lower() in ("null", "none", "n/a"):
        return ""
    now_p = datetime.now(ZoneInfo("Europe/Paris"))
    low = s.lower().replace("h", ":")
    mt = re.search(r"(\d{1,2}:\d{2})", low)
    t_str = mt.group(1) if mt else ""
    md = re.search(r"(\d{1,2})[/\-.](\d{1,2})", low)
    if md:
        d_str = f"{int(md.group(1)):02d}/{int(md.group(2)):02d}"
        return f"{d_str} {t_str}".strip()
    if any(w in low for w in ("demain", "tomorrow", "manana")):
        d_str = (now_p + timedelta(days=1)).strftime("%d/%m")
        return f"{d_str} {t_str}".strip()
    if t_str:
        return f"{now_p.strftime('%d/%m')} {t_str}"
    return s

def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    if not api_key:
        return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}

    small_bytes, clean_mime = _shrink_image(img_bytes)
    b64 = base64.b64encode(small_bytes).decode("utf-8")
    ligs_txt = ", ".join(CHAMPIONNATS.keys())
    prompt = (
        "Capture pari sportif 1N2. JSON strict uniquement : "
        '{"ligue_raw": "compétition lue", "ligue": "nom exact parmi: ' + ligs_txt + ' ou null", '
        '"home": "domicile", "away": "extérieur", "kickoff": "date et heure du match lues (ex: 06/12 20:45 ou Demain 21:00) ou null", '
        '"c1": 2.10, "cn": 3.30, "c2": 3.40}. '
        "Mets null dans ligue si absente de la liste."
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": clean_mime, "data": b64}}]}],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 210, "responseMimeType": "application/json", "thinkingConfig": {"thinkingBudget": 0}}
    }
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    host = "generativelanguage" + ".googleapis.com"
    url = "/".join(["https:/", host, "v1beta", "models", "gemini-3.1-flash-lite-preview:generateContent"])
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=45)
        if r.status_code != 200:
            return {"err": f"Erreur API Gemini ({r.status_code}) : {r.text[:120]}"}
        txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        m_json = re.search(r"\{.*\}", txt, re.S)
        data = json.loads(m_json.group(0) if m_json else txt)
        lig_raw = str(data.get("ligue_raw") or "").strip()
        lig_match = _best_match(str(data.get("ligue") or ""), list(CHAMPIONNATS.keys()), cutoff=0.50)
        if not lig_match:
            det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette compétition"
            return {"err": f"⚠️ {det} n'est pas encore disponible dans les 37 ligues de SmartStake (ou importe un CSV dans 📂 CSV)."}
        c1, cn, c2 = float(data.get("c1") or 0), float(data.get("cn") or 0), float(data.get("c2") or 0)
        if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50):
            return {"err": "Cotes 1N2 non détectées clairement sur cette capture."}
        return {
            "ligue": lig_match,
            "home_raw": str(data.get("home") or "").strip(),
            "away_raw": str(data.get("away") or "").strip(),
            "kickoff": _format_kickoff(data.get("kickoff")),
            "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2)
        }
    except Exception as e:
        return {"err": f"Réseau trop lent ou délai dépassé : {e}"}

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.40), _best_match(away_raw, eqs, 0.40)
        

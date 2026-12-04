import base64, io, json, re, difflib, requests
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
        if max(im.size) > 960:
            im.thumbnail((960, 960))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=75, optimize=True)
        return buf.getvalue(), "image/jpeg"
    except Exception:
        return img_bytes, "image/png"

def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    if not api_key:
        return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}

    small_bytes, clean_mime = _shrink_image(img_bytes)
    b64 = base64.b64encode(small_bytes).decode("utf-8")
    ligs_txt = ", ".join(CHAMPIONNATS.keys())
    prompt = (
        "Analyse cette capture d'écran de pari sportif (bookmaker). "
        "Extrais uniquement le pari 1N2 principal (Résultat du match) au format JSON strict sans markdown : "
        '{"ligue_raw": "nom de la compétition lue sur l image", "ligue": "nom exact parmi: ' + ligs_txt + ' ou null si absente de cette liste", "home": "équipe domicile", "away": "équipe extérieur", "c1": 2.10, "cn": 3.30, "c2": 3.40}. '
        "Ne force pas une ligue si c est une coupe ou un championnat absent de la liste : mets null dans ligue. Remplace les virgules décimales par des points."
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": clean_mime, "data": b64}}]}],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json", "thinkingConfig": {"thinkingBudget": 0}}
    }
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    host = "generativelanguage" + ".googleapis.com"
    last_err = ""
    for model in ("gemini-flash-latest", "gemini-3-flash-preview", "gemini-3.1-flash-lite-preview"):
        url = "/".join(["https:/", host, "v1beta", "models", f"{model}:generateContent"])
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=25)
            if r.status_code == 200:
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
                    "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2)
                }
            last_err = f"HTTP {r.status_code} ({model}) : {r.text[:100]}"
        except Exception as e:
            last_err = str(e)
    return {"err": f"Lecture impossible : {last_err}"}

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.40), _best_match(away_raw, eqs, 0.40)
    

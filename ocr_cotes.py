import base64, io, json, re, time, socket, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image
import streamlit as st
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


def _call_gemini(parts: list) -> dict:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    if not api_key:
        return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}
    ligues_str = ", ".join(CHAMPIONNATS.keys())
    prompt = (
        "Pari sportif 1N2. JSON strict uniquement : "
        f'{{"ligue_raw": "pays et compétition", "ligue": "nom exact parmi: {ligues_str} ou null", '
        '"home": "équipe domicile complète", "away": "équipe extérieur complète", '
        f'"home_ligue": "championnat national du club domicile parmi: {ligues_str} ou null", '
        f'"away_ligue": "championnat national du club extérieur parmi: {ligues_str} ou null", '
        '"kickoff": "date heure ou null", "c1": 2.10, "cn": 3.30, "c2": 3.40}.'
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}] + parts}],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 260,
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
        lig_match = _best_match(str(data.get("ligue") or ""), list(CHAMPIONNATS.keys()), cutoff=0.55)
        home_lig = _best_match(str(data.get("home_ligue") or ""), list(CHAMPIONNATS.keys()), cutoff=0.55)
        away_lig = _best_match(str(data.get("away_ligue") or ""), list(CHAMPIONNATS.keys()), cutoff=0.55)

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
    

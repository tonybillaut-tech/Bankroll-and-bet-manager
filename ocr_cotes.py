import base64, io, json, re, socket, requests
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

def _roll_past_kickoff(dt: datetime, now_p: datetime, marge_minutes: int = 15) -> datetime:
    retard = now_p - dt
    if timedelta(minutes=marge_minutes) < retard <= timedelta(hours=24):
        return dt + timedelta(days=1)
    return dt

def _format_kickoff(raw_ko: str, now: datetime | None = None) -> str:
    s = str(raw_ko or "").strip()
    if not s or s.lower() in ("null", "none", "n/a"):
        return ""
    tz = ZoneInfo("Europe/Paris")
    now_p = now.astimezone(tz) if now else datetime.now(tz)
    low = s.lower().replace("h", ":")
    mt = re.search(r"(\d{1,2}):(\d{2})", low)
    if not mt:
        md = re.search(r"(\d{1,2})[/\-.](\d{1,2})", low)
        return f"{int(md.group(1)):02d}/{int(md.group(2)):02d}" if md else s
    hh, mm = int(mt.group(1)), int(mt.group(2))
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return s
    md = re.search(r"(\d{1,2})[/\-.](\d{1,2})", low)
    if md:
        day, month = int(md.group(1)), int(md.group(2))
        try:
            dt = datetime(now_p.year, month, day, hh, mm, tzinfo=tz)
        except ValueError:
            return f"{day:02d}/{month:02d} {hh:02d}:{mm:02d}"
        if (now_p - dt) > timedelta(days=180):
            dt = dt.replace(year=now_p.year + 1)
        elif (dt - now_p) > timedelta(days=180):
            dt = dt.replace(year=now_p.year - 1)
        return _roll_past_kickoff(dt, now_p).strftime("%d/%m %H:%M")
    if any(w in low for w in ("demain", "tomorrow", "manana", "mañana")):
        return (datetime(now_p.year, now_p.month, now_p.day, hh, mm, tzinfo=tz) + timedelta(days=1)).strftime("%d/%m %H:%M")
    return _roll_past_kickoff(datetime(now_p.year, now_p.month, now_p.day, hh, mm, tzinfo=tz), now_p).strftime("%d/%m %H:%M")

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
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip().strip('"').strip("'")
    if not api_key:
        return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}
    ligues_str = ", ".join(CHAMPIONNATS.keys())
    prompt = (
        f'Pari sportif 1N2. Identifie exactement le pays et la compétition affichés. Si hors ligues autorisées, mets null. '
        f'Pour home et away, donne le nom international standardisé façon football-data.co.uk (sans accents ni FC/CD/UD/Real/Deportivo, ex: Sp Gijon, La Coruna, Santander, Zaragoza, Oviedo, Almeria, Malaga, Castellon, Cordoba, Eldense, Ferrol, Huesca, Levante, Mirandes, Tenerife, Burgos, Cartagena, Eibar, Elche, Granada, Albacete). '
        f'Pour kickoff, recopie tel quel ce qui est affiché sans calculer J+1 pour "Cette nuit". '
        f'JSON strict : {{"ligue_raw": "pays et compétition", "ligue": "nom exact parmi: {ligues_str} ou null", "is_cup": false, "home": "domicile standardisé", "away": "extérieur standardisé", "home_ligue": "ligue domicile ou null", "away_ligue": "ligue extérieur ou null", "kickoff": "date heure ou null", "c1": 2.10, "cn": 3.30, "c2": 3.40}}.'
    )
    payload = {"contents": [{"role": "user", "parts": [{"text": prompt}] + parts}], "generationConfig": {"temperature": 0.0, "maxOutputTokens": 4096, "responseMimeType": "application/json"}}
    ep = "https://" + "generativelanguage." + "https://googleapis.com"
    first_err, r = "", None
    for mod in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash"]:
        try:
            resp = requests.post(f"{ep}/{mod}:generateContent?key={api_key}", headers={"Content-Type": "application/json"}, json=payload, timeout=25)
            if resp.status_code == 200:
                r = resp
                break
            err_msg = resp.json().get("error", {}).get("message", "")[:110] if resp.text else ""
            first_err = first_err or f"{mod} ({resp.status_code} {err_msg})".strip()
        except Exception as e:
            first_err = first_err or (f"{mod} (délai dépassé)" if "timed out" in str(e).lower() else str(e))
    if r is None:
        return {"err": f"Erreur réseau Gemini ({first_err})."}
    try:
        cand = r.json()["candidates"][0]
        res_parts = cand.get("content", {}).get("parts", [])
        txt = "".join(p.get("text", "") for p in res_parts if not p.get("thought")) or "".join(p.get("text", "") for p in res_parts)
        m_json = re.search(r"\{.*\}", txt, re.S)
        if not m_json:
            return {"err": f"Réponse vide ({cand.get('finishReason', 'OK')}) : {txt[:80]}"}
        data = json.loads(m_json.group(0))
        lig_raw = str(data.get("ligue_raw") or "").strip()
        lig_match = _match_league(data.get("ligue"), cutoff=0.55)
        home_lig = _match_league(data.get("home_ligue"), cutoff=0.55)
        away_lig = _match_league(data.get("away_ligue"), cutoff=0.55)
        is_cup = bool(data.get("is_cup")) or any(w in lig_raw.lower() for w in ("champions", "europa", "conference", "coupe", "cup", "pokal", "copa", "coppa", "taça"))
        if not lig_match and not (is_cup and home_lig and away_lig):
            det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette compétition"
            return {"err": f"⚠️ {det} indisponible dans les {len(CHAMPIONNATS)} ligues de SmartStake."}
        c1, cn, c2 = float(data.get("c1") or 0), float(data.get("cn") or 0), float(data.get("c2") or 0)
        if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50):
            return {"err": "Cotes 1N2 non détectées clairement."}
        return {"ligue": lig_match or home_lig, "is_cup": is_cup, "home_ligue": home_lig, "away_ligue": away_lig, "home_raw": str(data.get("home") or "").strip(), "away_raw": str(data.get("away") or "").strip(), "kickoff": _format_kickoff(data.get("kickoff")), "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2)}
    except Exception as e:
        return {"err": f"Erreur lecture Gemini : {e}"}

def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    small_bytes, clean_mime = _shrink_image(img_bytes)
    return _call_gemini([{"inline_data": {"mime_type": clean_mime, "data": base64.b64encode(small_bytes).decode("utf-8")}}])

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.50), _best_match(away_raw, eqs, 0.50)
    

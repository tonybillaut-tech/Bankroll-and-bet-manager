import io, json, re, socket, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image
import streamlit as st
from moteur import CHAMPIONNATS

requests.packages.urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET

def shrink_image(img_bytes: bytes):
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    if max(im.size) > 720:
        im.thumbnail((720, 720), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=68, optimize=True)
    return buf.getvalue(), "image/jpeg"

def _roll_past_kickoff(dt: datetime, now_p: datetime, marge_minutes: int = 15) -> datetime:
    retard = now_p - dt
    return dt + timedelta(days=1) if timedelta(minutes=marge_minutes) < retard <= timedelta(hours=12) else dt

def format_kickoff(raw_ko: str, now: datetime | None = None) -> str:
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
    base_dt = datetime(now_p.year, now_p.month, now_p.day, hh, mm, tzinfo=tz)
    if any(w in low for w in ("cette nuit", "tonight")) and hh < 6 and now_p.hour >= 12:
        return (base_dt + timedelta(days=1)).strftime("%d/%m %H:%M")
    return _roll_past_kickoff(base_dt, now_p).strftime("%d/%m %H:%M")

def _parse_odd(val) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(str(val).strip().replace(",", "."))
        return round(num, 3) if 1.01 <= num <= 100.0 else None
    except (ValueError, TypeError):
        return None

def call_gemini_ocr(parts: list) -> dict:
    api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip().strip('"').strip("'")
    if not api_key:
        return {"err": "Ajoute GEMINI_API_KEY dans Streamlit Secrets."}
    ligues_str = ", ".join(CHAMPIONNATS.keys())
    prompt = (
        f'Pari sportif 1N2. Lis exactement les deux équipes, le DRAPEAU du pays et la compétition sur la capture. '
        f'Identifie le pays via le drapeau affiché (ex: drapeau 🇦🇪 -> "Émirats arabes unis", 🇸🇦 -> "Arabie saoudite", 🇦🇺 -> "Australie", 🏴󠁧󠁢󠁥󠁮󠁧󠁿 -> "Angleterre", 🇫🇷 -> "France"). '
        f'ATTENTION : ne choisis JAMAIS "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 National League" ou "🇫🇷 Ligue 1" si le drapeau comporte l Union Jack avec des étoiles (🇦🇺 Australie, 🇳🇿 Nouvelle-Zélande) ou si le texte mentionne A-League ou un autre pays (ex: Australie A-League, EAU Premier League -> "ligue": null). '
        f'Si le match est une coupe (Coupe du Roi, Coupe de France, FA Cup, Champions League, Europa League...), mets "is_cup": true, "ligue": null, et indique le championnat domestique de chaque équipe dans "home_ligue" et "away_ligue" parmi : {ligues_str}. '
        f'Pour home et away, écris le nom exact des équipes lues sur limage sans accents (conserve "Real", "Atletico", "United", "City", retire uniquement FC/CF/CD/UD/SD). '
        f'Pour kickoff, recopie tel quel ce qui est affiché sans calculer J+1 pour "Cette nuit". '
        f'JSON strict : {{"country": "pays identifié via le drapeau", "ligue_raw": "pays et compétition", "ligue": "nom exact parmi: {ligues_str} ou null", "is_cup": false, "home": "équipe domicile lue", "away": "équipe extérieur lue", "home_ligue": "ligue domicile parmi {ligues_str} ou null", "away_ligue": "ligue extérieur parmi {ligues_str} ou null", "kickoff": "date heure ou null", "c1": 2.10, "cn": 3.30, "c2": 3.40}}.'
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}] + parts}],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 1024,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    host_gl = "generativelanguage." + "googleapis.com"
    ep = f"https://{host_gl}/v1beta/models"
    first_err, r = "", None
    for mod in ["gemini-3.5-flash-lite", "gemini-3-flash", "gemini-3.5-flash"]:
        try:
            resp = requests.post(f"{ep}/{mod}:generateContent?key={api_key}", headers={"Content-Type": "application/json"}, json=payload, timeout=(8, 28))
            if resp.status_code == 200:
                r = resp
                break
            err_msg = resp.json().get("error", {}).get("message", "")[:110] if resp.text else ""
            if "thinking" in err_msg.lower():
                payload["generationConfig"].pop("thinkingConfig", None)
                resp = requests.post(f"{ep}/{mod}:generateContent?key={api_key}", headers={"Content-Type": "application/json"}, json=payload, timeout=(8, 28))
                if resp.status_code == 200:
                    r = resp
                    break
            first_err = first_err or f"{mod} ({resp.status_code} {err_msg})".strip()
        except Exception as e:
            first_err = first_err or (f"{mod} (délai dépassé)" if "timed out" in str(e).lower() else str(e))
    if r is None:
        return {"err": f"Erreur réseau Gemini ({first_err})."}
    try:
        cand = r.json()["candidates"][0]
        res_parts = cand.get("content", {}).get("parts", [])
        txt = "".join(p.get("text", "") for p in res_parts if not p.get("thought")) or "".join(p.get("text", "") for p in res_parts)
        clean_txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt.strip())
        try:
            data = json.loads(clean_txt)
        except json.JSONDecodeError:
            m_json = re.search(r"\{.*\}", clean_txt, re.S)
            if not m_json:
                return {"err": f"Réponse vide ({cand.get('finishReason', 'OK')}) : {txt[:80]}"}
            data = json.loads(m_json.group(0))
        if not isinstance(data, dict):
            return {"err": "Format JSON invalide retourné par Gemini."}
        for k in ("c1", "cn", "c2"):
            data[k] = _parse_odd(data.get(k))
        return data
    except Exception as e:
        return {"err": f"Erreur lecture Gemini : {e}"}

import base64, hashlib, io, json, re, difflib, time, socket, requests, unicodedata
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image
import streamlit as st
from moteur import CHAMPIONNATS

requests.packages.urllib3.util.connection.allowed_gai_family = lambda: socket.AF_INET

_TEAM_ALIASES = {
    "paris sg": ["paris saint germain", "paris s g", "psg"],
    "psg": ["paris saint germain", "paris sg", "paris s g"],
    "paris saint germain": ["paris sg", "paris s g", "psg"],
    "man utd": ["manchester united", "manchester utd"],
    "manchester utd": ["manchester united"],
    "man city": ["manchester city"],
    "spurs": ["tottenham", "tottenham hotspur"],
    "wolves": ["wolverhampton", "wolverhampton wanderers"],
    "inter": ["inter milan", "internazionale", "fc internazionale"],
    "inter milan": ["inter", "internazionale"],
    "ac milan": ["milan", "milan ac"],
    "atletico": ["atletico madrid", "atl madrid", "club atletico de madrid"],
    "atletico madrid": ["atletico", "atl madrid"],
    "athletic bilbao": ["athletic club", "bilbao"],
    "real sociedad": ["sociedad"],
    "real betis": ["betis", "betis seville"],
    "bayern": ["bayern munich", "bayern munchen", "fc bayern"],
    "bayern munich": ["bayern munchen", "bayern"],
    "dortmund": ["borussia dortmund", "bvb"],
    "leverkusen": ["bayer leverkusen", "bayer 04 leverkusen"],
    "leipzig": ["rb leipzig", "rasenballsport leipzig"],
    "frankfurt": ["eintracht frankfurt", "ein frankfurt"],
    "m gladbach": ["borussia monchengladbach", "monchengladbach", "gladbach"],
    "sporting": ["sporting cp", "sporting lisbonne", "sporting lisbon"],
    "sporting cp": ["sporting", "sporting lisbonne", "sporting lisbon"],
    "porto": ["fc porto"],
    "benfica": ["sl benfica"],
    "ajax": ["afc ajax", "ajax amsterdam"],
    "psv": ["psv eindhoven"],
    "feyenoord": ["feyenoord rotterdam"],
    "celtic": ["celtic glasgow"],
    "rangers": ["glasgow rangers"],
    "shakhtar": ["shakhtar donetsk", "fc shakhtar donetsk"],
    "dynamo kyiv": ["dynamo kiev", "fc dynamo kyiv"],
    "red star": ["crvena zvezda", "etoile rouge", "etoile rouge belgrade"],
    "crvena zvezda": ["red star", "red star belgrade", "etoile rouge"],
    "olympiacos": ["olympiakos", "olympiacos piraeus"],
    "galatasaray": ["galatasaray sk"],
    "fenerbahce": ["fenerbahce sk"],
    "besiktas": ["besiktas jk"],
    "stade brestois": ["brest", "stade brestois 29"],
    "brest": ["stade brestois", "stade brestois 29"],
    "om": ["marseille", "olympique marseille", "olympique de marseille"],
    "ol": ["lyon", "olympique lyon", "olympique lyonnais"],
    "asse": ["saint etienne", "st etienne", "as saint etienne"],
}


def _norm_team(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9\s]", " ", s.lower()).strip()
    s = re.sub(r"\s+", " ", s)
    return s


def _expand_abbr(s: str) -> str:
    tokens = s.split()
    mapping = {"sg": "saint germain", "st": "saint", "utd": "united", "atl": "atletico", "olymp": "olympique"}
    return " ".join(mapping.get(tok, tok) for tok in tokens)


def _best_match(name: str, choices: list, cutoff: float = 0.55):
    if not name or not choices:
        return None
    nl = _norm_team(name)
    if len(nl) < 2:
        return None

    nl_exp = _expand_abbr(nl)
    candidates = {nl, nl_exp}
    for al in _TEAM_ALIASES.get(nl, []) + _TEAM_ALIASES.get(nl_exp, []):
        candidates.add(_norm_team(al))

    clean_map = []
    for c in choices:
        cl = _norm_team(c)
        cl_exp = _expand_abbr(cl)
        clean_map.append((c, cl, cl_exp))

    # 1. Correspondance exacte ou via alias
    for c, cl, cl_exp in clean_map:
        if cl in candidates or cl_exp in candidates:
            return c

    # 2. Inclusion de sous-chaîne (>= 5 caractères)
    for cand in candidates:
        if len(cand) >= 5:
            for c, cl, cl_exp in clean_map:
                if cand in cl or cl in cand or cand in cl_exp or cl_exp in cand:
                    return c

    # 3. Correspondance floue (difflib) sur nom normalisé et étendu
    clean_c = [cl_exp for _, _, cl_exp in clean_map]
    m = difflib.get_close_matches(nl_exp, clean_c, n=1, cutoff=cutoff)
    if m:
        return clean_map[clean_c.index(m[0])][0]
    return None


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
    prompt = (
        "Pari sportif 1N2. JSON strict uniquement : "
        '{"ligue_raw": "pays et compétition", "ligue": "nom exact parmi: ' + ", ".join(CHAMPIONNATS.keys()) + ' ou null", '
        '"home": "équipe domicile complète", "away": "équipe extérieur complète", '
        '"kickoff": "date heure ou null", "c1": 2.10, "cn": 3.30, "c2": 3.40}.'
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}] + parts}],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 200,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    models = ["gemini-3.1-flash-lite-preview", "gemini-3-flash-preview", "gemini-2.5-flash-lite"]
    host = "generativelanguage.googleapis.com"
    last_err = ""
    r = None
    for mod in models:
        try:
            resp = requests.post(
                f"https://{host}/v1beta/models/{mod}:generateContent",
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
        if not lig_match:
            det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette compétition"
            return {"err": f"⚠️ {det} indisponible dans les 37 ligues de SmartStake."}
        c1, cn, c2 = float(data.get("c1") or 0), float(data.get("cn") or 0), float(data.get("c2") or 0)
        if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50):
            return {"err": "Cotes 1N2 non détectées clairement."}
        return {
            "ligue": lig_match,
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
        st.session_state["_ocr_msg"] = (
            "ok",
            f"{res_ocr.get('ligue')} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})",
        )
        st.session_state.pop("last_ana", None)
        if res_ocr.get("ligue"):
            st.session_state["a_lig"] = res_ocr["ligue"]
        st.session_state["_ocr_teams"] = (
            res_ocr.get("home_raw", ""),
            res_ocr.get("away_raw", ""),
            res_ocr.get("kickoff", ""),
        )
        st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
        st.session_state["_keep_cotes"] = (res_ocr["c1"], res_ocr["cn"], res_ocr["c2"])
        st.rerun()


def render_ocr_box(fr: bool):
    cap_img = st.file_uploader("📸 Import express par capture bookmaker" if fr else "📸 Express fill via screenshot", key="ocr_img_up")
    if cap_img is not None:
        raw = cap_img.getvalue()
        sig = hashlib.md5(raw).hexdigest()
        if st.session_state.get("_last_ocr_sig") != sig:
            st.session_state["_last_ocr_sig"] = sig
    

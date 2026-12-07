import hashlib, io, re, difflib, time
import numpy as np
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image
import streamlit as st
from moteur import CHAMPIONNATS

@st.cache_resource
def _get_ocr():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()

def _best_match(name: str, choices: list, cutoff: float = 0.45):
    if not name or not choices: return None
    nl = name.strip().lower()
    for c in choices:
        if nl in c.lower() or c.lower() in nl: return c
    m = difflib.get_close_matches(name.strip(), choices, n=1, cutoff=cutoff)
    return m[0] if m else None

def _format_kickoff(lines: list) -> str:
    now_p = datetime.now(ZoneInfo("Europe/Paris"))
    for raw in lines:
        low = raw.lower().replace("h", ":")
        mt = re.search(r"(\d{1,2}:\d{2})", low)
        t_str = mt.group(1) if mt else ""
        md = re.search(r"(\d{1,2})[/\-.](\d{1,2})", low)
        if md: return f"{int(md.group(1)):02d}/{int(md.group(2)):02d} {t_str}".strip()
        if any(w in low for w in ("demain", "tomorrow", "manana")):
            return f"{(now_p + timedelta(days=1)).strftime('%d/%m')} {t_str}".strip()
        if t_str: return f"{now_p.strftime('%d/%m')} {t_str}"
    return ""

def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    try:
        im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        if max(im.size) > 1000: im.thumbnail((1000, 1000))
        res, _ = _get_ocr()(np.array(im))
        if not res: return {"err": "Aucun texte lisible détecté sur cette capture."}

        lines = [str(r[1]).strip() for r in res if len(r) >= 2 and str(r[1]).strip()]
        lig_match, lig_raw = None, ""
        for ln in lines:
            m = _best_match(ln, list(CHAMPIONNATS.keys()), cutoff=0.58)
            if m: lig_match, lig_raw = m, ln; break

        if not lig_match:
            sample = next((x for x in lines if len(x) > 4 and not re.match(r"^[\d.,\s:/+-]+$", x)), "")
            det = f"« {sample} »" if sample else "cette compétition"
            return {"err": f"⚠️ {det} indisponible dans les 37 ligues."}

        odds = []
        for ln in lines:
            for m in re.findall(r"\b(\d{1,2}[.,]\d{2})\b", ln):
                v = float(m.replace(",", "."))
                if 1.02 <= v <= 35.0: odds.append(v)
        if len(odds) < 3:
            return {"err": "Cotes 1N2 non détectées clairement sur cette capture."}

        stop_w = ("cote", "pari", "match", "direct", "live", "plus", "total", "but", "handicap", "mi-temps", "1x2", "1n2", "resultat", "résultat", "winamax", "betclic", "unibet", "parions", "zebet", "pmu", "bwin")
        teams = []
        for ln in lines:
            if ln == lig_raw or len(ln) < 3 or len(ln) > 32: continue
            low = ln.lower()
            if any(w in low for w in stop_w) or re.search(r"\d{1,2}[.,]\d{2}|\d{1,2}:\d{2}|\d{1,2}/\d{1,2}", low): continue
            if sum(c.isalpha() for c in ln) >= 3:
                parts = re.split(r"\s+(?:-|vs\.?|v\.?|@)\s+", ln, flags=re.I)
                for p in parts:
                    p = p.strip()
                    if len(p) >= 3 and p not in teams: teams.append(p)
            if len(teams) >= 2: break

        return {
            "ligue": lig_match,
            "home_raw": teams[0] if len(teams) >= 1 else "",
            "away_raw": teams[1] if len(teams) >= 2 else "",
            "kickoff": _format_kickoff(lines),
            "c1": round(odds[0], 2), "cn": round(odds[1], 2), "c2": round(odds[2], 2)
        }
    except Exception as e:
        return {"err": f"Erreur lecture locale : {e}"}

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.40), _best_match(away_raw, eqs, 0.40)

def render_ocr_box(fr: bool):
    cap_img = st.file_uploader("📸 Import express par capture bookmaker" if fr else "📸 Express fill via screenshot", key="ocr_img_up")
    if cap_img is not None:
        raw = cap_img.getvalue()
        sig = hashlib.md5(raw).hexdigest()
        if st.session_state.get("_last_ocr_sig") != sig:
            st.session_state["_last_ocr_sig"] = sig
            bar = st.progress(30, text="🖼️ Lecture OCR locale rapide..." if fr else "🖼️ Fast local OCR...")
            res_ocr = scan_bookmaker_image(raw, cap_img.type or "image/jpeg")
            bar.progress(95, text="⚡ Remplissage..." if fr else "⚡ Filling...")
            time.sleep(0.1)
            bar.empty()
            if res_ocr.get("err"):
                st.session_state["_ocr_msg"] = ("err", res_ocr["err"])
            else:
                st.session_state["_ocr_msg"] = ("ok", f"{res_ocr.get('ligue')} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})")
                st.session_state.pop("last_ana", None)
                if res_ocr.get("ligue"): st.session_state["a_lig"] = res_ocr["ligue"]
                st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
                st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
                st.session_state["_keep_cotes"] = (res_ocr["c1"], res_ocr["cn"], res_ocr["c2"])
                st.rerun()
    msg = st.session_state.get("_ocr_msg")
    if isinstance(msg, tuple):
        st.error(msg[1]) if msg[0] == "err" else st.info(f"📋 {msg[1]}")
                          

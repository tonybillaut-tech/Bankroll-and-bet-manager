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

def _best_match(name: str, choices: list, cutoff: float = 0.55):
    if not name or not choices: return None
    nl = re.sub(r"[^a-z0-9\s]", " ", name.strip().lower()).strip()
    if len(nl) < 4: return None
    for c in choices:
        cl = re.sub(r"[^a-z0-9\s]", " ", c.lower()).strip()
        if nl in cl or cl in nl: return c
    m = difflib.get_close_matches(nl, [re.sub(r"[^a-z0-9\s]", " ", c.lower()).strip() for c in choices], n=1, cutoff=cutoff)
    if m:
        idx = [re.sub(r"[^a-z0-9\s]", " ", c.lower()).strip() for c in choices].index(m[0])
        return choices[idx]
    return None

def _match_league(lines: list):
    keys = list(CHAMPIONNATS.keys())
    for ln in lines:
        head = re.split(r"[•·|,]", ln)[0].strip()
        m = _best_match(head, keys, cutoff=0.68)
        if m: return m, ln
    for ln in lines:
        m = _best_match(ln, keys, cutoff=0.68)
        if m: return m, ln
    return None, ""

def _format_kickoff(lines: list) -> str:
    now_p = datetime.now(ZoneInfo("Europe/Paris"))
    for raw in lines:
        low = raw.lower().replace("h", ":")
        mt = re.search(r"\b(\d{1,2}:\d{2})\b", low)
        if not mt: continue
        t_str = mt.group(1)
        md = re.search(r"\b(\d{1,2})[/\-.](\d{1,2})\b", low)
        if md: return f"{int(md.group(1)):02d}/{int(md.group(2)):02d} {t_str}"
        if any(w in low for w in ("demain", "tomorrow", "manana")):
            return f"{(now_p + timedelta(days=1)).strftime('%d/%m')} {t_str}"
        return f"{now_p.strftime('%d/%m')} {t_str}"
    return ""

def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    try:
        im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        w, h = im.size
        im = im.crop((0, int(h * 0.08), w, int(h * 0.85)))
        if max(im.size) > 1000: im.thumbnail((1000, 1000))
        res, _ = _get_ocr()(np.array(im))
        if not res: return {"err": "Aucun texte lisible détecté sur cette capture."}

        items = sorted([(r[0][0][1], r[0][0][0], str(r[1]).strip()) for r in res if len(r) >= 2 and str(r[1]).strip()], key=lambda x: (round(x[0] / 18), x[1]))
        lines = [it[2] for it in items]

        lig_match, lig_raw = _match_league(lines)
        if not lig_match:
            cand = next((x for x in lines if "•" in x or "liga" in x.lower() or "ligue" in x.lower() or "league" in x.lower() or "serie" in x.lower() or "bundesliga" in x.lower()), "")
            det = f"« {cand.split('•')[0].strip()} »" if cand else "cette compétition"
            return {"err": f"⚠️ {det} n'est pas encore disponible dans les 37 ligues de SmartStake."}

        start_idx = 0
        for i, ln in enumerate(lines):
            if any(k in ln.lower() for k in ("résultat", "resultat", "1n2", "1x2", "match")):
                start_idx = i; break

        odds = []
        for ln in lines[start_idx:]:
            if "€" in ln or "%" in ln: continue
            for m in re.findall(r"\b(\d{1,2}[.,]\d{2})\b", ln):
                v = float(m.replace(",", "."))
                if 1.02 <= v <= 30.0: odds.append(v)
            if len(odds) >= 3: break
        if len(odds) < 3:
            return {"err": "Cotes 1N2 non détectées clairement."}

        ban = ("betclic", "winamax", "unibet", "parions", "zebet", "pmu", "bwin", "mycombi", "le top", "fast", "résultat", "resultat", "early", "nul", "joueurs", "gouvernement", "superliga", "ligue", "liga", "serie", "premier", "bundesliga")
        teams = []
        lig_idx = lines.index(lig_raw) if lig_raw in lines else 0
        for ln in lines[lig_idx + 1 : start_idx + 1]:
            low = ln.lower()
            if any(b in low for b in ban) or re.search(r"\d{1,2}[.,]\d{2}|\d{1,2}:\d{2}|#\d+|€", low): continue
            if sum(c.isalpha() for c in ln) >= 4 and len(ln) >= 4:
                teams.append(ln)

        h_raw = teams[0] if len(teams) >= 1 else ""
        a_raw = teams[1] if len(teams) >= 2 else ""
        if len(teams) >= 4:
            h_raw, a_raw = f"{teams[0]} {teams[2]}", f"{teams[1]} {teams[3]}"

        return {
            "ligue": lig_match,
            "home_raw": h_raw,
            "away_raw": a_raw,
            "kickoff": _format_kickoff(lines[:start_idx + 1]),
            "c1": round(odds[0], 2), "cn": round(odds[1], 2), "c2": round(odds[2], 2)
        }
    except Exception as e:
        return {"err": f"Erreur lecture locale : {e}"}

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.38), _best_match(away_raw, eqs, 0.38)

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
        

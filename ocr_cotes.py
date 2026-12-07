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

_ALIASES = {
    "psg": "paris sg", "paris saint germain": "paris sg",
    "om": "marseille", "olympique de marseille": "marseille",
    "ol": "lyon", "olympique lyonnais": "lyon",
    "asse": "st etienne", "saint etienne": "st etienne",
    "man utd": "man united", "manchester united": "man united",
    "man city": "manchester city", "spurs": "tottenham",
    "inter": "inter milan", "ac milan": "milan",
    "atletico": "ath madrid", "atletico madrid": "ath madrid",
    "athletic bilbao": "ath bilbao", "gladbach": "m gladbach"
}

_COUNTRY_FIRST = [
    ("turquie", "turquie"), ("turkey", "turquie"), ("super lig", "turquie"),
    ("suisse", "suisse"), ("switzerland", "suisse"),
    ("grece", "grece"), ("greece", "grece"),
    ("roumanie", "roumanie"), ("romania", "roumanie"),
    ("ecosse", "ecosse"), ("scotland", "ecosse"), ("premiership", "ecosse"),
    ("belgique", "belgique"), ("belgium", "belgique"), ("jupiler", "belgique"),
    ("pays bas", "pays bas"), ("netherlands", "pays bas"), ("eredivisie", "pays bas"),
    ("portugal", "portugal"), ("primeira", "portugal"),
    ("pologne", "pologne"), ("poland", "pologne"), ("ekstraklasa", "pologne"),
    ("suede", "suede"), ("sweden", "suede"), ("allsvenskan", "suede"),
    ("norvege", "norvege"), ("norway", "norvege"), ("eliteserien", "norvege"),
    ("danemark", "danemark"), ("denmark", "danemark"), ("superligaen", "danemark"),
    ("tchequie", "tchequie"), ("czech", "tchequie"), ("fortuna", "tchequie"), ("chance liga", "tchequie"),
    ("croatie", "croatie"), ("croatia", "croatie"), ("hnl", "croatie"),
    ("serbie", "serbie"), ("serbia", "serbie"),
    ("hongrie", "hongrie"), ("hungary", "hongrie"), ("nb i", "hongrie"),
    ("bresil", "bresil"), ("brazil", "bresil"), ("brasileirao", "bresil"),
    ("argentine", "argentine"), ("argentina", "argentine"),
    ("japon", "japon"), ("japan", "japon"), ("j1", "japon"),
    ("coree", "coree"), ("korea", "coree"), ("k league", "coree"),
    ("arabie", "arabie"), ("saudi", "arabie"), ("roshn", "arabie"),
    ("usa", "mls"), ("etats unis", "mls"), ("mls", "mls"),
    ("ligue 1", "ligue 1"), ("ligue 2", "ligue 2"),
    ("premier league", "premier league"), ("championship", "championship"),
    ("league one", "league one"), ("league two", "league two"),
    ("la liga", "liga"), ("laliga", "liga"), ("segunda", "segunda"),
    ("serie a", "serie a"), ("serie b", "serie b"),
    ("bundesliga 2", "bundesliga 2"), ("2 bundesliga", "bundesliga 2"),
    ("bundesliga", "bundesliga")
]

def _clean_txt(s: str) -> str:
    tr = str.maketrans("éèêëàâäîïôöùûüçñ", "eeeeaaaiioouuucn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", s.strip().lower().translate(tr))).strip()

def _best_match(name: str, choices: list, cutoff: float = 0.62):
    if not name or not choices: return None
    nl = _ALIASES.get(_clean_txt(name), _clean_txt(name))
    if len(nl) < 4: return None
    for c in choices:
        cl = _clean_txt(c)
        if nl == cl or (len(nl) >= 5 and (nl in cl or cl in nl)): return c
    clean_c = [_clean_txt(c) for c in choices]
    m = difflib.get_close_matches(nl, clean_c, n=1, cutoff=cutoff)
    return choices[clean_c.index(m[0])] if m else None

def _match_league(lines: list):
    keys = list(CHAMPIONNATS.keys())
    for ln in lines[:12]:
        seg = _clean_txt(re.split(r"[•·|,]", ln)[0])
        if len(seg) < 4: continue
        for hint, target in _COUNTRY_FIRST:
            if hint in seg:
                for k in keys:
                    if target in _clean_txt(k): return k, ln
        m = _best_match(seg, keys, cutoff=0.62)
        if m: return m, ln
    return None, ""

def _format_kickoff(raw_ko) -> str:
    lines = [str(raw_ko)] if isinstance(raw_ko, str) else list(raw_ko or [])
    now_p = datetime.now(ZoneInfo("Europe/Paris"))
    for raw in lines:
        low = str(raw or "").lower().replace("h", ":")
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
        im = im.crop((0, int(h * 0.06), w, int(h * 0.85)))
        cw, ch = im.size
        if max(cw, ch) > 1000: im.thumbnail((1000, 1000))
        nw, nh = im.size
        res, _ = _get_ocr()(np.array(im))
        if not res: return {"err": "Aucun texte lisible détecté sur cette capture."}

        boxes = []
        for r in res:
            if len(r) < 2 or not str(r[1]).strip(): continue
            pts = r[0]
            xc = sum(p[0] for p in pts) / 4.0
            yc = sum(p[1] for p in pts) / 4.0
            boxes.append((yc, xc, str(r[1]).strip()))

        items = sorted(boxes, key=lambda x: (round(x[0] / 18), x[1]))
        lines = [it[2] for it in items]

        lig_match, lig_raw = _match_league(lines)
        if not lig_match:
            cand = next((x for x in lines[:10] if len(_clean_txt(x)) >= 5 and not re.search(r"\d{1,2}[.,]\d{2}|€", x)), "")
            det = f"« {cand.split('•')[0].strip()} »" if cand else "cette compétition"
            return {"err": f"⚠️ {det} n'est pas encore disponible dans les 37 ligues de SmartStake."}

        lig_y = next((b[0] for b in items if b[2] == lig_raw), 0)
        start_idx, start_y = 0, nh * 0.65
        for i, it in enumerate(items):
            if any(k in it[2].lower() for k in ("résultat", "resultat", "1n2", "1x2")):
                start_idx, start_y = i, it[0]; break

        odds = []
        for ln in lines[start_idx:]:
            if "€" in ln or "%" in ln: continue
            for m in re.findall(r"\b(\d{1,2}[.,]\d{2})\b", ln):
                v = float(m.replace(",", "."))
                if 1.02 <= v <= 30.0: odds.append(v)
            if len(odds) >= 3: break
        if len(odds) < 3: return {"err": "Cotes 1N2 non détectées clairement."}

        ban = ("betclic", "winamax", "unibet", "parions", "zebet", "pmu", "bwin", "mycombi", "le top", "fast", "résultat", "resultat", "early", "nul", "joueurs", "gouvernement")
        cand_boxes = [b for b in sorted(boxes, key=lambda x: x[0]) if lig_y + 5 < b[0] < start_y - 5 and sum(c.isalpha() for c in b[2]) >= 3 and not any(w in b[2].lower() for w in ban) and not re.search(r"\d{1,2}[.,]\d{2}|\d{1,2}:\d{2}|#\d+|€", b[2].lower())]
        left_parts = [b[2] for b in cand_boxes if b[1] < nw * 0.50]
        right_parts = [b[2] for b in cand_boxes if b[1] >= nw * 0.50]

        h_raw = " ".join(left_parts).strip()
        a_raw = " ".join(right_parts).strip()
        if not h_raw or not a_raw:
            both = [b[2] for b in cand_boxes]
            if len(both) >= 2: h_raw, a_raw = both[0], both[1]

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
    return _best_match(home_raw, eqs, 0.62), _best_match(away_raw, eqs, 0.62)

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
    

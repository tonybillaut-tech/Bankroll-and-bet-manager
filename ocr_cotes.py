import base64, hashlib, re
import streamlit as st
from moteur import CHAMPIONNATS
from ocr_vision import shrink_image, format_kickoff, call_gemini_ocr

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

_DIV2_HINTS = {
    "bundesliga 2": "🇩🇪 2. Bundesliga", "2 bundesliga": "🇩🇪 2. Bundesliga", "2eme bundesliga": "🇩🇪 2. Bundesliga",
    "ligue 2": "🇫🇷 Ligue 2", "serie b": "🇮🇹 Serie B",
    "segunda division": "🇪🇸 Segunda División", "segunda división": "🇪🇸 Segunda División",
    "laliga 2": "🇪🇸 Segunda División", "la liga 2": "🇪🇸 Segunda División", "hypermotion": "🇪🇸 Segunda División",
    "championship": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship", "league one": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League One", "league two": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League Two",
}

_UNSUPPORTED_DIV_HINTS = (
    "segunda liga", "liga portugal 2", "liga 2 cabovisao", "sabseg",
    "national 1", "national 2", "serie c", "3 liga", "3. liga",
    "eerste divisie", "challenger pro", "1. lig", "super league 2",
)

_COUNTRY_KEYWORDS = {
    "🇧🇪": ("belgique", "belgium", "division 1a", "jupiler", "pro league", "lommel", "louviere", "louvière", "anderlecht", "brugge", "bruges", "standard", "genk", "gent", "antwerp", "charleroi", "mechelen", "westerlo", "kortrijk", "cercle", "sint truiden", "st truiden", "union sg", "saint gilloise", "dender", "beerschot", "ohl", "leuven"),
    "🇨🇭": ("suisse", "swiss", "sse super", "lausanne", "st gall", "st. gall", "gallen", "young boys", "servette", "lugano", "basel", "bale", "zurich", "zürich", "sion", "luzern", "lucerne", "winterthur", "grasshopper", "yverdon", "thun", "aarau"),
    "🇬🇷": ("grece", "grèce", "greece", "aek", "paok", "olympiakos", "olympiacos", "panathinaikos", "aris", "asteras", "ofi", "volos", "lamia", "panserraikos", "levadiakos", "kallithea"),
    "🇳🇱": ("pays bas", "pays-bas", "netherlands", "holland", "eredivisie", "ajax", "psv", "feyenoord", "az alkmaar", "twente", "utrecht", "heerenveen", "groningen", "sparta rotterdam", "nec", "go ahead", "fortuna sittard", "pec zwolle", "heracles", "waalwijk", "almere", "nac breda", "willem ii"),
    "🇵🇹": ("portugal", "liga portugal", "primeira", "benfica", "porto", "sporting", "braga", "vitoria", "guimaraes", "famalicao", "rio ave", "boavista", "gil vicente", "moreirense", "estoril", "arouca", "casa pia", "farense", "nacional", "santa clara", "avs", "estrela"),
    "🇹🇷": ("turquie", "turkey", "super lig", "süper lig", "galatasaray", "fenerbahce", "besiktas", "trabzonspor", "basaksehir", "kasimpasa", "sivasspor", "alanyaspor", "antalyaspor", "konyaspor", "rizespor", "gaziantep", "kayserispor", "hatayspor", "adana", "samsunspor", "eyupspor", "goztepe", "bodrum"),
    "🏴󠁧󠁢󠁳󠁣󠁴󠁿": ("ecosse", "écosse", "scotland", "premiership", "celtic", "rangers", "aberdeen", "hearts", "hibernian", "motherwell", "kilmarnock", "st mirren", "dundee", "ross county", "st johnstone"),
}

def _is_unsupported_div(txt_l: str) -> bool:
    return any(u in txt_l for u in _UNSUPPORTED_DIV_HINTS)

def _resolve_by_country_or_club(raw_lig: str, home_raw: str, away_raw: str) -> str | None:
    """Identifie le championnat via le pays, les alias de ligue ou les clubs détectés."""
    txt_l = f"{raw_lig} {home_raw} {away_raw}".lower()
    if _is_unsupported_div(txt_l) or any(k in txt_l for k in _DIV2_HINTS):
        return None
    for flag, keywords in _COUNTRY_KEYWORDS.items():
        if any(kw in txt_l for kw in keywords):
            for k_champ in CHAMPIONNATS:
                if flag in k_champ and not re.search(r"\b2\b", k_champ):
                    return k_champ
    return None

def _match_league(raw_val: str, cutoff: float = 0.65):
    val = str(raw_val or "").strip()
    if not val or val.lower() in ("null", "none"):
        return None
    vl = re.sub(r"[^\w\s]", " ", val).strip().lower()
    vl = re.sub(r"\s+", " ", vl)
    if _is_unsupported_div(vl):
        return None
    for k_hint, target_l in _DIV2_HINTS.items():
        if k_hint in vl and target_l in CHAMPIONNATS:
            return target_l
    ligues = list(CHAMPIONNATS.keys())
    has_2 = bool(re.search(r"\b2\b", vl))
    for l in ligues:
        ll = re.sub(r"[^\w\s]", " ", l).strip().lower()
        ll = re.sub(r"\s+", " ", ll)
        if has_2 != bool(re.search(r"\b2\b", ll)):
            continue
        if vl and (vl == ll or (len(vl) >= 5 and (vl in ll or ll in vl))):
            return l
    return _best_match(val, ligues, cutoff=cutoff)

@st.cache_data(ttl=600, max_entries=8, show_spinner=False)
def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/jpeg") -> dict:
    small_bytes, clean_mime = shrink_image(img_bytes)
    data = call_gemini_ocr([{"inline_data": {"mime_type": clean_mime, "data": base64.b64encode(small_bytes).decode("utf-8")}}])
    if data.get("err"):
        return data
    home_raw = str(data.get("home") or "").strip()
    away_raw = str(data.get("away") or "").strip()
    lig_raw = str(data.get("ligue_raw") or "").strip()
    lig_full = f"{lig_raw} {data.get('ligue') or ''}".strip()

    if _is_unsupported_div(lig_full.lower()):
        det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette division"
        return {"err": f"⚠️ {det} indisponible dans les {len(CHAMPIONNATS)} ligues intégrées de SmartStake."}

    lig_match = (
        _resolve_by_country_or_club(lig_full, home_raw, away_raw)
        or _match_league(lig_raw, cutoff=0.68)
        or _match_league(data.get("ligue"), cutoff=0.68)
    )
    home_lig = _resolve_by_country_or_club(str(data.get("home_ligue") or ""), home_raw, "") or _match_league(data.get("home_ligue"), cutoff=0.68)
    away_lig = _resolve_by_country_or_club(str(data.get("away_ligue") or ""), away_raw, "") or _match_league(data.get("away_ligue"), cutoff=0.68)
    is_cup = bool(data.get("is_cup")) or any(w in lig_raw.lower() for w in ("champions", "europa", "conference", "coupe", "cup", "pokal", "copa", "coppa", "taça"))
    if not lig_match and not (is_cup and home_lig and away_lig):
        det = f"« {lig_raw} »" if lig_raw and lig_raw.lower() != "null" else "cette compétition"
        return {"err": f"⚠️ {det} indisponible dans les {len(CHAMPIONNATS)} ligues de SmartStake."}
    c1, cn, c2 = float(data.get("c1") or 0), float(data.get("cn") or 0), float(data.get("c2") or 0)
    if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50):
        return {"err": "Cotes 1N2 non détectées clairement."}
    return {"ligue": lig_match or home_lig, "is_cup": is_cup, "home_ligue": home_lig, "away_ligue": away_lig, "home_raw": home_raw, "away_raw": away_raw, "kickoff": format_kickoff(data.get("kickoff")), "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2)}

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.62), _best_match(away_raw, eqs, 0.62)

def _apply_ocr_result(res_ocr: dict, sig: str):
    if res_ocr.get("err"):
        st.session_state["_ocr_msg"] = ("err", res_ocr["err"])
        return
    st.session_state["_last_ocr_sig"] = sig
    from clv_bookmaker import auto_update_clv_from_ocr
    clv_info = auto_update_clv_from_ocr(res_ocr)
    lig_det = res_ocr.get("ligue", "")
    is_coupe = bool(res_ocr.get("is_cup")) or any(w in lig_det.lower() for w in ("champions", "europa", "conference", "coupe", "cup"))
    ok_txt = f"{lig_det} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})"
    if clv_info:
        ok_txt += f"\n\n📈 **CLV actualisée :** {clv_info}"
    st.session_state["_ocr_msg"] = ("ok", ok_txt)
    st.session_state.pop("last_ana", None)
    st.session_state.pop("last_cup", None)
    if lig_det: st.session_state["a_lig"] = lig_det
    if is_coupe:
        if res_ocr.get("home_ligue"): st.session_state["a_cup_l1"] = res_ocr["home_ligue"]
        if res_ocr.get("away_ligue"): st.session_state["a_cup_l2"] = res_ocr["away_ligue"]
        st.session_state["tgl_cup"] = True
    else:
        st.session_state["tgl_cup"] = False
    st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
    st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
    c1, cn, c2 = float(res_ocr["c1"]), float(res_ocr["cn"]), float(res_ocr["c2"])
    st.session_state["_keep_cotes"] = (c1, cn, c2)
    st.session_state["cup_c1"], st.session_state["cup_cn"], st.session_state["cup_c2"] = c1, cn, c2
    st.rerun()

def render_ocr_box(fr: bool):
    from ocr_mobile_pad import render_mobile_fast_upload
    raw = render_mobile_fast_upload()
    if raw is not None:
        sig = hashlib.md5(raw).hexdigest()
        if st.session_state.get("_last_ocr_sig") != sig:
            with st.spinner("🤖 Lecture IA de la capture..." if fr else "🤖 AI Vision reading..."):
                res_ocr = scan_bookmaker_image(raw, "image/jpeg")
            _apply_ocr_result(res_ocr, sig)

    ocr_msg = st.session_state.get("_ocr_msg")
    if isinstance(ocr_msg, tuple) and len(ocr_msg) == 2:
        (st.error if ocr_msg[0] == "err" else st.success)(ocr_msg[1])

    if st.button("🔄 Nouvelle capture" if fr else "🔄 New screenshot", key="ocr_retry_btn", use_container_width=True):
        st.session_state.pop("_last_ocr_sig", None)
        st.session_state.pop("_ocr_msg", None)
        st.session_state.pop("_ocr_b64_bridge", None)
        scan_bookmaker_image.clear()
        st.rerun()

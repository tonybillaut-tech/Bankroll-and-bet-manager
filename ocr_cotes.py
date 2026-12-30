import base64, hashlib, re
import streamlit as st
from ocr_vision import shrink_image, format_kickoff, call_gemini_ocr
from ocr_leagues import has_external_country, resolve_by_country_or_club, match_league, match_teams_in_league

_CUP_RE = re.compile(r"\b(champions|europa|conference|coupe|cup|pokal|copa|coppa|taça|taca)\b", re.I)
_RESERVE_TEAM_RE = re.compile(r"(?:\b(?:B|II|U21|U23)\b|\(B\)|\(II\))\s*$", re.I)
_TOP_TIER_NAMES = {
    "primeira liga", "la liga", "laliga", "ligue 1", "bundesliga",
    "premier league", "serie a", "eredivisie", "jupiler pro league",
}

def _is_reserve_fixture(home_raw: str, away_raw: str) -> bool:
    return bool(_RESERVE_TEAM_RE.search(home_raw.strip()) or _RESERVE_TEAM_RE.search(away_raw.strip()))

def _infer_reserve_league(lig_full: str, home_raw: str, away_raw: str) -> str:
    txt = f"{lig_full} {home_raw} {away_raw}".lower()
    if any(k in txt for k in ("portug", "benfica", "sporting", "porto", "braga", "guimaraes", "farense", "maritimo")):
        return "Liga Portugal 2"
    if any(k in txt for k in ("espag", "spain", "barcelona", "real madrid", "real sociedad", "athletic", "villarreal", "celta", "betis")):
        return "Primera Federación"
    if any(k in txt for k in ("pays-bas", "netherlands", "holland", "ajax", "psv", "az", "utrecht", "jong ")):
        return "Eerste Divisie"
    if any(k in txt for k in ("allemagne", "germany", "bayern", "dortmund", "stuttgart", "hannover", "freiburg")):
        return "3. Liga"
    return ""

def _clear_stale_custom_csv():
    """Efface l'ancien CSV personnalisé en mémoire lors d'une nouvelle capture OCR."""
    for k in list(st.session_state.keys()):
        if any(tok in str(k) for tok in ("custom_df", "custom_csv", "_sdb_", "_csv_bot", "ligue_perso")):
            st.session_state.pop(k, None)

def _to_odd(val) -> float:
    try:
        return float(str(val or 0).strip().replace(",", "."))
    except (ValueError, TypeError):
        return 0.0

@st.cache_data(ttl=600, max_entries=16, show_spinner=False)
def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/jpeg", nonce: int = 0) -> dict:
    small_bytes, clean_mime = shrink_image(img_bytes)
    data = call_gemini_ocr([{"inline_data": {"mime_type": clean_mime, "data": base64.b64encode(small_bytes).decode("utf-8")}}])
    if data.get("err"):
        return data

    home_raw = str(data.get("home") or "").strip()
    away_raw = str(data.get("away") or "").strip()
    if not home_raw or not away_raw:
        return {"err": "Équipes non détectées clairement sur la capture."}

    lig_raw = str(data.get("ligue_raw") or "").strip()
    flag_raw = str(data.get("country") or data.get("flag") or data.get("country_code") or "").strip()
    lig_full = f"{flag_raw} {lig_raw} {data.get('ligue') or ''}".strip()

    c1, cn, c2 = _to_odd(data.get("c1")), _to_odd(data.get("cn")), _to_odd(data.get("c2"))
    if not (1.01 <= c1 <= 50 and 1.01 <= cn <= 50 and 1.01 <= c2 <= 50):
        return {"err": "Cotes 1N2 non détectées clairement."}

    inv_sum = (1.0 / c1) + (1.0 / cn) + (1.0 / c2)
    if not (0.98 <= inv_sum <= 1.25):
        return {"err": f"Cotes 1N2 incohérentes ({c1}/{cn}/{c2}) — vérifie qu'il s'agit bien du marché 1N2."}

    is_cup = bool(data.get("is_cup")) or bool(_CUP_RE.search(lig_raw))
    is_reserve = not is_cup and _is_reserve_fixture(home_raw, away_raw)

    ext_country = has_external_country(f"{lig_full} {home_raw} {away_raw}")
    lig_match = None if (ext_country or is_reserve) else (
        resolve_by_country_or_club(lig_full, home_raw, away_raw)
        or match_league(lig_raw, cutoff=0.68)
        or match_league(data.get("ligue"), cutoff=0.68)
    )
    if lig_match and is_reserve and any(t in lig_match.lower() for t in _TOP_TIER_NAMES):
        lig_match = None

    home_lig = resolve_by_country_or_club(str(data.get("home_ligue") or ""), home_raw, "") or match_league(data.get("home_ligue"), cutoff=0.68)
    away_lig = resolve_by_country_or_club(str(data.get("away_ligue") or ""), away_raw, "") or match_league(data.get("away_ligue"), cutoff=0.68)

    if not lig_match and not (is_cup and home_lig and away_lig):
        res_hint = _infer_reserve_league(lig_full, home_raw, away_raw) if is_reserve else ""
        lbl_ext = res_hint or (lig_raw if (lig_raw and lig_raw.lower() != "null") else "TheSportsDB")
        return {
            "ligue": f"🌐 {lbl_ext}",
            "use_sportsdb": True,
            "is_cup": False,
            "home_ligue": None,
            "away_ligue": None,
            "home_raw": home_raw,
            "away_raw": away_raw,
            "kickoff": format_kickoff(data.get("kickoff")),
            "c1": round(c1, 2),
            "cn": round(cn, 2),
            "c2": round(c2, 2),
        }

    return {
        "ligue": lig_match or home_lig,
        "is_cup": is_cup,
        "home_ligue": home_lig,
        "away_ligue": away_lig,
        "home_raw": home_raw,
        "away_raw": away_raw,
        "kickoff": format_kickoff(data.get("kickoff")),
        "c1": round(c1, 2),
        "cn": round(cn, 2),
        "c2": round(c2, 2),
    }

def _apply_ocr_result(res_ocr: dict, sig: str):
    if res_ocr.get("err"):
        st.session_state["_ocr_msg"] = ("err", res_ocr["err"])
        return
    _clear_stale_custom_csv()
    st.session_state["_last_ocr_sig"] = sig
    from clv_bookmaker import auto_update_clv_from_ocr
    clv_info = auto_update_clv_from_ocr(res_ocr)
    lig_det = res_ocr.get("ligue", "")
    is_coupe = bool(res_ocr.get("is_cup")) or bool(_CUP_RE.search(lig_det))
    ok_txt = f"{lig_det} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})"
    if clv_info:
        ok_txt += f"\n\n📈 **CLV actualisée :** {clv_info}"
    st.session_state["_ocr_msg"] = ("ok", ok_txt)
    st.session_state.pop("last_ana", None)
    st.session_state.pop("last_cup", None)
    if lig_det and not res_ocr.get("use_sportsdb"):
        st.session_state["a_lig"] = lig_det
    if is_coupe:
        if res_ocr.get("home_ligue"): st.session_state["a_cup_l1"] = res_ocr["home_ligue"]
        if res_ocr.get("away_ligue"): st.session_state["a_cup_l2"] = res_ocr["away_ligue"]
        st.session_state["tgl_cup"] = True
    else:
        st.session_state["tgl_cup"] = False
    st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""), bool(res_ocr.get("use_sportsdb")))
    st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
    c1, cn, c2 = float(res_ocr["c1"]), float(res_ocr["cn"]), float(res_ocr["c2"])
    st.session_state["_keep_cotes"] = (c1, cn, c2)
    st.session_state["cup_c1"], st.session_state["cup_cn"], st.session_state["cup_c2"] = c1, cn, c2
    st.rerun()

def render_ocr_box(fr: bool):
    from ocr_mobile_pad import render_mobile_fast_upload
    nonce = int(st.session_state.get("_ocr_retry_nonce", 0))
    raw = render_mobile_fast_upload(nonce=nonce)
    if raw is not None:
        sig = hashlib.md5(raw).hexdigest()
        if st.session_state.get("_last_ocr_sig") != sig:
            with st.spinner("🤖 Lecture IA de la capture..." if fr else "🤖 AI Vision reading..."):
                res_ocr = scan_bookmaker_image(raw, "image/jpeg", nonce=nonce)
            _apply_ocr_result(res_ocr, sig)

    ocr_msg = st.session_state.get("_ocr_msg")
    if isinstance(ocr_msg, tuple) and len(ocr_msg) == 2:
        (st.error if ocr_msg[0] == "err" else st.success)(ocr_msg[1])

    if st.button("🔄 Nouvelle capture" if fr else "🔄 New screenshot", key="ocr_retry_btn", use_container_width=True):
        _clear_stale_custom_csv()
        st.session_state.pop("_last_ocr_sig", None)
        st.session_state.pop("_ocr_msg", None)
        st.session_state.pop(f"_ocr_b64_bridge_{nonce}", None)
        st.session_state.pop("_last_saved_b64_len", None)
        st.session_state["_ocr_retry_nonce"] = nonce + 1
        st.rerun()

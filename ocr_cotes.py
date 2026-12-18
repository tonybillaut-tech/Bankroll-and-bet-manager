import base64, hashlib, re
import streamlit as st
from moteur import CHAMPIONNATS
from ocr_vision import shrink_image, format_kickoff, call_gemini_ocr

try:
    from onglets.team_aliases import best_team_match as _best_match
except ImportError:
    from team_aliases import best_team_match as _best_match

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

@st.cache_data(ttl=600, max_entries=8, show_spinner=False)
def scan_bookmaker_image(img_bytes: bytes, mime_type: str = "image/png") -> dict:
    small_bytes, clean_mime = shrink_image(img_bytes)
    data = call_gemini_ocr([{"inline_data": {"mime_type": clean_mime, "data": base64.b64encode(small_bytes).decode("utf-8")}}])
    if data.get("err"):
        return data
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
    return {"ligue": lig_match or home_lig, "is_cup": is_cup, "home_ligue": home_lig, "away_ligue": away_lig, "home_raw": str(data.get("home") or "").strip(), "away_raw": str(data.get("away") or "").strip(), "kickoff": format_kickoff(data.get("kickoff")), "c1": round(c1, 2), "cn": round(cn, 2), "c2": round(c2, 2)}

def match_teams_in_league(home_raw: str, away_raw: str, eqs: list):
    return _best_match(home_raw, eqs, 0.50), _best_match(away_raw, eqs, 0.50)

def _apply_ocr_result(res_ocr: dict, sig: str = ""):
    if res_ocr.get("err"):
        st.session_state["_ocr_msg"] = ("err", res_ocr["err"])
        return
    if sig:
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
    if fr:
        st.markdown("""<style>
        [data-testid="stFileUploader"] section button span, [data-testid="stFileUploader"] section button div { display: none !important; }
        [data-testid="stFileUploader"] section button::after { content: "Choisir une image"; font-size: 0.9rem !important; margin-left: 6px; }
        [data-testid="stFileUploader"] small, [data-testid="stFileUploaderDropzoneInstructions"] span { display: none !important; }
        </style>""", unsafe_allow_html=True)
    cap_img = st.file_uploader("📸 Import express par capture d'écran" if fr else "📸 Express fill via screenshot", key="ocr_img_up")
    if cap_img is not None:
        raw = cap_img.getvalue()
        sig = hashlib.md5(raw).hexdigest()
        already_done = (st.session_state.get("_last_ocr_sig") == sig)
        if not already_done or st.button("🚀 Lancer le pré-remplissage" if fr else "🚀 Run auto-fill", key="ocr_force_btn", type="primary", use_container_width=True):
            bar = st.progress(40, text="🤖 Lecture de la capture..." if fr else "🤖 AI Vision reading...")
            res_ocr = scan_bookmaker_image(raw, cap_img.type or "image/jpeg")
            bar.empty()
            _apply_ocr_result(res_ocr, sig)
    ocr_msg = st.session_state.pop("_ocr_msg", None)
    if isinstance(ocr_msg, tuple) and len(ocr_msg) == 2:
        (st.error if ocr_msg[0] == "err" else st.success)(ocr_msg[1])
    if st.button("🔄 Réessayer" if fr else "🔄 Retry", key="ocr_retry_btn", use_container_width=True):
        st.session_state.pop("_last_ocr_sig", None)
        scan_bookmaker_image.clear()
        st.rerun()

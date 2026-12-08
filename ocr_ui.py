import hashlib, time
import streamlit as st
from ocr_cotes import scan_bookmaker_image, _call_gemini


def _apply_ocr_result(res_ocr: dict):
    if res_ocr.get("err"):
        st.session_state["_ocr_msg"] = ("err", res_ocr["err"])
    else:
        lig_det = res_ocr.get("ligue", "")
        is_coupe = any(w in lig_det.lower() for w in ("champions", "europa", "conference", "coupe", "cup"))
        
        st.session_state["_ocr_msg"] = (
            "ok",
            f"{lig_det} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})",
        )
        st.session_state.pop("last_ana", None)
        if lig_det:
            st.session_state["a_lig"] = lig_det
            
        # Infos transmises à l'interface principale pour basculer en Mode Coupe si besoin
        st.session_state["_ocr_coupe_auto"] = {
            "force_coupe": is_coupe,
            "home_lig": res_ocr.get("home_ligue"),
            "away_lig": res_ocr.get("away_ligue"),
        }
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
            bar = st.progress(40, text="🤖 Analyse IA Vision..." if fr else "🤖 AI Vision reading...")
            res_ocr = scan_bookmaker_image(raw, cap_img.type or "image/jpeg")
            bar.empty()
            _apply_ocr_result(res_ocr)

    c_txt, c_btn = st.columns((3, 1))
    raw_txt = c_txt.text_input(
        "📋 Ou colle le texte du match" if fr else "📋 Or paste match text",
        key="ocr_txt_in",
        label_visibility="collapsed",
        placeholder="📋 Colle match + cotes (ex: Real - Barça 2.10 3.40 3.20)" if fr else "📋 Paste match + odds",
    )
    if c_btn.button("⚡ Remplir" if fr else "⚡ Fill", key="ocr_txt_go", use_container_width=True) and raw_txt.strip():
        bar = st.progress(40, text="🤖 Lecture IA..." if fr else "🤖 AI parsing...")
        res_ocr = _call_gemini([{"text": f"Texte bookmaker : {raw_txt.strip()}"}])
        bar.empty()
        _apply_ocr_result(res_ocr)

    msg = st.session_state.get("_ocr_msg")
    if isinstance(msg, tuple):
        if msg[0] == "err":
            st.error(msg[1])
            if st.button("🔄 Réessayer" if fr else "🔄 Retry", key="ocr_retry_btn", type="primary", use_container_width=True):
                st.session_state.pop("_last_ocr_sig", None)
                st.session_state.pop("_ocr_msg", None)
                if raw_txt.strip() and cap_img is None:
                    res_ocr = _call_gemini([{"text": f"Texte bookmaker : {raw_txt.strip()}"}])
                    _apply_ocr_result(res_ocr)
                st.rerun()
        else:
            st.info(f"📋 {msg[1]}")
            

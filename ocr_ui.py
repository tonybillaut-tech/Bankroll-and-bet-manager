import time, hashlib, streamlit as st
from ocr_cotes import scan_bookmaker_image

def render_ocr_box(fr: bool):
    cap_img = st.file_uploader(
        "📸 Import express par capture bookmaker" if fr else "📸 Express fill via bookmaker screenshot",
        key="ocr_img_up"
    )
    if cap_img is not None:
        raw = cap_img.getvalue()
        sig = hashlib.md5(raw).hexdigest()
        if st.session_state.get("_last_ocr_sig") != sig:
            st.session_state["_last_ocr_sig"] = sig
            bar = st.progress(20, text="🖼️ Image reçue, lecture IA..." if fr else "🖼️ Image received, AI reading...")
            res_ocr = scan_bookmaker_image(raw, cap_img.type or "image/jpeg")
            bar.progress(90, text="⚡ Traitement..." if fr else "⚡ Processing...")
            time.sleep(0.1)
            bar.empty()
            if res_ocr.get("err"):
                st.session_state["_ocr_msg"] = ("err", res_ocr["err"])
            else:
                st.session_state["_ocr_msg"] = ("ok", f"{res_ocr.get('ligue')} : {res_ocr.get('home_raw')} vs {res_ocr.get('away_raw')} ({res_ocr.get('c1')}/{res_ocr.get('cn')}/{res_ocr.get('c2')})")
                st.session_state.pop("last_ana", None)
                if res_ocr.get("ligue"):
                    st.session_state["a_lig"] = res_ocr["ligue"]
                st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
                st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
                st.session_state["_keep_cotes"] = (res_ocr["c1"], res_ocr["cn"], res_ocr["c2"])
                st.rerun()

    msg = st.session_state.get("_ocr_msg")
    if isinstance(msg, tuple):
        if msg[0] == "err":
            st.error(msg[1])
        else:
            st.info(f"📋 Dernière lecture : {msg[1]}")
            

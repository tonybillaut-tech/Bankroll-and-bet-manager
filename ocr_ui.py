import time, hashlib, streamlit as st
from ocr_cotes import scan_bookmaker_image

def render_ocr_box(fr: bool):
    if not st.toggle("📸 Remplissage express par capture bookmaker" if fr else "📸 Express fill via screenshot", key="tgl_ocr_box"):
        return

    cap_img = st.file_uploader("Choisis une capture d'écran" if fr else "Choose a screenshot", key="ocr_img_up")
    if cap_img is not None:
        raw = cap_img.getvalue()
        sig = hashlib.md5(raw).hexdigest()
        if st.session_state.get("_last_ocr_sig") != sig:
            st.session_state["_last_ocr_sig"] = sig
            bar = st.progress(15, text="🖼️ Préparation de la capture..." if fr else "🖼️ Preparing screenshot...")
            time.sleep(0.15)
            bar.progress(45, text="🤖 Lecture IA des équipes & cotes..." if fr else "🤖 AI reading teams & odds...")
            res_ocr = scan_bookmaker_image(raw, cap_img.type or "image/jpeg")
            if res_ocr.get("err"):
                bar.empty()
                st.session_state["_ocr_err"] = res_ocr["err"]
            else:
                bar.progress(90, text="✅ Remplissage automatique..." if fr else "✅ Auto-filling fields...")
                time.sleep(0.15)
                bar.empty()
                st.session_state.pop("_ocr_err", None)
                st.session_state.pop("last_ana", None)
                if res_ocr.get("ligue"):
                    st.session_state["a_lig"] = res_ocr["ligue"]
                st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
                st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
                st.session_state["_keep_cotes"] = (res_ocr["c1"], res_ocr["cn"], res_ocr["c2"])
                st.rerun()

    if st.session_state.get("_ocr_err"):
        st.error(st.session_state["_ocr_err"])
        

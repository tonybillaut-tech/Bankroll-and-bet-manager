import base64, streamlit as st
import streamlit.components.v1 as components
from ocr_cotes import scan_bookmaker_image

def render_ocr_box(fr: bool):
    if not st.toggle("📸 Remplissage express par capture bookmaker" if fr else "📸 Express fill via screenshot", key="tgl_ocr_box"):
        return
    b64_up = st.query_params.get("_img_b64", "")
    if b64_up:
        del st.query_params["_img_b64"]
        with st.spinner("🔍 Lecture de la capture..."):
            res_ocr = scan_bookmaker_image(base64.b64decode(b64_up), "image/jpeg")
        if res_ocr.get("err"):
            st.session_state["_ocr_err"] = res_ocr["err"]
        else:
            st.session_state.pop("_ocr_err", None)
            st.session_state.pop("last_ana", None)
            if res_ocr.get("ligue"):
                st.session_state["a_lig"] = res_ocr["ligue"]
            st.session_state["_ocr_teams"] = (res_ocr.get("home_raw", ""), res_ocr.get("away_raw", ""), res_ocr.get("kickoff", ""))
            st.session_state["_keep_kickoff"] = res_ocr.get("kickoff", "")
            st.session_state["_keep_cotes"] = (res_ocr["c1"], res_ocr["cn"], res_ocr["c2"])
            st.rerun()
    components.html("""<input type="file" id="f" accept="*/*" style="color:white;font-size:15px;"><div id="st" style="color:#aaa;font-size:13px;margin-top:6px;">Choisis une capture d'écran</div><script>document.getElementById('f').onchange=function(e){const file=e.target.files[0];if(!file)return;document.getElementById('st').innerText="Envoi en cours...";const r=new FileReader();r.onload=function(ev){const i=new Image();i.onload=function(){const c=document.createElement('canvas'),s=Math.min(1,340/Math.max(i.width,i.height));c.width=i.width*s;c.height=i.height*s;c.getContext('2d').drawImage(i,0,0,c.width,c.height);const b=c.toDataURL('image/jpeg',0.38).split(',')[1];const a=document.createElement('a');a.href='?_img_b64='+encodeURIComponent(b);a.target='_top';document.body.appendChild(a);a.click();};i.src=ev.target.result;};r.readAsDataURL(file);};</script>""", height=70)
    if st.session_state.get("_ocr_err"):
        st.error(st.session_state["_ocr_err"])
        

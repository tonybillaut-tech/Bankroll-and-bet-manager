import base64
import streamlit as st
import streamlit.components.v1 as components
from i18n import get_lang
from state_sync import save_user_workspace

def _get_html_pad(fr: bool, nonce: int = 0) -> str:
    title = "📲 Sélection rapide mobile" if fr else "📲 Mobile quick upload"
    sub = (
        "Importez une capture d'écran de votre bookmaker (match + cotes 1N2)"
        if fr else
        "Upload a screenshot from your bookmaker (match + 1X2 odds)"
    )
    bridge_lbl = f"OCR_B64_BRIDGE_{nonce}"
    return f"""<!-- nonce:{nonce} -->
<div style="font-family:sans-serif;display:flex;flex-direction:column;gap:5px;">
  <label style="background:#1e293b;color:#f8fafc;border:1px dashed #3b82f6;border-radius:10px;padding:11px 12px;text-align:center;cursor:pointer;display:flex;flex-direction:column;gap:3px;">
    <span style="font-weight:600;font-size:14px;">{title}</span>
    <span style="color:#94a3b8;font-size:11.5px;font-weight:400;">{sub}</span>
    <input id="f_in" type="file" accept="image/*" style="display:none" />
  </label>
  <div id="st_txt" style="color:#94a3b8;font-size:12px;text-align:center;"></div>
</div>
<script>
const fin = document.getElementById('f_in');
const stx = document.getElementById('st_txt');
fin.addEventListener('change', (e) => {{
  const file = e.target.files && e.target.files[0];
  if (!file) return;
  stx.textContent = "⏳ Compression...";
  const reader = new FileReader();
  reader.onload = (ev) => {{
    const img = new Image();
    img.onload = () => {{
      const scale = Math.min(1, 850 / img.width);
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
      const b64 = canvas.toDataURL('image/jpeg', 0.70).split(',')[1];
      const doc = window.parent.document;
      const inp = doc.querySelector('input[aria-label="{bridge_lbl}"]');
      if (inp) {{
        inp.focus();
        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
        setter.call(inp, b64);
        inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
        inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
        inp.blur();
        stx.textContent = "✅ Transmission à l'IA...";
      }} else {{
        stx.textContent = "⚠️ Champ pont introuvable";
      }}
      fin.value = "";
    }};
    img.src = ev.target.result;
  }};
  reader.readAsDataURL(file);
}});
</script>
"""

def render_mobile_fast_upload(nonce: int = 0) -> bytes | None:
    fr = (get_lang() == "fr")
    bridge_lbl = f"OCR_B64_BRIDGE_{nonce}"
    bridge_key = f"_ocr_b64_bridge_{nonce}"
    st.markdown(
        f"""<style>div[data-testid="stTextInput"]:has(input[aria-label="{bridge_lbl}"]){{height:0;overflow:hidden;opacity:0;margin:0;padding:0;}}</style>""",
        unsafe_allow_html=True,
    )
    b64_val = st.text_input(bridge_lbl, key=bridge_key, label_visibility="collapsed")
    components.html(_get_html_pad(fr, nonce=nonce), height=82)
    if b64_val and len(b64_val) > 100:
        try:
            raw_bytes = base64.b64decode(b64_val)
            if st.session_state.get("_last_saved_b64_len") != len(b64_val):
                st.session_state["_last_saved_b64_len"] = len(b64_val)
                current_user = st.session_state.get("user") or st.query_params.get("u")
                if current_user:
                    save_user_workspace(current_user, {"_ocr_b64_bridge": b64_val})
            return raw_bytes
        except Exception:
            return None
    return None

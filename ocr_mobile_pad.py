import base64
import streamlit as st
import streamlit.components.v1 as components

_HTML_PAD = """
<div style="font-family:sans-serif;display:flex;flex-direction:column;gap:8px;">
  <label style="background:#1e293b;color:#f8fafc;border:1px dashed #3b82f6;border-radius:10px;padding:12px;text-align:center;cursor:pointer;font-weight:600;font-size:14px;">
    📲 Sélection rapide mobile (anti-coupure)
    <input id="f_in" type="file" accept="image/*" style="display:none" />
  </label>
  <div id="st_txt" style="color:#94a3b8;font-size:12px;text-align:center;"></div>
</div>
<script>
const fin = document.getElementById('f_in');
const stx = document.getElementById('st_txt');
fin.addEventListener('change', (e) => {
  const file = e.target.files && e.target.files[0];
  if (!file) return;
  stx.textContent = "⏳ Compression locale...";
  const reader = new FileReader();
  reader.onload = (ev) => {
    const img = new Image();
    img.onload = () => {
      const maxW = 900;
      const scale = Math.min(1, maxW / img.width);
      const canvas = document.createElement('canvas');
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
      const b64 = canvas.toDataURL('image/jpeg', 0.72).split(',')[1];
      const doc = window.parent.document;
      const inp = doc.querySelector('input[aria-label="OCR_B64_BRIDGE"]');
      if (inp) {
        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
        setter.call(inp, b64);
        inp.dispatchEvent(new Event('input', { bubbles: true }));
        stx.textContent = "✅ Image envoyée !";
      }
    };
    img.src = ev.target.result;
  };
  reader.readAsDataURL(file);
});
</script>
"""

def render_mobile_fast_upload() -> bytes | None:
    st.markdown("""<style>div[data-testid="stTextInput"]:has(input[aria-label="OCR_B64_BRIDGE"]){display:none!important;}</style>""", unsafe_allow_html=True)
    components.html(_HTML_PAD, height=68)
    b64_val = st.text_input("OCR_B64_BRIDGE", key="_ocr_b64_bridge", label_visibility="collapsed")
    if b64_val and len(b64_val) > 100:
        try:
            return base64.b64decode(b64_val)
        except Exception:
            return None
    return None

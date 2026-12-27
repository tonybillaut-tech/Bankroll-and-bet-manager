import base64
import json
import streamlit as st
from database import save_db
from algo_studio_draft import (
    _DRAFT_KEY,
    _ws_sync,
    clear_studio_draft,
    json_clean,
    restore_studio_draft_if_needed,
    sanitize_genes,
    save_studio_draft,
)

def mobile_download_link(raw_str: str, filename: str, label: str, mime: str = "text/csv"):
    b64 = base64.b64encode(raw_str.encode("utf-8-sig")).decode("ascii")
    href = f"data:{mime};charset=utf-8;base64,{b64}"
    st.markdown(f'<a href="{href}" download="{filename}" style="display:block;text-align:center;padding:0.55rem 1rem;background:#1e293b;color:#f8fafc;border:1px solid #475569;border-radius:0.5rem;text-decoration:none;font-weight:600;margin-bottom:0.5rem;">{label}</a>', unsafe_allow_html=True)

def persist_custom_algos(db: dict, ukey: str, saved_algos: dict):
    full = dict(saved_algos)
    if isinstance(st.session_state.get("_st_saved_draft"), dict) and st.session_state["_st_saved_draft"]:
        full[_DRAFT_KEY] = st.session_state["_st_saved_draft"]
    st.session_state["_local_custom_algos"] = {k: v for k, v in full.items() if k != _DRAFT_KEY}
    if ukey and isinstance(db, dict) and isinstance(db.get(ukey), dict):
        db[ukey]["custom_algos"] = full
        save_db({ukey: db[ukey]})

def render_json_box(db: dict, ukey: str, saved_algos: dict, algo_name: str, genes_cur: dict, fr: bool):
    with st.expander("📤 Exporter ou Importer un algorithme (.json)" if fr else "📤 Export or Import an algorithm (.json)"):
        export_payload = json.dumps({"name": algo_name or "Custom_IA", "genes": json_clean(genes_cur)}, indent=2, ensure_ascii=False)
        safe_fn = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in (algo_name or "custom_ia")) + ".json"
        mobile_download_link(export_payload, safe_fn, "⬇️ Télécharger ce modèle (.json)" if fr else "⬇️ Download this model (.json)", mime="application/json")
        up_json = st.file_uploader("📥 Importer un fichier .json" if fr else "📥 Upload a .json file", type=["json"], key="st_up_json")
        if up_json is not None:
            sig = f"{up_json.name}:{up_json.size}"
            if st.session_state.get("_st_last_json_sig") != sig:
                try:
                    data_j = json.loads(up_json.getvalue().decode("utf-8", errors="ignore"))
                    if not isinstance(data_j, dict):
                        raise ValueError("Le fichier JSON doit contenir un objet.")
                    j_name = str(data_j.get("name") or up_json.name.replace(".json", "")).strip() or "Custom_IA"
                    raw_genes = data_j.get("genes") if isinstance(data_j.get("genes"), dict) else data_j
                    saved_algos[j_name] = sanitize_genes(raw_genes)
                    persist_custom_algos(db, ukey, saved_algos)
                    st.session_state["_st_last_json_sig"] = sig
                    st.success(f"✅ Modèle **{j_name}** importé et sauvegardé !" if fr else f"✅ Model **{j_name}** imported and saved!")
                except Exception as e:
                    st.error(f"Erreur JSON : {e}")


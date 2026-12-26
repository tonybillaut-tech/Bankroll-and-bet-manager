import base64
import json
import os
import requests
import streamlit as st
from database import save_db, SUPABASE_URL, _sb_headers
from custom_algo import DEFAULT_GENES

def mobile_download_link(raw_str: str, filename: str, label: str, mime: str = "text/csv"):
    b64 = base64.b64encode(raw_str.encode("utf-8-sig")).decode("ascii")
    href = f"data:{mime};charset=utf-8;base64,{b64}"
    st.markdown(f'<a href="{href}" download="{filename}" style="display:block;text-align:center;padding:0.55rem 1rem;background:#1e293b;color:#f8fafc;border:1px solid #475569;border-radius:0.5rem;text-decoration:none;font-weight:600;margin-bottom:0.5rem;">{label}</a>', unsafe_allow_html=True)

def persist_custom_algos(db: dict, ukey: str, saved_algos: dict):
    st.session_state["_local_custom_algos"] = saved_algos
    if ukey and isinstance(db.get(ukey), dict):
        db[ukey]["custom_algos"] = saved_algos
        save_db({ukey: db[ukey]})

def _ws_sync(ukey: str, draft_payload: dict | None = None) -> dict:
    clean_u = str(ukey or "").strip().lower()
    if not clean_u or not SUPABASE_URL:
        return {}
    ep = f"{SUPABASE_URL}/rest/v1/user_workspace"
    try:
        r = requests.get(ep, headers=_sb_headers(), params={"workspace_id": f"eq.{clean_u}", "select": "draft_state"}, timeout=6)
        cur_ws = (r.json()[0].get("draft_state") or {}) if (r.status_code == 200 and r.json()) else {}
        if draft_payload is None:
            return cur_ws.get("_studio_draft") or {}
        cur_ws["_studio_draft"] = draft_payload
        hdrs = {**_sb_headers(), "Prefer": "resolution=merge-duplicates"}
        requests.post(ep, headers=hdrs, json={"workspace_id": clean_u, "draft_state": cur_ws}, timeout=6)
        return draft_payload
    except Exception:
        return {}

def save_studio_draft(db: dict, ukey: str, genes_cur: dict):
    if not ukey:
        return
    last_bt, last_bk = st.session_state.get("st_last_bt"), st.session_state.get("st_last_bk")
    draft = {
        "algo_name": st.session_state.get("st_algo_name", ""),
        "loaded_name": st.session_state.get("_st_loaded_name", ""),
        "edit_sel": st.session_state.get("st_edit_sel", ""),
        "model_confirmed": bool(st.session_state.get("st_model_confirmed")),
        "confirmed_name": st.session_state.get("_st_confirmed_name", ""),
        "wizard_step": int(st.session_state.get("st_wizard_step", 0)),
        "eval_mode": st.session_state.get("st_eval_mode", ""),
        "test_lig": st.session_state.get("st_test_lig", ""),
        "sample_a_keys": st.session_state.get("st_sample_a_keys") or [],
        "bk_baseline": st.session_state.get("st_bk_baseline"),
        "last_bt": list(last_bt) if isinstance(last_bt, tuple) else None,
        "last_bk": list(last_bk) if isinstance(last_bk, tuple) else None,
        "genes": genes_cur,
    }
    _ws_sync(ukey, draft)

def restore_studio_draft_if_needed(u_data: dict, apply_genes_fn, ukey: str = ""):
    if st.session_state.get("_st_draft_restored"):
        return
    st.session_state["_st_draft_restored"] = True
    if any(st.session_state.get(k) for k in ("st_bk_baseline", "st_last_bt", "st_last_bk", "st_model_confirmed")):
        return
    draft = _ws_sync(ukey) or (u_data.get("_studio_draft") if isinstance(u_data, dict) else None)
    if not isinstance(draft, dict) or not draft:
        return
    for k_s, k_d in (("st_algo_name", "algo_name"), ("_st_loaded_name", "loaded_name"), ("st_edit_sel", "edit_sel"), ("st_eval_mode", "eval_mode"), ("st_test_lig", "test_lig")):
        if draft.get(k_d):
            st.session_state[k_s] = draft[k_d]
    if draft.get("model_confirmed"):
        st.session_state["st_model_confirmed"] = True
        st.session_state["_st_confirmed_name"] = draft.get("confirmed_name") or draft.get("algo_name", "")
    if draft.get("wizard_step") is not None:
        st.session_state["st_wizard_step"] = int(draft["wizard_step"])
    if isinstance(draft.get("sample_a_keys"), list) and draft["sample_a_keys"]:
        st.session_state["st_sample_a_keys"] = draft["sample_a_keys"]
    if isinstance(draft.get("bk_baseline"), dict):
        st.session_state["st_bk_baseline"] = draft["bk_baseline"]
    if isinstance(draft.get("last_bt"), (list, tuple)) and len(draft["last_bt"]) == 2:
        st.session_state["st_last_bt"] = tuple(draft["last_bt"])
    if isinstance(draft.get("last_bk"), (list, tuple)) and len(draft["last_bk"]) == 2:
        st.session_state["st_last_bk"] = tuple(draft["last_bk"])
    if isinstance(draft.get("genes"), dict):
        apply_genes_fn(draft["genes"])

def clear_studio_draft(db: dict, ukey: str):
    if ukey:
        _ws_sync(ukey, {})

def render_json_box(db: dict, ukey: str, saved_algos: dict, algo_name: str, genes_cur: dict, fr: bool):
    with st.expander("📤 Exporter ou Importer un algorithme (.json)" if fr else "📤 Export or Import an algorithm (.json)"):
        export_payload = json.dumps({"name": algo_name or "Custom_IA", "genes": genes_cur}, indent=2, ensure_ascii=False)
        safe_fn = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in (algo_name or "custom_ia")) + ".json"
        mobile_download_link(export_payload, safe_fn, "⬇️ Télécharger ce modèle (.json)" if fr else "⬇️ Download this model (.json)", mime="application/json")
        up_json = st.file_uploader("📥 Importer un fichier .json" if fr else "📥 Upload a .json file", type=["json"], key="st_up_json")
        if up_json is not None:
            try:
                data_j = json.loads(up_json.getvalue().decode("utf-8", errors="ignore"))
                j_name = str(data_j.get("name") or up_json.name.replace(".json", "")).strip()
                j_genes = {**DEFAULT_GENES, **(data_j.get("genes") or data_j)}
                saved_algos[j_name] = j_genes
                persist_custom_algos(db, ukey, saved_algos)
                st.success(f"✅ Modèle **{j_name}** importé et sauvegardé !" if fr else f"✅ Model **{j_name}** imported and saved!")
            except Exception as e:
                st.error(f"Erreur JSON : {e}")


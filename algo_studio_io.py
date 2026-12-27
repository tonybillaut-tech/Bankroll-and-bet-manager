import base64
import json
import requests
import streamlit as st
from database import save_db, SUPABASE_URL, _sb_headers
from custom_algo import DEFAULT_GENES, FORMULA_LABELS

_GENE_BOUNDS = {
    "window": (3, 30, int),
    "vnd_weight": (0.0, 1.0, float),
    "home_boost": (0.5, 2.0, float),
    "draw_sens": (0.5, 2.0, float),
    "decay": (0.5, 1.0, float),
    "min_prob": (30.0, 85.0, float),
}

def _sanitize_genes(raw: dict) -> dict:
    clean = dict(DEFAULT_GENES)
    if not isinstance(raw, dict):
        return clean
    if str(raw.get("formula") or "") in FORMULA_LABELS:
        clean["formula"] = str(raw["formula"])
    for k, (lo, hi, cast) in _GENE_BOUNDS.items():
        if k in raw and raw[k] is not None:
            try:
                val = cast(float(raw[k]))
                clean[k] = max(lo, min(hi, val))
            except (ValueError, TypeError):
                pass
    return clean

def _json_clean(val):
    if isinstance(val, dict):
        return {str(k): _json_clean(v) for k, v in val.items()}
    if isinstance(val, (list, tuple, set)):
        return [_json_clean(v) for v in val]
    if hasattr(val, "item"):
        try:
            return val.item()
        except Exception:
            pass
    if isinstance(val, (str, int, float, bool)) or val is None:
        return val
    return str(val)

def mobile_download_link(raw_str: str, filename: str, label: str, mime: str = "text/csv"):
    b64 = base64.b64encode(raw_str.encode("utf-8-sig")).decode("ascii")
    href = f"data:{mime};charset=utf-8;base64,{b64}"
    st.markdown(f'<a href="{href}" download="{filename}" style="display:block;text-align:center;padding:0.55rem 1rem;background:#1e293b;color:#f8fafc;border:1px solid #475569;border-radius:0.5rem;text-decoration:none;font-weight:600;margin-bottom:0.5rem;">{label}</a>', unsafe_allow_html=True)

def persist_custom_algos(db: dict, ukey: str, saved_algos: dict):
    st.session_state["_local_custom_algos"] = saved_algos
    if ukey and isinstance(db.get(ukey), dict):
        db[ukey]["custom_algos"] = saved_algos
        save_db({ukey: db[ukey]})

def _ws_sync(ukey: str, draft_payload: dict | None = None, raise_on_err: bool = False) -> dict:
    clean_u = str(ukey or "").strip().lower()
    if not clean_u or not SUPABASE_URL:
        return {}
    ep = f"{SUPABASE_URL}/rest/v1/user_workspace"
    try:
        r = requests.get(ep, headers=_sb_headers(), params={"workspace_id": f"eq.{clean_u}", "select": "draft_state"}, timeout=8)
        if r.status_code != 200:
            if raise_on_err:
                raise RuntimeError(f"Supabase GET HTTP {r.status_code}")
            return {}
        rows = r.json() or []
        cur_ws = (rows[0].get("draft_state") or {}) if rows else {}
        if not isinstance(cur_ws, dict):
            cur_ws = {}
        if draft_payload is None:
            return cur_ws.get("_studio_draft") or {}
        cur_ws["_studio_draft"] = _json_clean(draft_payload)
        hdrs = {**_sb_headers(), "Prefer": "resolution=merge-duplicates"}
        pr = requests.post(ep, headers=hdrs, json={"workspace_id": clean_u, "draft_state": cur_ws}, timeout=8)
        if pr.status_code not in (200, 201, 204):
            # Fallback PATCH si la ligne existe déjà sans contrainte upsert
            requests.patch(ep, headers=_sb_headers(), params={"workspace_id": f"eq.{clean_u}"}, json={"draft_state": cur_ws}, timeout=8)
        return draft_payload
    except Exception:
        if raise_on_err:
            raise
        return {}

def save_studio_draft(db: dict, ukey: str, genes_cur: dict):
    if not ukey:
        return
    last_bt = st.session_state.get("st_last_bt")
    last_bk = st.session_state.get("st_last_bk")
    bench_res = st.session_state.get("_st_engine_bench_res")
    draft = _json_clean({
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
        "engine_bench_res": list(bench_res) if isinstance(bench_res, tuple) else None,
        "genes": genes_cur,
    })
    # 1. Sauvegarde fiable dans le profil utilisateur (db[ukey])
    if isinstance(db, dict) and isinstance(db.get(ukey), dict):
        db[ukey]["_studio_draft"] = draft
        try:
            save_db({ukey: db[ukey]})
        except Exception:
            pass
    # 2. Synchronisation secondaire workspace
    _ws_sync(ukey, draft)

def restore_studio_draft_if_needed(u_data: dict, apply_genes_fn, ukey: str = ""):
    if st.session_state.get("_st_draft_restored"):
        return
    if any(st.session_state.get(k) for k in ("st_bk_baseline", "st_last_bt", "st_last_bk", "st_model_confirmed")):
        st.session_state["_st_draft_restored"] = True
        return
    draft = u_data.get("_studio_draft") if isinstance(u_data, dict) and isinstance(u_data.get("_studio_draft"), dict) else None
    if not draft and ukey:
        try:
            draft = _ws_sync(ukey, raise_on_err=False)
        except Exception:
            draft = None
    st.session_state["_st_draft_restored"] = True
    if not isinstance(draft, dict) or not draft:
        return
    for k_s, k_d in (("st_algo_name", "algo_name"), ("_st_loaded_name", "loaded_name"), ("st_edit_sel", "edit_sel"), ("st_eval_mode", "eval_mode"), ("st_test_lig", "test_lig")):
        if draft.get(k_d):
            st.session_state[k_s] = draft[k_d]
    if draft.get("model_confirmed"):
        st.session_state["st_model_confirmed"] = True
        st.session_state["_st_confirmed_name"] = draft.get("confirmed_name") or draft.get("algo_name", "")
    if draft.get("wizard_step") is not None:
        w_step = int(draft["wizard_step"])
        st.session_state["st_wizard_step"] = w_step
        if w_step > 0 and (draft.get("algo_name") or draft.get("confirmed_name")):
            st.session_state["st_model_confirmed"] = True
            st.session_state["_st_confirmed_name"] = draft.get("confirmed_name") or draft.get("algo_name", "")
    if isinstance(draft.get("sample_a_keys"), list) and draft["sample_a_keys"]:
        st.session_state["st_sample_a_keys"] = draft["sample_a_keys"]
    if isinstance(draft.get("bk_baseline"), dict):
        st.session_state["st_bk_baseline"] = draft["bk_baseline"]
    if isinstance(draft.get("last_bt"), (list, tuple)) and len(draft["last_bt"]) == 2:
        st.session_state["st_last_bt"] = tuple(draft["last_bt"])
    if isinstance(draft.get("last_bk"), (list, tuple)) and len(draft["last_bk"]) == 2:
        st.session_state["st_last_bk"] = tuple(draft["last_bk"])
    if isinstance(draft.get("engine_bench_res"), (list, tuple)) and len(draft["engine_bench_res"]) == 2:
        st.session_state["_st_engine_bench_res"] = tuple(draft["engine_bench_res"])
    if isinstance(draft.get("genes"), dict):
        apply_genes_fn(_sanitize_genes(draft["genes"]))

def clear_studio_draft(db: dict, ukey: str):
    if ukey:
        if isinstance(db, dict) and isinstance(db.get(ukey), dict):
            db[ukey].pop("_studio_draft", None)
            try:
                save_db({ukey: db[ukey]})
            except Exception:
                pass
        _ws_sync(ukey, {})

def render_json_box(db: dict, ukey: str, saved_algos: dict, algo_name: str, genes_cur: dict, fr: bool):
    with st.expander("📤 Exporter ou Importer un algorithme (.json)" if fr else "📤 Export or Import an algorithm (.json)"):
        export_payload = json.dumps({"name": algo_name or "Custom_IA", "genes": _json_clean(genes_cur)}, indent=2, ensure_ascii=False)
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
                    j_genes = _sanitize_genes(raw_genes)
                    saved_algos[j_name] = j_genes
                    persist_custom_algos(db, ukey, saved_algos)
                    st.session_state["_st_last_json_sig"] = sig
                    st.success(f"✅ Modèle **{j_name}** importé et sauvegardé !" if fr else f"✅ Model **{j_name}** imported and saved!")
                except Exception as e:
                    st.error(f"Erreur JSON : {e}")

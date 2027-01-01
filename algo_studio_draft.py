import streamlit as st
from database import load_db, save_db
from custom_algo import DEFAULT_GENES, FORMULA_LABELS

_DRAFT_KEY = "__draft__"

_GENE_BOUNDS = {
    "window": (3, 30, int),
    "vnd_weight": (0.0, 1.0, float),
    "home_boost": (0.5, 2.0, float),
    "draw_sens": (0.5, 2.0, float),
    "decay": (0.5, 1.0, float),
    "min_prob": (30.0, 85.0, float),
}

def sanitize_genes(raw: dict) -> dict:
    clean = dict(DEFAULT_GENES)
    if not isinstance(raw, dict):
        return clean
    if str(raw.get("formula") or "") in FORMULA_LABELS:
        clean["formula"] = str(raw["formula"])
    for k, (lo, hi, cast) in _GENE_BOUNDS.items():
        if k in raw and raw[k] is not None:
            try:
                clean[k] = max(lo, min(hi, cast(float(raw[k]))))
            except (ValueError, TypeError):
                pass
    return clean

def json_clean(val):
    if isinstance(val, dict):
        return {str(k): json_clean(v) for k, v in val.items()}
    if isinstance(val, (list, tuple, set)):
        return [json_clean(v) for v in val]
    if hasattr(val, "item"):
        try:
            return val.item()
        except Exception:
            pass
    return val if isinstance(val, (str, int, float, bool)) or val is None else str(val)

def _ws_sync(ukey: str, draft_payload: dict | None = None, raise_on_err: bool = False) -> dict:
    clean_u = str(ukey or "").strip()
    if not clean_u:
        return {}
    try:
        cur_db = load_db() or {}
        real_u = next((k for k in cur_db if not str(k).startswith("_") and str(k).lower() == clean_u.lower()), clean_u)
        udata = cur_db.get(real_u) if isinstance(cur_db.get(real_u), dict) else {}
        if draft_payload is None:
            d = udata.get("_studio_draft")
            return d if isinstance(d, dict) else {}
        cleaned = json_clean(draft_payload)
        udata["_studio_draft"] = cleaned
        save_db({real_u: udata})
        return cleaned
    except Exception:
        if raise_on_err:
            raise
        return {}

def save_studio_draft(db: dict, ukey: str, genes_cur: dict):
    if not ukey:
        return
    last_bt, last_bk, bench_res = st.session_state.get("st_last_bt"), st.session_state.get("st_last_bk"), st.session_state.get("_st_engine_bench_res")
    draft = json_clean({
        "algo_name": st.session_state.get("st_algo_name", ""),
        "loaded_name": st.session_state.get("_st_loaded_name", ""),
        "edit_sel": st.session_state.get("st_edit_sel", ""),
        "model_confirmed": bool(st.session_state.get("st_model_confirmed")),
        "confirmed_name": st.session_state.get("_st_confirmed_name", ""),
        "wizard_step": int(st.session_state.get("st_wizard_step", 0)),
        "eval_mode": st.session_state.get("st_eval_mode", ""),
        "eval_is_csv_a": bool(st.session_state.get("st_eval_is_csv_a")),
        "sample_a_csv_path": st.session_state.get("st_sample_a_csv_path", ""),
        "sample_a_csv_name": st.session_state.get("st_sample_a_csv_name", ""),
        "test_lig": st.session_state.get("st_test_lig", ""),
        "sample_a_keys": st.session_state.get("st_sample_a_keys") or [],
        "bk_baseline": st.session_state.get("st_bk_baseline"),
        "last_bt": list(last_bt) if isinstance(last_bt, tuple) else None,
        "last_bk": list(last_bk) if isinstance(last_bk, tuple) else None,
        "engine_bench_res": list(bench_res) if isinstance(bench_res, tuple) else None,
        "genes": genes_cur,
    })
    st.session_state["_st_saved_draft"] = draft
    if isinstance(db, dict) and isinstance(db.get(ukey), dict):
        full = dict(db[ukey].get("custom_algos") or {})
        full[_DRAFT_KEY] = draft
        db[ukey]["custom_algos"] = full
        db[ukey]["_studio_draft"] = draft
        try:
            save_db({ukey: db[ukey]})
        except Exception:
            pass

def restore_studio_draft_if_needed(u_data: dict, apply_genes_fn, ukey: str = ""):
    if st.session_state.get("_st_draft_restored"):
        return
    if any(st.session_state.get(k) for k in ("st_bk_baseline", "st_last_bt", "st_last_bk", "st_model_confirmed")):
        st.session_state["_st_draft_restored"] = True
        return
    draft = u_data.get("_studio_draft") if isinstance(u_data, dict) and isinstance(u_data.get("_studio_draft"), dict) else None
    if not draft and isinstance(u_data, dict) and isinstance(u_data.get("custom_algos"), dict):
        d_ca = u_data["custom_algos"].get(_DRAFT_KEY)
        if isinstance(d_ca, dict):
            draft = d_ca
    st.session_state["_st_draft_restored"] = True
    if not isinstance(draft, dict) or not draft:
        return
    st.session_state["_st_saved_draft"] = draft
    for k_s, k_d in (
        ("st_algo_name", "algo_name"), ("_st_loaded_name", "loaded_name"),
        ("st_edit_sel", "edit_sel"), ("st_eval_mode", "eval_mode"),
        ("st_test_lig", "test_lig"), ("st_sample_a_csv_path", "sample_a_csv_path"),
        ("st_sample_a_csv_name", "sample_a_csv_name"),
    ):
        if draft.get(k_d):
            st.session_state[k_s] = draft[k_d]
    if "eval_is_csv_a" in draft:
        st.session_state["st_eval_is_csv_a"] = bool(draft["eval_is_csv_a"])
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
        apply_genes_fn(sanitize_genes(draft["genes"]))

def clear_studio_draft(db: dict, ukey: str):
    st.session_state.pop("_st_saved_draft", None)
    if ukey and isinstance(db, dict) and isinstance(db.get(ukey), dict):
        full = dict(db[ukey].get("custom_algos") or {})
        full.pop(_DRAFT_KEY, None)
        db[ukey]["custom_algos"] = full
        db[ukey].pop("_studio_draft", None)
        try:
            save_db({ukey: db[ukey]})
        except Exception:
            pass

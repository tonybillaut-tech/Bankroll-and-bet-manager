import json
import pandas as pd
import streamlit as st
from database import save_db

def _build_ana_payload() -> dict:
    step = int(st.session_state.get("ana_step", 1))
    last_ana = st.session_state.get("last_ana")
    if isinstance(last_ana, dict) and last_ana.get("eq1") and step < 3:
        step = 3
    if step <= 1 and not isinstance(last_ana, dict):
        return {}
    c3 = st.session_state.get("_keep_cotes")
    payload = {
        "ana_step": step,
        "a_lig": st.session_state.get("a_lig", ""),
        "a_eq1": st.session_state.get("a_eq1", ""),
        "a_eq2": st.session_state.get("a_eq2", ""),
        "ana_moteur": st.session_state.get("ana_moteur", ""),
        "_keep_cotes": list(c3) if isinstance(c3, (list, tuple)) else None,
        "_keep_kickoff": str(st.session_state.get("_keep_kickoff") or ""),
        "last_ana": last_ana if isinstance(last_ana, dict) else None,
    }
    cdf = st.session_state.get("custom_df")
    if isinstance(cdf, pd.DataFrame) and not cdf.empty and str(payload["a_lig"]).startswith("📂"):
        payload["custom_df_rows"] = cdf.to_dict(orient="records")
        payload["custom_df_attrs"] = dict(cdf.attrs or {})
        payload["_custom_df_label"] = str(st.session_state.get("_custom_df_label") or "")
    return payload

def restore_ana_draft_if_needed(db: dict, user: str, u: dict):
    if st.session_state.get("_ana_draft_restored"):
        return
    st.session_state["_ana_draft_restored"] = True
    if int(st.session_state.get("ana_step", 1)) > 1 or isinstance(st.session_state.get("last_ana"), dict):
        return
    draft = (u or {}).get("_ana_draft") if isinstance(u, dict) else None
    if not isinstance(draft, dict) or not draft:
        return
    if draft.get("a_lig"):
        st.session_state["a_lig"] = draft["a_lig"]
    if draft.get("a_eq1"):
        st.session_state["a_eq1"] = draft["a_eq1"]
    if draft.get("a_eq2"):
        st.session_state["a_eq2"] = draft["a_eq2"]
    if draft.get("ana_moteur"):
        st.session_state["ana_moteur"] = draft["ana_moteur"]
    if isinstance(draft.get("_keep_cotes"), list) and len(draft["_keep_cotes"]) == 3:
        st.session_state["_keep_cotes"] = tuple(draft["_keep_cotes"])
    if draft.get("_keep_kickoff"):
        st.session_state["_keep_kickoff"] = st.session_state["ana_ko_in"] = str(draft["_keep_kickoff"])
    if isinstance(draft.get("last_ana"), dict):
        st.session_state["last_ana"] = draft["last_ana"]
    if isinstance(draft.get("custom_df_rows"), list) and draft["custom_df_rows"]:
        cdf = pd.DataFrame(draft["custom_df_rows"])
        if isinstance(draft.get("custom_df_attrs"), dict):
            cdf.attrs.update(draft["custom_df_attrs"])
        st.session_state["custom_df"] = cdf
        st.session_state["_custom_df_label"] = str(draft.get("_custom_df_label") or "")
    st.session_state["ana_step"] = int(draft.get("ana_step") or (3 if isinstance(draft.get("last_ana"), dict) else 1))

def save_ana_draft(db: dict, user: str, u: dict):
    if not user or not isinstance(db, dict):
        return
    payload = _build_ana_payload()
    sig = json.dumps(payload, sort_keys=True, default=str)
    if sig == st.session_state.get("_ana_draft_sig"):
        return
    st.session_state["_ana_draft_sig"] = sig
    u_copy = dict(u) if isinstance(u, dict) else {}
    u_copy["_ana_draft"] = payload
    db[user] = u_copy
    save_db(db)

def clear_ana_draft(db: dict, user: str, u: dict):
    st.session_state["_ana_draft_sig"] = "{}"
    if user and isinstance(db, dict):
        u_copy = dict(u) if isinstance(u, dict) else {}
        u_copy["_ana_draft"] = {}
        db[user] = u_copy
        save_db(db)

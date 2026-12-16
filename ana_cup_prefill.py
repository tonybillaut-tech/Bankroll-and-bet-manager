import streamlit as st
from ana_cup_helpers import scan_cup_teams, find_cup_exact_then_fuzzy

def handle_cup_prefill(all_l: list) -> bool:
    reopen = st.session_state.pop("_reopen_draft", None)
    if isinstance(reopen, dict):
        st.session_state.pop("last_cup", None)
        st.session_state.pop("_cup_ocr_missing", None)
        cfg = reopen.get("cup_cfg") if isinstance(reopen.get("cup_cfg"), dict) else {}
        l1_d, l2_d = cfg.get("l1"), cfg.get("l2")
        eq1_d = str(cfg.get("eq1") or reopen.get("eq1") or "").strip()
        eq2_d = str(cfg.get("eq2") or reopen.get("eq2") or "").strip()
        if l1_d in all_l and l2_d in all_l and eq1_d and eq2_d:
            st.session_state["a_cup_l1"], st.session_state["a_cup_e1"] = l1_d, eq1_d
            st.session_state["a_cup_l2"], st.session_state["a_cup_e2"] = l2_d, eq2_d
        elif eq1_d or eq2_d:
            lig1, m1, lig2, m2 = find_cup_exact_then_fuzzy(eq1_d, eq2_d, all_l)
            if lig1 and m1:
                st.session_state["a_cup_l1"], st.session_state["a_cup_e1"] = lig1, m1
            if lig2 and m2:
                st.session_state["a_cup_l2"], st.session_state["a_cup_e2"] = lig2, m2
        if "dnb" in cfg:
            st.session_state["cup_dnb_in"] = bool(cfg["dnb"])
        c3 = cfg.get("c3") or reopen.get("c3") or [None, None, None]
        st.session_state["_keep_cotes"] = (c3[0], c3[1], c3[2])

    ocr_t = st.session_state.pop("_ocr_teams_cup", None) or st.session_state.pop("_ocr_teams", None)
    if isinstance(ocr_t, tuple) and len(ocr_t) >= 2:
        h_raw, a_raw = ocr_t[0], ocr_t[1]
        if len(ocr_t) >= 3 and ocr_t[2]:
            st.session_state["_keep_kickoff"] = ocr_t[2]
        lig1, m1, lig2, m2 = scan_cup_teams(h_raw, a_raw, all_l)
        missing = []
        if lig1 and m1:
            st.session_state["a_cup_l1"], st.session_state["a_cup_e1"] = lig1, m1
        elif h_raw:
            missing.append(h_raw)
        if lig2 and m2:
            st.session_state["a_cup_l2"], st.session_state["a_cup_e2"] = lig2, m2
        elif a_raw:
            missing.append(a_raw)
        if missing:
            st.session_state["_cup_ocr_missing"] = missing
        else:
            st.session_state.pop("_cup_ocr_missing", None)
            st.success(f"📸 **Match de Coupe reconnu :** {m1} ({lig1}) vs {m2} ({lig2})")

    if st.session_state.get("_cup_ocr_missing"):
        miss_str = ", ".join(st.session_state["_cup_ocr_missing"])
        st.error(f"⛔ **Club(s) absent(s) :** **{miss_str}**. Choisis un autre match ou importe un CSV.")
        if st.button("✍️ Ignorer et choisir manuellement", use_container_width=True):
            st.session_state.pop("_cup_ocr_missing", None)
            st.rerun()
        return True
    return False
  

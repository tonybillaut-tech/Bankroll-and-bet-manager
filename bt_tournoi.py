from bt_tournoi_wizard import render_tr_step1_models, render_tr_step2_arena, render_tr_step3_results

@st.fragment
def render_tournoi(db: dict, jobs: dict):
    all_codes = {c for c, _, _ in ALL_MOTEURS}
    if not isinstance(st.session_state.get("t_sel_codes"), set):
        st.session_state["t_sel_codes"] = set(all_codes)
    sel_codes = st.session_state["t_sel_codes"]

    last_tr = st.session_state.get("last_tournoi_res")
    if not isinstance(last_tr, dict):
        meta = (load_db() or {}).get("_v4_meta", {})
        last_tr = meta.get("_last_tournoi") if isinstance(meta, dict) else None
        if isinstance(last_tr, dict):
            st.session_state["last_tournoi_res"] = last_tr

    track = st.session_state.get("_tr_live_track")
    is_running = isinstance(track, dict) and bool(track.get("active"))
    has_result = isinstance(last_tr, dict) and bool(last_tr.get("classement"))

    if "tr_step" not in st.session_state:
        st.session_state["tr_step"] = 3 if (is_running or has_result) else 1
    elif is_running and st.session_state["tr_step"] != 3:
        st.session_state["tr_step"] = 3

    step = st.session_state["tr_step"]
    if step == 1:
        render_tr_step1_models(ALL_MOTEURS, all_codes, sel_codes)
    elif step == 2:
        render_tr_step2_arena(db, ALL_MOTEURS, sel_codes, _trigger_gha)
    else:
        render_tr_step3_results(last_tr, is_running, _render_tournoi_live_tracker)

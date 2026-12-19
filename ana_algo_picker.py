import streamlit as st
from ana_core import pick_opt

def build_algo_choices(v4c: dict, custom_algos: dict, is_pro: bool, fr: bool) -> list[tuple[str, str]]:
    m4 = "🤖 V4 Méta-IA" if fr else "🤖 V4 Meta-AI"
    rec_tag = " ⭐ Modèle recommandé" if fr else " ⭐ Recommended model"
    perso_tag = " ⭐ Modèle perso" if fr else " ⭐ Custom model"

    choices = []
    # 1. Vos modèles personnalisés du Labo IA en priorité tout en haut
    for idx_c, cname in enumerate(custom_algos):
        base_c = f"🛠️ {cname}"
        disp_c = f"{base_c}{perso_tag}" if idx_c == 0 else base_c
        choices.append((base_c, disp_c))

    # 2. Moteurs natifs SmartStake triés par performance ligue
    pool = [
        ("V5", "🦖 V5 Darwin", float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0),
        ("V4", m4, float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0),
        ("V3", "📈 V3 Dixon", -995.0),
        ("TONY", "📐 Tony (v1)", -994.0),
        ("TONY2", "🎯 Tony (v2)", float(v4c["tony_v2_roi"]) if v4c.get("tony_v2_roi") is not None else -993.0),
    ]
    if is_pro:
        pool.extend([
            ("V6", "⚛️ V6 Quant", float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0),
            ("V7", "🧪 V7 Symbolic", float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0),
            ("V8", "🌌 V8 Oracle", float(v4c["oracle_roi"]) if v4c.get("oracle_roi") is not None else -999.0),
            ("V9", "🧬 V9 Genesis", float(v4c["genesis_roi"]) if v4c.get("genesis_roi") is not None else -999.0),
        ])

    best_code = max(pool, key=lambda x: x[2])[0]
    order_pref = ["V9", "V8", "V7", "V6", "V5", "V4", "V3", "TONY2", "TONY"]
    pool_sorted = sorted(pool, key=lambda x: (0 if x[0] == best_code else 1, order_pref.index(x[0]) if x[0] in order_pref else 99))

    for code, base_lbl, _ in pool_sorted:
        disp_lbl = f"{base_lbl}{rec_tag}" if code == best_code else base_lbl
        choices.append((base_lbl, disp_lbl))

    return choices

def select_analysis_algo(ligue: str, v4c: dict, custom_algos: dict, is_pro: bool, fr: bool) -> str:
    algo_choices = build_algo_choices(v4c, custom_algos, is_pro, fr)
    disp_to_base = {disp: base for base, disp in algo_choices}
    disp_opts = [disp for _, disp in algo_choices]

    if st.session_state.get("_ana_prev_lig") != ligue:
        st.session_state["_ana_prev_lig"] = ligue
        st.session_state["ana_algo_sel"] = disp_opts[0]
    elif st.session_state.get("ana_algo_sel") not in disp_opts:
        st.session_state["ana_algo_sel"] = disp_opts[0]

    sel_disp = pick_opt("🧠 Algorithme" if fr else "🧠 Algorithm", disp_opts, "ana_algo_sel", 0)
    return disp_to_base[sel_disp]

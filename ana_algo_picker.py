import streamlit as st
from ana_core import pick_opt

def _extract_score(cfg, fallback: float) -> float:
    if isinstance(cfg, dict):
        for k in ("note_20", "score_20", "note", "roi_bt", "roi"):
            if cfg.get(k) is not None:
                try:
                    return float(cfg[k])
                except (TypeError, ValueError):
                    pass
    return fallback

def build_algo_choices(v4c: dict, custom_algos: dict, is_pro: bool, fr: bool) -> list[tuple[str, str]]:
    m4 = "🤖 V4 Méta-IA" if fr else "🤖 V4 Meta-AI"
    rec_tag = " 🏆 #1 Ligue (Recommandé)" if fr else " 🏆 #1 League (Recommended)"
    perso_tag = " ⭐ Labo IA" if fr else " ⭐ AI Lab"

    # 1. Moteurs natifs SmartStake avec leur score/ROI sur la ligue
    pool = [
        ("V5", "🦖 V5 Darwin", float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0),
        ("V4", m4, float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0),
        ("V3", "📈 V3 Dixon", float(v4c["dixon_roi"]) if v4c.get("dixon_roi") is not None else -995.0),
        ("TONY", "📐 Tony (v1)", float(v4c["tony_roi"]) if v4c.get("tony_roi") is not None else -994.0),
        ("TONY2", "🎯 Tony (v2)", float(v4c["tony_v2_roi"]) if v4c.get("tony_v2_roi") is not None else -993.0),
    ]
    if is_pro:
        pool.extend([
            ("V6", "⚛️ V6 Quant", float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0),
            ("V7", "🧪 V7 Symbolic", float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0),
            ("V8", "🌌 V8 Oracle", float(v4c["oracle_roi"]) if v4c.get("oracle_roi") is not None else -999.0),
            ("V9", "🧬 V9 Genesis", float(v4c["genesis_roi"]) if v4c.get("genesis_roi") is not None else -999.0),
        ])

    # Intégration des modèles personnalisés du Labo IA dans le classement
    custom_entries = []
    for idx_c, (cname, ccfg) in enumerate(custom_algos.items()):
        base_c = f"🛠️ {cname}"
        c_score = _extract_score(ccfg, -990.0 - idx_c * 0.01)
        custom_entries.append((f"CUSTOM_{idx_c}", base_c, c_score, True))

    all_candidates = [(code, lbl, sc, False) for code, lbl, sc in pool] + custom_entries
    best_code = max(all_candidates, key=lambda x: x[2])[0]

    order_pref = ["V9", "V8", "V7", "V6", "V5", "V4", "V3", "TONY2", "TONY"]

    def _sort_key(item):
        code, _, sc, is_custom = item
        if code == best_code:
            return (0, 0, -sc)
        if is_custom:
            return (1, 0, -sc)
        idx_pref = order_pref.index(code) if code in order_pref else 99
        return (2, idx_pref, -sc)

    sorted_all = sorted(all_candidates, key=_sort_key)

    choices = []
    for code, base_lbl, _, is_custom in sorted_all:
        if code == best_code:
            disp_lbl = f"{base_lbl}{perso_tag if is_custom else ''}{rec_tag}"
        elif is_custom:
            disp_lbl = f"{base_lbl}{perso_tag}"
        else:
            disp_lbl = base_lbl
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

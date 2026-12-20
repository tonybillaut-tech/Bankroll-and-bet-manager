import math
import streamlit as st
import pandas as pd
from custom_algo import DEFAULT_GENES, FORMULA_LABELS
from algo_studio_io import persist_custom_algos, render_json_box
from algo_studio_evo import archive_version_before_save, render_rollback_box

def clamp_val(val, lo, hi, default):
    try:
        v = float(val)
        return v if lo <= v <= hi else default
    except (TypeError, ValueError):
        return default

def apply_genes_to_state(g: dict):
    f_code = str(g.get("formula", "hybrid"))
    st.session_state["st_formula"] = f_code if f_code in FORMULA_LABELS else "hybrid"
    st.session_state["st_win"] = int(clamp_val(g.get("window"), 5, 16, 10))
    st.session_state["st_vnd"] = int(clamp_val(round(float(g.get("vnd_weight", 0.6)) * 100), 0, 100, 60))
    st.session_state["st_home"] = clamp_val(g.get("home_boost"), 0.80, 1.50, 1.15)
    st.session_state["st_draw"] = clamp_val(g.get("draw_sens"), 0.70, 1.35, 1.00)
    st.session_state["st_dec"] = clamp_val(g.get("decay"), 0.85, 1.00, 0.94)
    st.session_state["st_minp"] = clamp_val(g.get("min_prob"), 45.0, 65.0, 50.0)

def reset_studio_fields(fr: bool):
    st.session_state["_st_loaded_name"] = ""
    st.session_state["st_algo_name"] = "Mon Modèle #1" if fr else "My Model #1"
    apply_genes_to_state(DEFAULT_GENES)

def _compute_model_grade_20(stats: dict, total_matches: int) -> float:
    """
    Calcule une note objective sur 20 combinant sélectivité, taux de réussite et ROI :
    I = sqrt(paris / matchs) * (wr / 100) * max(0, roi)
    Note /20 = 20 * I / (I + 6)
    """
    if not isinstance(stats, dict) or total_matches <= 0:
        return 0.0
    paris = int(stats.get("paris", 0) or 0)
    if paris < 5:
        return 0.0
    wr = max(0.0, float(stats.get("wr", 0.0) or 0.0))
    roi = max(0.0, float(stats.get("roi", 0.0) or 0.0))
    if roi <= 0.0 or wr <= 0.0:
        return 0.0

    selectivity = min(1.0, paris / float(total_matches))
    raw_index = math.sqrt(selectivity) * (wr / 100.0) * roi
    grade = 20.0 * (raw_index / (raw_index + 6.0))
    return round(min(20.0, max(0.0, grade)), 1)

def _render_bk_svg_chart(m_nm: str, bkr: dict):
    """Trace une courbe SVG statique 100% verrouillée au toucher mobile (zéro dépendance)."""
    c_cu = bkr.get("custom", {}).get("curve") or []
    c_v4 = bkr.get("v4", {}).get("curve") or []
    c_t1 = bkr.get("tony1", {}).get("curve") or []
    if len(c_cu) < 2:
        return

    all_vals = c_cu + c_v4 + c_t1
    ymin, ymax = min(all_vals), max(all_vals)
    if ymax - ymin < 0.5:
        ymax = ymin + 1.0
    pad = (ymax - ymin) * 0.12
    ymin -= pad
    ymax += pad

    w, h = 420, 165
    pl, pr, pt, pb = 38, 12, 14, 22
    pw, ph = w - pl - pr, h - pt - pb
    n = len(c_cu)

    def _pts(arr):
        if len(arr) != n:
            return ""
        coords = []
        for i, v in enumerate(arr):
            x = pl + (i / max(1, n - 1)) * pw
            y = pt + ph - ((v - ymin) / (ymax - ymin)) * ph
            coords.append(f"{x:.1f},{y:.1f}")
        return " ".join(coords)

    y_mid = (ymin + ymax) * 0.5
    svg = f"""
    <div style="background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:8px;margin-top:6px;user-select:none;">
      <div style="display:flex;justify-content:center;gap:14px;font-family:sans-serif;font-size:11px;color:#cbd5e1;margin-bottom:4px;">
        <span><b style="color:#10b981;">━━</b> 🛠️ {m_nm}</span>
        <span><b style="color:#3b82f6;">┄┄</b> 🤖 V4</span>
        <span><b style="color:#f59e0b;">┄┄</b> 📐 Tony</span>
      </div>
      <svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;display:block;pointer-events:none;">
        <line x1="{pl}" y1="{pt}" x2="{w-pr}" y2="{pt}" stroke="#1e293b" stroke-width="1"/>
        <line x1="{pl}" y1="{pt+ph/2:.1f}" x2="{w-pr}" y2="{pt+ph/2:.1f}" stroke="#1e293b" stroke-width="1"/>
        <line x1="{pl}" y1="{pt+ph}" x2="{w-pr}" y2="{pt+ph}" stroke="#1e293b" stroke-width="1"/>
        <text x="{pl-4}" y="{pt+4}" fill="#64748b" font-size="9" text-anchor="end" font-family="sans-serif">{ymax:.1f}€</text>
        <text x="{pl-4}" y="{pt+ph/2+3:.1f}" fill="#64748b" font-size="9" text-anchor="end" font-family="sans-serif">{y_mid:.1f}€</text>
        <text x="{pl-4}" y="{pt+ph}" fill="#64748b" font-size="9" text-anchor="end" font-family="sans-serif">{ymin:.1f}€</text>
        <polyline fill="none" stroke="#f59e0b" stroke-width="1.8" stroke-dasharray="4,3" points="{_pts(c_t1)}"/>
        <polyline fill="none" stroke="#3b82f6" stroke-width="1.8" stroke-dasharray="2,2" points="{_pts(c_v4)}"/>
        <polyline fill="none" stroke="#10b981" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" points="{_pts(c_cu)}"/>
      </svg>
    </div>
    """
    st.markdown(svg, unsafe_allow_html=True)

def render_studio_results_and_actions(db: dict, ukey: str, saved_algos: dict, algo_name: str, genes_cur: dict, sub_save: bool, opt_new: str, fr: bool):
    if isinstance(st.session_state.get("st_last_bk"), tuple):
        m_nm, bkr = st.session_state["st_last_bk"]
        with st.container(border=True):
            valid_m = int((bkr or {}).get("valid_matches", 0) or 0)
            if not bkr or valid_m == 0:
                st.info("Aucun match terminé avec 3 cotes trouvé dans ta bankroll." if fr else "No settled matches with 3 odds found in your bankroll.")
            else:
                g_cu = _compute_model_grade_20(bkr["custom"], valid_m)
                g_t1 = _compute_model_grade_20(bkr["tony1"], valid_m)
                g_v4 = _compute_model_grade_20(bkr["v4"], valid_m)

                st.caption(f"📋 **{'Duel sur tes' if fr else 'Benchmark on your'} {valid_m} {'derniers matchs réels' if fr else 'latest real matches'}**")
                df_cmp = pd.DataFrame([
                    {"Modèle" if fr else "Model": f"🛠️ {m_nm}", "Note /20" if fr else "Score /20": f"{g_cu:.1f}", "Paris" if fr else "Bets": bkr["custom"]["paris"], "%": f"{bkr['custom']['wr']:.0f}%", "ROI (%)": bkr["custom"]["roi"], "Gain (€)": bkr["custom"]["gain"]},
                    {"Modèle" if fr else "Model": "📐 Tony (v1)", "Note /20" if fr else "Score /20": f"{g_t1:.1f}", "Paris" if fr else "Bets": bkr["tony1"]["paris"], "%": f"{bkr['tony1']['wr']:.0f}%", "ROI (%)": bkr["tony1"]["roi"], "Gain (€)": bkr["tony1"]["gain"]},
                    {"Modèle" if fr else "Model": "🤖 V4 Méta-IA", "Note /20" if fr else "Score /20": f"{g_v4:.1f}", "Paris" if fr else "Bets": bkr["v4"]["paris"], "%": f"{bkr['v4']['wr']:.0f}%", "ROI (%)": bkr["v4"]["roi"], "Gain (€)": bkr["v4"]["gain"]},
                ]).sort_values(by=["Gain (€)", "Note /20" if fr else "Score /20"], ascending=False)
                st.dataframe(df_cmp, use_container_width=True, hide_index=True)

                _render_bk_svg_chart(m_nm, bkr)

                base = st.session_state.get("st_bk_baseline")
                if isinstance(base, dict) and base.get("valid_matches", 0) > 0 and base is not bkr:
                    d_gain = round(bkr["custom"]["gain"] - base["custom"]["gain"], 2)
                    d_roi = round(bkr["custom"]["roi"] - base["custom"]["roi"], 1)
                    g_base = _compute_model_grade_20(base["custom"], int(base["valid_matches"]))
                    d_grade = round(g_cu - g_base, 1)
                    if d_gain > 0 or d_roi > 0:
                        st.success(f"📈 **Progression vs Étape 1 :** {d_gain:+.2f} € ({d_roi:+.1f}% ROI • {d_grade:+.1f} pts /20)")
                    elif d_gain < 0 or d_roi < 0:
                        st.warning(f"📉 **Évolution vs Étape 1 :** {d_gain:+.2f} € ({d_roi:+.1f}% ROI • {d_grade:+.1f} pts /20)")

    if isinstance(st.session_state.get("st_last_bt"), tuple):
        lg_b, rb = st.session_state["st_last_bt"]
        with st.container(border=True):
            st.caption(f"📊 **{'Résultat calibration' if fr else 'Calibration result'} : {lg_b}**")
            m1, m2, m3 = st.columns(3)
            m1.metric("Paris" if fr else "Bets", f"{rb['paris']}")
            m2.metric("Réussite" if fr else "Win Rate", f"{rb['wr']:.1f}%")
            m3.metric("ROI / Gain" if fr else "ROI / Profit", f"{rb['roi']:+.1f}%", f"{rb['gain']:+.2f} €")

    if sub_save:
        if not algo_name:
            st.warning("⚠️ Donne un nom à ton algorithme." if fr else "⚠️ Please name your algorithm.")
        else:
            archive_version_before_save(ukey, saved_algos, algo_name, genes_cur)
            saved_algos[algo_name] = genes_cur
            st.session_state["_st_loaded_name"] = algo_name
            persist_custom_algos(db, ukey, saved_algos)
            st.session_state["_st_flash"] = f"✅ Algorithme **{algo_name}** enregistré !" if fr else f"✅ Algorithm **{algo_name}** saved!"
            st.rerun()

    render_rollback_box(db, ukey, saved_algos, algo_name, apply_genes_to_state, fr)

    if algo_name in saved_algos:
        def _on_del_click():
            saved_algos.pop(algo_name, None)
            reset_studio_fields(fr)
            st.session_state["st_edit_sel"] = opt_new
            persist_custom_algos(db, ukey, saved_algos)

        st.button("🗑️ Supprimer ce modèle" if fr else "🗑️ Delete this model", use_container_width=True, key="st_btn_del", on_click=_on_del_click)

    render_json_box(db, ukey, saved_algos, algo_name, genes_cur, fr)

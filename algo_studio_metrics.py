import math
import streamlit as st

def compute_model_grade_20(stats: dict, total_matches: int) -> float:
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

def attach_eval_metrics(genes_cur: dict, saved_algos: dict, algo_name: str) -> dict:
    """Enregistre Note /20, taux de réussite et ROI dans le modèle sauvegardé."""
    out = dict(genes_cur)
    prev = saved_algos.get(algo_name)
    if isinstance(prev, dict):
        for k in ("note_20", "win_rate", "roi_bt"):
            if prev.get(k) is not None and out.get(k) is None:
                out[k] = prev[k]

    last_bk = st.session_state.get("st_last_bk")
    if isinstance(last_bk, tuple) and len(last_bk) == 2:
        m_nm, bkr = last_bk
        if isinstance(bkr, dict) and isinstance(bkr.get("custom"), dict) and int(bkr.get("valid_matches", 0) or 0) > 0:
            if not m_nm or str(m_nm).strip().lower() == algo_name.strip().lower():
                valid_m = int(bkr["valid_matches"])
                cu_stats = bkr["custom"]
                out["note_20"] = compute_model_grade_20(cu_stats, valid_m)
                out["win_rate"] = round(float(cu_stats.get("wr", 0.0) or 0.0), 1)
                out["roi_bt"] = round(float(cu_stats.get("roi", 0.0) or 0.0), 1)
                return out

    last_bt = st.session_state.get("st_last_bt")
    if isinstance(last_bt, tuple) and len(last_bt) == 2 and isinstance(last_bt[1], dict):
        rb = last_bt[1]
        out["win_rate"] = round(float(rb.get("wr", 0.0) or 0.0), 1)
        out["roi_bt"] = round(float(rb.get("roi", 0.0) or 0.0), 1)
        tot_m = int(rb.get("total_matches") or rb.get("n_matches") or 0)
        if tot_m > 0:
            out["note_20"] = compute_model_grade_20(rb, tot_m)

    return out

def render_bk_svg_chart(m_nm: str, bkr: dict):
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

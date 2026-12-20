import math
import pandas as pd
import streamlit as st

_COLORS = ("#38bdf8", "#a855f7", "#22c55e", "#f59e0b", "#ef4444", "#ec4899", "#14b8a6", "#f97316", "#6366f1", "#84cc16")

def _tournoi_grade_20(paris: int, roi: float, pts: int, nb_ligues: int, nb_models: int) -> float:
    """
    Calcule une note objective sur 20 pour le classement du Tournoi Multi-IA :
    combine le volume relatif de paris, la régularité de classement (Pts) et le ROI net.
    """
    if paris < 3 or roi <= 0.0:
        return 0.0
    # Volume moyen de paris par ligue (normalisé autour de ~15 paris/ligue)
    sel = min(1.0, paris / max(1.0, float(nb_ligues) * 15.0))
    # Régularité estimée via les points obtenus par ligue (0.50 à 0.72)
    max_pts = max(1.0, float(nb_ligues) * max(1, nb_models - 1))
    reg_wr = 0.50 + 0.22 * min(1.0, max(0.0, pts / max_pts))
    raw_idx = math.sqrt(sel) * reg_wr * float(roi)
    grade = 20.0 * (raw_idx / (raw_idx + 6.0))
    return round(min(20.0, max(0.0, grade)), 1)

def _smooth_path(coords: list[tuple[float, float]]) -> str:
    if len(coords) < 2:
        return ""
    if len(coords) == 2:
        return f"M {coords[0][0]:.1f},{coords[0][1]:.1f} L {coords[1][0]:.1f},{coords[1][1]:.1f}"
    d = [f"M {coords[0][0]:.1f},{coords[0][1]:.1f}"]
    for i in range(len(coords) - 1):
        p0 = coords[i - 1] if i > 0 else coords[i]
        p1 = coords[i]
        p2 = coords[i + 1]
        p3 = coords[i + 2] if i + 2 < len(coords) else p2
        cp1x = p1[0] + (p2[0] - p0[0]) / 6.0
        cp1y = p1[1] + (p2[1] - p0[1]) / 6.0
        cp2x = p2[0] - (p3[0] - p1[0]) / 6.0
        cp2y = p2[1] - (p3[1] - p1[1]) / 6.0
        d.append(f"C {cp1x:.1f},{cp1y:.1f} {cp2x:.1f},{cp2y:.1f} {p2[0]:.1f},{p2[1]:.1f}")
    return " ".join(d)

def render_tournoi_svg(hist_caps: dict, color_map: dict):
    series = {k: [float(x) for x in v] for k, v in hist_caps.items() if isinstance(v, list) and len(v) > 1}
    if not series:
        return

    all_v = [y for v in series.values() for y in v]
    raw_min, raw_max = min(all_v), max(all_v)
    raw_span = max(0.5, raw_max - raw_min)
    pad_v = raw_span * 0.08
    ymin, ymax = raw_min - pad_v, raw_max + pad_v
    span = max(0.5, ymax - ymin)

    w, h, pad_l, pad_r, pad_t, pad_b = 340, 195, 42, 12, 16, 24
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    max_steps = max(len(v) - 1 for v in series.values())

    svg = [f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;background:#0f172a;border-radius:10px;border:1px solid #1e293b;display:block;pointer-events:none;">']

    # Grille horizontale graduée (3 niveaux)
    for frac in (0.0, 0.5, 1.0):
        gy = pad_t + ph * frac
        gval = ymax - frac * span
        svg.append(f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{w-pad_r}" y2="{gy:.1f}" stroke="#1e293b" stroke-width="1"/>')
        svg.append(f'<text x="4" y="{gy+3:.1f}" fill="#94a3b8" font-size="9">{gval:+.1f}€</text>')

    # Ligne zéro uniquement si comprise dans l'échelle mesurée
    if ymin < 0.0 < ymax:
        y0 = pad_t + ph * (1.0 - (0.0 - ymin) / span)
        svg.append(f'<line x1="{pad_l}" y1="{y0:.1f}" x2="{w-pad_r}" y2="{y0:.1f}" stroke="#64748b" stroke-dasharray="3,3" stroke-width="1.2"/>')

    # Repères horizontaux (nombre de matchs / ligues)
    svg.append(f'<text x="{pad_l}" y="{h-6}" fill="#64748b" font-size="9">0</text>')
    svg.append(f'<text x="{pad_l + pw / 2:.1f}" y="{h-6}" fill="#64748b" font-size="9" text-anchor="middle">{max_steps // 2}</text>')
    svg.append(f'<text x="{w-pad_r}" y="{h-6}" fill="#64748b" font-size="9" text-anchor="end">{max_steps}</text>')

    legends = []
    for nom, vals in series.items():
        col = color_map.get(nom, _COLORS[0])
        n_pts = max(1, len(vals) - 1)
        coords = [(pad_l + (i / n_pts) * pw, pad_t + ph * (1.0 - (v - ymin) / span)) for i, v in enumerate(vals)]
        path_d = _smooth_path(coords)
        svg.append(f'<path d="{path_d}" fill="none" stroke="{col}" stroke-width="2.3" stroke-linecap="round"/>')
        if len(coords) <= 30:
            for x, y in coords[1:]:
                svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.3" fill="{col}"/>')
        legends.append(f'<span style="color:{col};font-weight:700;margin-right:10px;font-size:12px;display:inline-block;">■ {nom} ({vals[-1]:+.1f}€)</span>')

    svg.append("</svg>")
    st.markdown(f'<div style="margin:6px 0 6px 0;line-height:1.6;">{"".join(legends)}</div>' + "".join(svg), unsafe_allow_html=True)

def show_tournoi_res(tr: dict):
    if not isinstance(tr, dict) or not tr.get("classement"):
        return
    nb_j = len(tr.get("journees") or []) or 1
    nb_m = len(tr["classement"])
    hist_caps = tr.get("hist_caps") if isinstance(tr.get("hist_caps"), dict) else {}
    color_map = {str(r.get("nom", "")): _COLORS[i % len(_COLORS)] for i, r in enumerate(tr["classement"])}
    ordered_hist = {r["nom"]: hist_caps[r["nom"]] for r in tr["classement"] if r.get("nom") in hist_caps}

    with st.container(border=True):
        st.markdown(f"**{'⏸️ Tournoi en pause' if tr.get('in_progress') else '🏆 Classement Final'} ({nb_j} {'ligue' if nb_j == 1 else 'ligues'})**")
        st.caption(f"💾 {tr.get('zone', 'Tournoi')} • {tr.get('date', '—')}")
        meds = {1: "🥇", 2: "🥈", 3: "🥉"}
        rows = []
        for i, r in enumerate(tr["classement"], 1):
            nom = str(r.get("nom", ""))
            pts = int(r.get("pts", 0))
            roi_val = float(r.get("roi", 0.0))
            paris_val = int(r.get("paris", 0))
            net_gain = round(float(r.get("cap", 100.0 * nb_j)) - (100.0 * nb_j), 1)
            note_20 = _tournoi_grade_20(paris_val, roi_val, pts, nb_j, nb_m)
            rows.append({
                "#": meds.get(i, str(i)),
                "Modèle": nom,
                "Pts": pts,
                "Note /20": f"{note_20:.1f}",
                "Bilan (€)": f"{net_gain:+.1f} €",
                "ROI": f"{roi_val:+.1f}%",
                "Paris": paris_val,
            })
        df_res = pd.DataFrame(rows)

        def _style_model_col(col_s):
            if col_s.name != "Modèle":
                return [""] * len(col_s)
            return [f"color: {color_map.get(v, '#e2e8f0')}; font-weight: 700;" for v in col_s]

        st.dataframe(df_res.style.apply(_style_model_col), use_container_width=True, hide_index=True)

        if ordered_hist:
            render_tournoi_svg(ordered_hist, color_map)

        if tr.get("journees"):
            with st.expander(f"📋 Détail ({len(tr['journees'])})", expanded=False):
                for j in tr["journees"]:
                    st.markdown(j)


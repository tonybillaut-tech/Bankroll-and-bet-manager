import pandas as pd
import streamlit as st

_COLORS = ("#38bdf8", "#a855f7", "#22c55e", "#f59e0b", "#ef4444", "#ec4899", "#14b8a6", "#f97316", "#6366f1", "#84cc16")

def render_tournoi_svg(hist_caps: dict, color_map: dict):
    series = {k: [float(x) for x in v] for k, v in hist_caps.items() if isinstance(v, list) and len(v) > 1}
    if not series:
        return
    all_v = [y for v in series.values() for y in v] + [0.0]
    ymin, ymax = min(all_v), max(all_v)
    pad_v = max(1.0, (ymax - ymin) * 0.12)
    ymin, ymax = ymin - pad_v, ymax + pad_v
    span = max(1.0, ymax - ymin)

    w, h, pad_l, pad_r, pad_t, pad_b = 340, 185, 38, 12, 16, 22
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    y0 = pad_t + ph * (1.0 - (0.0 - ymin) / span)
    ymid = (ymax + ymin) / 2.0

    svg = [f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;background:#0f172a;border-radius:10px;border:1px solid #1e293b;display:block;pointer-events:none;">']
    svg.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{w-pad_r}" y2="{pad_t}" stroke="#1e293b" stroke-width="1"/>')
    svg.append(f'<line x1="{pad_l}" y1="{h-pad_b}" x2="{w-pad_r}" y2="{h-pad_b}" stroke="#1e293b" stroke-width="1"/>')
    svg.append(f'<line x1="{pad_l}" y1="{y0:.1f}" x2="{w-pad_r}" y2="{y0:.1f}" stroke="#64748b" stroke-dasharray="3,3" stroke-width="1.2"/>')
    svg.append(f'<text x="4" y="{pad_t+6}" fill="#94a3b8" font-size="9">{ymax:+.1f}€</text>')
    svg.append(f'<text x="4" y="{y0+3:.1f}" fill="#cbd5e1" font-size="9">0€</text>')
    svg.append(f'<text x="4" y="{h-pad_b}" fill="#94a3b8" font-size="9">{ymin:+.1f}€</text>')

    legends = []
    for nom, vals in series.items():
        col = color_map.get(nom, _COLORS[0])
        n_pts = max(1, len(vals) - 1)
        coords = [(pad_l + (i / n_pts) * pw, pad_t + ph * (1.0 - (v - ymin) / span)) for i, v in enumerate(vals)]
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        svg.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" points="{pts}"/>')
        if len(coords) <= 25:
            for x, y in coords[1:]:
                svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{col}"/>')
        legends.append(f'<span style="color:{col};font-weight:700;margin-right:10px;font-size:12px;display:inline-block;">■ {nom} ({vals[-1]:+.1f}€)</span>')

    svg.append("</svg>")
    st.markdown(f'<div style="margin:6px 0 6px 0;line-height:1.6;">{"".join(legends)}</div>' + "".join(svg), unsafe_allow_html=True)

def show_tournoi_res(tr: dict):
    if not isinstance(tr, dict) or not tr.get("classement"):
        return
    nb_j = len(tr.get("journees") or []) or 1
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
            net_gain = round(float(r.get("cap", 100.0 * nb_j)) - (100.0 * nb_j), 1)
            rows.append({
                "#": meds.get(i, str(i)),
                "Modèle": nom,
                "Pts": int(r.get("pts", 0)),
                "Bilan (€)": f"{net_gain:+.1f} €",
                "ROI": f"{float(r.get('roi', 0.0)):+.1f}%",
                "Paris": int(r.get("paris", 0)),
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
                    

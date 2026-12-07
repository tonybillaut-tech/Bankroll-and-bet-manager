import streamlit as st

def render_duel_svg(chart: dict):
    series = [(k, [float(v) for v in vals]) for k, vals in chart.items() if vals]
    if not series or len(series[0][1]) < 2: return
    all_v = [v for _, vals in series for v in vals]
    vmin, vmax = min(all_v), max(all_v)
    if vmax - vmin < 1.0: vmin -= 1.0; vmax += 1.0
    w, h, px, py = 640, 220, 44, 20
    colors, lines, legs = ("#38bdf8", "#fbbf24"), [], []
    for idx, (lbl, vals) in enumerate(series[:2]):
        c, n = colors[idx], len(vals) - 1
        pts = " ".join(f"{px + (i / n) * (w - 2 * px):.1f},{py + (1.0 - (v - vmin) / (vmax - vmin)) * (h - 2 * py):.1f}" for i, v in enumerate(vals))
        lines.append(f'<polyline fill="none" stroke="{c}" stroke-width="2.6" stroke-linejoin="round" points="{pts}"/>')
        dot = f'<svg width="16" height="10" style="vertical-align:middle;margin-right:4px;"><rect width="16" height="4" y="3" rx="2" fill="{c}"/></svg>'
        legs.append(f'<span style="display:inline-block;margin-right:14px;font-weight:700;">{dot}{lbl} ({vals[-1]:.2f} €)</span>')
    y_mid = (vmin + vmax) / 2.0
    grid = f'<line x1="{px}" y1="{py}" x2="{w-px}" y2="{py}" stroke="#334155" stroke-dasharray="3,3"/><line x1="{px}" y1="{h/2:.0f}" x2="{w-px}" y2="{h/2:.0f}" stroke="#334155" stroke-dasharray="3,3"/><line x1="{px}" y1="{h-py}" x2="{w-px}" y2="{h-py}" stroke="#334155" stroke-dasharray="3,3"/>'
    lbls = f'<text x="4" y="{py+4}" fill="#94a3b8" font-size="11">{vmax:.0f}€</text><text x="4" y="{h/2+4:.0f}" fill="#94a3b8" font-size="11">{y_mid:.0f}€</text><text x="4" y="{h-py}" fill="#94a3b8" font-size="11">{vmin:.0f}€</text>'
    st.markdown(f'<div style="background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:10px;margin-top:6px;"><div style="font-size:13px;margin-bottom:6px;">{"".join(legs)}</div><svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;display:block;">{grid}{lbls}{"".join(lines)}</svg></div>', unsafe_allow_html=True)
  

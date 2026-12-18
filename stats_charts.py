import streamlit as st
import pandas as pd

def is_panier(p) -> bool:
    return isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("🛒", "Panier"))

def source_kind(p: dict) -> str:
    srcs = p.get("Sources")
    if isinstance(srcs, list) and srcs:
        norm = {str(s).strip().lower() for s in srcs if str(s).strip()}
        if norm == {"humain"}: return "humain"
        if norm == {"ia"}: return "ia"
        return "mix"
    m = str(p.get("Moteur") or p.get("Algo") or "")
    if "Mix" in m: return "mix"
    if ("Humain" in m) or ("Manuel" in m): return "humain"
    return "ia"

def get_clv(p: dict):
    val = p.get("clv_percent")
    if val is None or val == "": return None
    try: return float(val)
    except (ValueError, TypeError): return None

def render_bankroll_chart(courbe: list, cap_dep: float, fr: bool):
    vals = [float(x) for x in courbe]
    try:
        import plotly.graph_objects as go
        color = "#10b981" if vals[-1] >= cap_dep else "#ef4444"
        fill = "rgba(16,185,129,0.16)" if vals[-1] >= cap_dep else "rgba(239,68,68,0.16)"
        fig = go.Figure()
        fig.add_hline(y=cap_dep, line_dash="dot", line_color="rgba(148,163,184,0.45)", line_width=1)
        fig.add_trace(go.Scatter(x=list(range(len(vals))), y=vals, mode="lines+markers", line=dict(color=color, width=2.4), marker=dict(size=4, color=color), fill="tozeroy", fillcolor=fill))
        fig.update_layout(height=190, margin=dict(l=8, r=8, t=8, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,23,42,0.55)", showlegend=False, dragmode=False, xaxis=dict(fixedrange=True, showgrid=False, tickfont=dict(color="#94a3b8", size=10)), yaxis=dict(fixedrange=True, gridcolor="rgba(148,163,184,0.12)", tickfont=dict(color="#94a3b8", size=10), ticksuffix=" €"))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False, "staticPlot": True})
    except Exception:
        col_cap = "Capital (€)" if fr else "Bankroll (€)"
        st.line_chart(pd.DataFrame({col_cap: vals}), use_container_width=True)

def render_duel_10(paris_hu: list, paris_ia: list, fr: bool):
    done_h = [p for p in paris_hu if any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))][-10:]
    done_ia = [p for p in paris_ia if any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))][-10:]
    with st.container(border=True):
        st.markdown("### 🥊 Défi 10 Derniers Matchs : Homme vs Machine" if fr else "### 🥊 Last 10 Matches Challenge: Human vs Machine")
        if not done_h and not done_ia:
            st.info("Valide quelques paris **`👤 Humain`** et **`🤖 IA`** pour lancer le duel !" if fr else "Settle **`👤 Manual`** and **`🤖 AI`** bets to start the duel!")
            return
        def _calc_10(lst):
            pts = sum(1 for p in lst if "✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", "")))
            mis = sum(float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in lst)
            prof = sum((float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) * (float(p.get("Cote", 1.0) or 1.0) - 1.0)) if ("✅" in str(p.get("Statut", "")) or "Gagné" in str(p.get("Statut", ""))) else -float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0) for p in lst)
            return pts, round(prof, 2), round((prof / mis * 100.0) if mis > 0 else 0.0, 1), len(lst)
        ph, prh, roih, nh = _calc_10(done_h)
        pia, pria, roiia, nia = _calc_10(done_ia)
        d1, d2 = st.columns(2)
        d1.metric(f"👤 {'Toi' if fr else 'You'} ({nh}/10)", f"{ph} pt(s)", f"{roih:+.1f}% ({prh:+.2f} €)")
        d2.metric(f"🤖 Machine ({nia}/10)", f"{pia} pt(s)", f"{roiia:+.1f}% ({pria:+.2f} €)")
        if nh == 0 or nia == 0: st.caption(f"⏳ Toi : {nh}/10 • IA : {nia}/10" if fr else f"⏳ You: {nh}/10 • AI: {nia}/10")
        elif (ph, roih) > (pia, roiia): st.success(f"🏆 **{'L\'Homme mène' if fr else 'Human leads'} ({ph} - {pia})**")
        elif (pia, roiia) > (ph, roih): st.warning(f"🤖 **{'La Machine mène' if fr else 'Machine leads'} ({pia} - {ph})**")
        else: st.info(f"🤝 **{'Égalité' if fr else 'Tie'} ({ph} - {pia})**")

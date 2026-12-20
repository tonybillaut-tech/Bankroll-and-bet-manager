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
    if len(vals) < 2:
        return
    w, h, pad_x, pad_y = 600, 170, 16, 18
    vmin, vmax = min(min(vals), cap_dep), max(max(vals), cap_dep)
    span = (vmax - vmin) or 1.0
    n = len(vals) - 1

    def _xy(i, v):
        x = pad_x + (i / max(1, n)) * (w - 2 * pad_x)
        y = h - pad_y - ((v - vmin) / span) * (h - 2 * pad_y)
        return round(x, 1), round(y, 1)

    pts = [_xy(i, v) for i, v in enumerate(vals)]
    poly = " ".join(f"{x},{y}" for x, y in pts)
    area = f"{pts[0][0]},{h - pad_y} {poly} {pts[-1][0]},{h - pad_y}"
    _, y_base = _xy(0, cap_dep)
    is_pos = vals[-1] >= cap_dep
    color = "#10b981" if is_pos else "#ef4444"
    fill = "rgba(16,185,129,0.18)" if is_pos else "rgba(239,68,68,0.18)"
    lbl_start = f"{cap_dep:.1f} €"
    lbl_end = f"{vals[-1]:.2f} €"

    svg = f"""
    <div style="background:rgba(15,23,42,0.55);border:1px solid rgba(148,163,184,0.16);border-radius:10px;padding:8px 10px;margin:6px 0 12px 0;">
      <div style="display:flex;justify-content:space-between;font-size:12px;color:#94a3b8;margin-bottom:4px;">
        <span>{'Départ' if fr else 'Start'} : <b style="color:#e2e8f0">{lbl_start}</b></span>
        <span>{'Actuel' if fr else 'Current'} : <b style="color:{color}">{lbl_end}</b></span>
      </div>
      <svg viewBox="0 0 {w} {h}" style="width:100%;height:140px;display:block;overflow:visible;">
        <line x1="{pad_x}" y1="{y_base}" x2="{w - pad_x}" y2="{y_base}" stroke="rgba(148,163,184,0.45)" stroke-width="1.2" stroke-dasharray="4,4"/>
        <polygon points="{area}" fill="{fill}"/>
        <polyline points="{poly}" fill="none" stroke="{color}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="{pts[-1][0]}" cy="{pts[-1][1]}" r="4.5" fill="{color}"/>
      </svg>
    </div>
    """
    st.markdown(svg, unsafe_allow_html=True)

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

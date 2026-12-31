from datetime import datetime, timedelta
import html
import streamlit as st
from stats_motors_filter import clean_motor_label, get_active_custom_names, is_active_motor

_PALETTE = ("#10b981", "#3b82f6", "#f59e0b", "#ec4899", "#8b5cf6", "#06b6d4", "#f97316", "#84cc16")


def filter_paris_period(plist: list, fr: bool, key: str = "stats_period") -> list:
    if not plist:
        return plist
    p_all, p_30d, p_15b = ("♾️ Tout", "📅 30 jours", "🎯 15 derniers") if fr else ("♾️ All", "📅 30 days", "🎯 Last 15")
    sel = st.radio("Période" if fr else "Period", [p_all, p_30d, p_15b], horizontal=True, label_visibility="collapsed", key=key)
    if sel == p_15b:
        return plist[-15:]
    if sel == p_30d:
        cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        return [p for p in plist if str(p.get("Date") or p.get("Kickoff") or "9999")[:10] >= cutoff]
    return plist


def _render_motors_svg_chart(rows: list[dict], motors: list[str], fr: bool):
    w, h, pad_l, pad_r, pad_y = 600, 175, 42, 14, 18
    all_vals = [float(r[m]) for r in rows for m in motors] + [0.0]
    vmin, vmax = min(all_vals), max(all_vals)
    span, n = (vmax - vmin) or 1.0, max(1, len(rows) - 1)

    def _xy(i: int, v: float):
        return round(pad_l + (i / n) * (w - pad_l - pad_r), 1), round(h - pad_y - ((v - vmin) / span) * (h - 2 * pad_y), 1)

    _, y_zero = _xy(0, 0.0)
    _, y_max = _xy(0, vmax)
    _, y_min = _xy(0, vmin)

    polylines, legend_items = [], []
    for idx, mot in enumerate(motors):
        col = _PALETTE[idx % len(_PALETTE)]
        pts = [_xy(i, float(r[mot])) for i, r in enumerate(rows)]
        poly_str = " ".join(f"{x},{y}" for x, y in pts)
        last_val = float(rows[-1][mot])
        polylines.append(f'<polyline points="{poly_str}" fill="none" stroke="{col}" stroke-width="2.2" stroke-linecap="round"/><circle cx="{pts[-1][0]}" cy="{pts[-1][1]}" r="3.5" fill="{col}"/>')
        val_col = "#10b981" if last_val > 0 else ("#ef4444" if last_val < 0 else "#94a3b8")
        legend_items.append(f'<span style="display:inline-flex;align-items:center;gap:5px;background:rgba(30,41,59,0.85);padding:3px 8px;border-radius:6px;font-size:11px;color:#e2e8f0;"><span style="width:8px;height:8px;border-radius:50%;background:{col};flex-shrink:0;"></span><span>{html.escape(str(mot))}</span><b style="color:{val_col};">{last_val:+.2f}€</b></span>')

    title = "📈 Évolution du Profit Net (€) par Moteur IA" if fr else "📈 Net Profit (€) Curve by AI Engine"
    st.markdown(f'<div style="display:block;width:100%;box-sizing:border-box;background:rgba(15,23,42,0.55);border:1px solid rgba(148,163,184,0.18);border-radius:10px;padding:10px;margin:8px 0 18px 0;clear:both;"><div style="font-size:12px;font-weight:600;color:#cbd5e1;margin-bottom:6px;">{title}</div><svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;max-height:165px;display:block;overflow:hidden;"><line x1="{pad_l}" y1="{y_zero}" x2="{w - pad_r}" y2="{y_zero}" stroke="rgba(148,163,184,0.55)" stroke-width="1.2" stroke-dasharray="4,4"/><text x="2" y="{y_max + 4}" fill="#64748b" font-size="10">{vmax:+.1f}€</text><text x="2" y="{y_zero + 3}" fill="#94a3b8" font-size="10">0€</text><text x="2" y="{y_min + 2}" fill="#64748b" font-size="10">{vmin:+.1f}€</text>{"".join(polylines)}</svg><div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;">{"".join(legend_items)}</div></div>', unsafe_allow_html=True)


def render_motors_dashboard(plist: list, par_moteur: dict, fr: bool):
    settled = [p for p in plist if isinstance(p, dict) and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))]
    if not settled:
        return

    found_user, active_customs = get_active_custom_names()
    merged = {}
    for raw_mot, d in par_moteur.items():
        clean_m = clean_motor_label(raw_mot)
        if not is_active_motor(clean_m, found_user, active_customs):
            continue
        acc = merged.setdefault(clean_m, {"P": 0, "G": 0, "B": 0.0, "M": 0.0, "CLV": []})
        acc["P"] += d.get("P", 0); acc["G"] += d.get("G", 0); acc["B"] += d.get("B", 0.0); acc["M"] += d.get("M", 0.0)
        acc["CLV"].extend(d.get("CLV") or [])

    ranked = sorted([(d["B"] / d["M"] * 100.0, d["B"], d["P"], d["G"] / d["P"] * 100.0, m) for m, d in merged.items() if d["P"] > 0 and d["M"] > 0], key=lambda x: (x[0], x[1]), reverse=True)
    if ranked:
        leaders = [r for r in ranked if r[2] >= 3 and r[0] > 0]
        if leaders:
            b_roi, b_prof, b_n, b_wr, b_mot = leaders[0]
            st.success(f"🏆 **Moteur Leader : {b_mot}** → ROI **{b_roi:+.1f}%** (`{b_prof:+.2f} €` sur {b_n} paris • {b_wr:.0f}% réussite)" if fr else f"🏆 **Top Engine: {b_mot}** → ROI **{b_roi:+.1f}%** (`{b_prof:+.2f} €` over {b_n} bets • {b_wr:.0f}% win rate)")

        w_roi, w_prof, w_n, _, w_mot = ranked[-1]
        if len(ranked) > 1 and w_n >= 15 and w_roi <= -8.0:
            w_clvs = (merged.get(w_mot, {}).get("CLV") or [])[-25:]
            w_clv_moy = (sum(w_clvs) / len(w_clvs)) if w_clvs else None
            if len(w_clvs) >= 15 and w_clv_moy is not None and w_clv_moy <= -1.0:
                st.warning(f"🚨 **Règle Unique ({w_mot})** : ROI **`{w_roi:+.1f}%`** & CLV **`{w_clv_moy:+.2f}%`** (`{w_prof:+.2f} €` sur {len(w_clvs)}p) — recalibrage requis." if fr else f"🚨 **Unique Rule ({w_mot})**: ROI **`{w_roi:+.1f}%`** & CLV **`{w_clv_moy:+.2f}%`** (`{w_prof:+.2f} €` over {len(w_clvs)}b) — retraining required.")
            elif w_clv_moy is not None and w_clv_moy > -1.0:
                st.info(f"🛡️ **Variance probable sur {w_mot}** (`{w_roi:+.1f}%` ROI, mais **CLV {w_clv_moy:+.2f}% > -1%**) — maintien du modèle." if fr else f"🛡️ **Probable variance on {w_mot}** (`{w_roi:+.1f}%` ROI, but **CLV {w_clv_moy:+.2f}% > -1%**) — keeping model.")

    motors = [m for _, _, _, _, m in ranked]
    if len(motors) >= 2 and len(settled) >= 3:
        cum = {m: 0.0 for m in motors}
        rows = [{m: 0.0 for m in motors}]
        for p in settled:
            st_p = str(p.get("Statut", ""))
            mise, cote = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0), float(p.get("Cote", 1.0) or 1.0)
            raw_m = str(p.get("Moteur") or p.get("Algo") or ("🤖 IA" if fr else "🤖 AI"))
            mot = clean_motor_label("🤖 IA" if raw_m in ("—", "-", "None", "nan", "") else raw_m)
            if mot in cum:
                cum[mot] = round(cum[mot] + (mise * (cote - 1.0) if ("✅" in st_p or "Gagné" in st_p) else -mise), 2)
                rows.append(dict(cum))
        _render_motors_svg_chart(rows, motors, fr)


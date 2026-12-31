from datetime import datetime, timedelta
import html
import re
import streamlit as st
from database import load_db

_PALETTE = ("#10b981", "#3b82f6", "#f59e0b", "#ec4899", "#8b5cf6", "#06b6d4", "#f97316", "#84cc16")
_OFFICIAL_TOKENS = ("v4", "v5", "v6", "v7", "v8", "v9", "compromis", "ia", "ai", "darwin", "symbolic", "genesis", "quant", "poisson")


def _clean_motor_label(raw: str) -> str:
    s = re.sub(r"\s+", " ", str(raw or "")).strip()
    low = s.lower()
    if "v7" in low:
        return "👑 V7 Symbolic"
    if "v9" in low:
        return "🧬 V9 Genesis"
    if "v6" in low:
        return "⚛️ V6 Quant"
    if "v5" in low:
        return "🦎 V5 Darwin"
    if "v4" in low:
        return "🔮 V4 Meta"
    return s


def _get_active_custom_names() -> set[str]:
    names = set()
    try:
        db = load_db() or {}
        raw_u = str(st.session_state.get("user") or st.session_state.get("user_id") or "").strip().lower()
        uid = next((k for k in db if k != "_v4_meta" and k.lower() == raw_u), "")
        u = db.get(uid) if uid else {}
        ca = u.get("custom_algos") if isinstance(u, dict) else {}
        if isinstance(ca, dict):
            names.update(str(k).strip().lower() for k in ca.keys() if not str(k).startswith("__"))
        loc = st.session_state.get("_local_custom_algos")
        if isinstance(loc, dict):
            names.update(str(k).strip().lower() for k in loc.keys() if not str(k).startswith("__"))
    except Exception:
        pass
    return names


def _is_active_motor(label: str, active_customs: set[str]) -> bool:
    clean_no_emoji = re.sub(r"^[^\w]+", "", label).strip().lower()
    if any(tok in clean_no_emoji for tok in _OFFICIAL_TOKENS):
        return True
    if not active_customs:
        return True
    return clean_no_emoji in active_customs or any(c in clean_no_emoji for c in active_customs)


def filter_paris_period(plist: list, fr: bool, key: str = "stats_period") -> list:
    if not plist:
        return plist
    p_all = "♾️ Tout" if fr else "♾️ All"
    p_30d = "📅 30 jours" if fr else "📅 30 days"
    p_15b = "🎯 15 derniers" if fr else "🎯 Last 15"
    sel = st.radio(
        "Période" if fr else "Period",
        [p_all, p_30d, p_15b],
        horizontal=True,
        label_visibility="collapsed",
        key=key,
    )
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
    span = (vmax - vmin) or 1.0
    n = max(1, len(rows) - 1)

    def _xy(i: int, v: float) -> tuple[float, float]:
        x = pad_l + (i / n) * (w - pad_l - pad_r)
        y = h - pad_y - ((v - vmin) / span) * (h - 2 * pad_y)
        return round(x, 1), round(y, 1)

    _, y_zero = _xy(0, 0.0)
    _, y_max = _xy(0, vmax)
    _, y_min = _xy(0, vmin)

    polylines, legend_items = [], []
    for idx, mot in enumerate(motors):
        col = _PALETTE[idx % len(_PALETTE)]
        pts = [_xy(i, float(r[mot])) for i, r in enumerate(rows)]
        poly_str = " ".join(f"{x},{y}" for x, y in pts)
        last_val = float(rows[-1][mot])
        polylines.append(
            f'<polyline points="{poly_str}" fill="none" stroke="{col}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="{pts[-1][0]}" cy="{pts[-1][1]}" r="3.5" fill="{col}"/>'
        )
        safe_m = html.escape(str(mot))
        val_col = "#10b981" if last_val > 0 else ("#ef4444" if last_val < 0 else "#94a3b8")
        legend_items.append(
            f'<span style="display:inline-flex;align-items:center;gap:5px;background:rgba(30,41,59,0.85);padding:3px 8px;border-radius:6px;font-size:11px;line-height:1.3;color:#e2e8f0;">'
            f'<span style="width:8px;height:8px;border-radius:50%;background:{col};flex-shrink:0;"></span>'
            f'<span>{safe_m}</span>'
            f'<b style="color:{val_col};">{last_val:+.2f}€</b>'
            f'</span>'
        )

    title = "📈 Évolution du Profit Net (€) par Moteur IA" if fr else "📈 Net Profit (€) Curve by AI Engine"
    svg_html = f"""
    <div style="display:block;width:100%;box-sizing:border-box;background:rgba(15,23,42,0.55);border:1px solid rgba(148,163,184,0.18);border-radius:10px;padding:10px;margin:8px 0 18px 0;clear:both;">
      <div style="font-size:12px;font-weight:600;color:#cbd5e1;margin-bottom:6px;">{title}</div>
      <svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;max-height:165px;display:block;overflow:hidden;">
        <line x1="{pad_l}" y1="{y_zero}" x2="{w - pad_r}" y2="{y_zero}" stroke="rgba(148,163,184,0.55)" stroke-width="1.2" stroke-dasharray="4,4"/>
        <text x="2" y="{y_max + 4}" fill="#64748b" font-size="10" font-family="sans-serif">{vmax:+.1f}€</text>
        <text x="2" y="{y_zero + 3}" fill="#94a3b8" font-size="10" font-family="sans-serif">0€</text>
        <text x="2" y="{y_min + 2}" fill="#64748b" font-size="10" font-family="sans-serif">{vmin:+.1f}€</text>
        {''.join(polylines)}
      </svg>
      <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;">
        {''.join(legend_items)}
      </div>
    </div>
    """
    st.markdown(svg_html, unsafe_allow_html=True)


def render_motors_dashboard(plist: list, par_moteur: dict, fr: bool):
    settled = []
    for p in plist:
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        if any(k in st_p for k in ("✅", "Gagné", "❌", "Perdu")):
            settled.append(p)
    if not settled:
        return

    active_customs = _get_active_custom_names()
    merged_moteur: dict[str, dict] = {}
    for raw_mot, d in par_moteur.items():
        clean_m = _clean_motor_label(raw_mot)
        if not _is_active_motor(clean_m, active_customs):
            continue
        acc = merged_moteur.setdefault(clean_m, {"P": 0, "G": 0, "B": 0.0, "M": 0.0, "CLV": []})
        acc["P"] += d.get("P", 0)
        acc["G"] += d.get("G", 0)
        acc["B"] += d.get("B", 0.0)
        acc["M"] += d.get("M", 0.0)
        acc["CLV"].extend(d.get("CLV") or [])

    ranked = []
    for mot, d in merged_moteur.items():
        if d["P"] > 0 and d["M"] > 0:
            roi = (d["B"] / d["M"]) * 100.0
            wr = (d["G"] / d["P"]) * 100.0
            ranked.append((roi, d["B"], d["P"], wr, mot))
    ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)

    if ranked:
        leaders = [r for r in ranked if r[2] >= 3 and r[0] > 0]
        if leaders:
            best_roi, best_prof, best_n, best_wr, best_mot = leaders[0]
            st.success(
                f"🏆 **Moteur Leader : {best_mot}** → ROI **{best_roi:+.1f}%** (`{best_prof:+.2f} €` sur {best_n} paris • {best_wr:.0f}% réussite)"
                if fr else
                f"🏆 **Top Engine: {best_mot}** → ROI **{best_roi:+.1f}%** (`{best_prof:+.2f} €` over {best_n} bets • {best_wr:.0f}% win rate)"
            )

        worst_roi, worst_prof, worst_n, _, worst_mot = ranked[-1]
        if len(ranked) > 1 and worst_n >= 15 and worst_roi <= -8.0:
            w_clvs = (merged_moteur.get(worst_mot, {}).get("CLV") or [])[-25:]
            n_clv = len(w_clvs)
            w_clv_moy = (sum(w_clvs) / n_clv) if n_clv > 0 else None

            if n_clv >= 15 and w_clv_moy is not None and w_clv_moy <= -1.0:
                is_custom = not any(f"V{d}" in worst_mot.upper() for d in ("4", "5", "6", "7", "8", "9"))
                action_txt = (
                    ("recalibre-le dans le **Labo IA**." if fr else "retrain it in **AI Lab**.")
                    if is_custom else
                    ("recalibrage automatique Cloud activé cette nuit." if fr else "Cloud auto-retraining triggered tonight.")
                )
                st.warning(
                    f"🚨 **Règle Unique ({worst_mot})** : ROI **`{worst_roi:+.1f}%`** & CLV **`{w_clv_moy:+.2f}%`** (`{worst_prof:+.2f} €` sur {n_clv}p) — {action_txt}"
                    if fr else
                    f"🚨 **Unique Rule ({worst_mot})**: ROI **`{worst_roi:+.1f}%`** & CLV **`{w_clv_moy:+.2f}%`** (`{worst_prof:+.2f} €` over {n_clv}b) — {action_txt}"
                )
            elif w_clv_moy is not None and w_clv_moy > -1.0:
                st.info(
                    f"🛡️ **Variance probable sur {worst_mot}** (`{worst_roi:+.1f}%` ROI, mais **CLV {w_clv_moy:+.2f}% > -1%**) — maintien du modèle en cours."
                    if fr else
                    f"🛡️ **Probable variance on {worst_mot}** (`{worst_roi:+.1f}%` ROI, but **CLV {w_clv_moy:+.2f}% > -1%**) — keeping model active."
                )

    motors = [m for _, _, _, _, m in ranked]
    if len(motors) >= 2 and len(settled) >= 3:
        cum = {m: 0.0 for m in motors}
        rows = [{m: 0.0 for m in motors}]
        for p in settled:
            st_p = str(p.get("Statut", ""))
            mise, cote = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0), float(p.get("Cote", 1.0) or 1.0)
            raw_m = str(p.get("Moteur") or p.get("Algo") or ("🤖 IA" if fr else "🤖 AI"))
            if raw_m in ("—", "-", "None", "nan", ""):
                raw_m = "🤖 IA" if fr else "🤖 AI"
            mot = _clean_motor_label(raw_m)
            if mot in cum:
                cum[mot] = round(cum[mot] + (mise * (cote - 1.0) if ("✅" in st_p or "Gagné" in st_p) else -mise), 2)
                rows.append(dict(cum))
        _render_motors_svg_chart(rows, motors, fr)

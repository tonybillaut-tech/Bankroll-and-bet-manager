import streamlit as st
import pandas as pd
from moteur import CHAMPIONNATS, get_v4_params

_FLAGS = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}

def _fmt_flag(s):
    txt = str(s or "—")
    for c, f in _FLAGS.items():
        if txt.startswith(f"{c} "): return f"{f}{txt[len(c):]}"
    return txt

def _dt_cols(x):
    pts = str(x.get("date", "—")).split(" ", 1)
    return next(iter(pts)), str(x.get("heure") or (pts[1] if len(pts) > 1 else "04:30 UTC"))

def render_top10(db: dict, fr: bool):
    rows, col_lig = [], ("Ligue" if fr else "League")
    for n, c in CHAMPIONNATS.items():
        p = get_v4_params(db, c)
        v4 = round(float(p.get("roi_bt", 0)), 1)
        v5, v6, v7, v8, v9 = p.get("darwin_roi"), p.get("quant_roi"), p.get("apex_roi"), p.get("oracle_roi"), p.get("genesis_roi")
        _, lead = max([(v4, "🤖 V4")] + [(float(x), lb) for x, lb in ((v5, "🦖 V5"), (v6, "⚛️ V6"), (v7, "👑 V7"), (v8, "🌌 V8"), (v9, "🧬 V9")) if x is not None])
        rows.append({col_lig: n, "Leader": lead, "🤖 V4": v4, "🦖 V5": v5, "⚛️ V6": v6, "👑 V7": v7, "🌌 V8": v8, "🧬 V9": v9})
    df_top = pd.DataFrame(rows).sort_values("🧬 V9", ascending=False, na_position="last")
    podium = sorted([(round(float(df_top[k].dropna().mean()), 1) if df_top[k].notna().any() else 0.0, k) for k in ("🤖 V4", "🦖 V5", "⚛️ V6", "👑 V7", "🌌 V8", "🧬 V9")], reverse=True)[:3]

    with st.container(border=True):
        st.markdown(f"**{'🏅 Podium Moyen Global' if fr else '🏅 Global Average Podium'}**")
        for col, med, (val, nom) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium):
            col.metric(f"{med} {nom}", f"{val:+.1f}%")

    with st.container(border=True):
        nb_l = len(df_top)
        etendre = st.toggle(f"↕️ Afficher les {nb_l} ligues" if fr else f"↕️ Show all {nb_l} leagues", False, key="top10_full")
        st.dataframe(df_top, use_container_width=True, hide_index=True, height=(nb_l * 35 + 38) if etendre else 360)

    t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
    with st.expander("🧬 Journal Auto-Trains (04h30)" if fr else "🧬 Nightly Auto-Train Logs", expanded=False):
        if isinstance(t_logs, list) and t_logs:
            st.dataframe(pd.DataFrame([{"Date": _dt_cols(x)[0], ("Heure" if fr else "Time"): _dt_cols(x)[1], ("Durée" if fr else "Duration"): str(x.get("duree", "—"))} for x in t_logs]), use_container_width=True, hide_index=True)
            if st.button("📋 Rapport dernier cycle" if fr else "📋 Last cycle report", key="btn_rep_at", use_container_width=True):
                st.session_state["show_at_rep"] = not st.session_state.get("show_at_rep", False)
            if st.session_state.get("show_at_rep", False):
                cur = next(iter(t_logs)); dc, hc = _dt_cols(cur)
                v9_s = f" • 🧬 **{float(cur['v9']):+.1f}%**" if cur.get("v9") is not None else ""
                st.info(f"**📋 {dc} • {hc}** — {cur.get('ligues', f'{nb_l}/{nb_l}')} • 🦖 **{float(cur.get('v5', 0)):+.1f}%** • ⚛️ **{float(cur.get('v6', 0)):+.1f}%** • 👑 **{float(cur.get('v7', 0)):+.1f}%** • 🌌 **{float(cur.get('v8', 0)):+.1f}%**{v9_s} • Top : {_fmt_flag(cur.get('top', '—'))}")
                

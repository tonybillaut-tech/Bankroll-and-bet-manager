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

    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    trained_items = [v for k, v in meta.items() if not str(k).startswith("_") and isinstance(v, dict) and v.get("trained")]
    key_map = [("🤖 V4", "roi_bt"), ("🦖 V5", "darwin_roi"), ("⚛️ V6", "quant_roi"), ("👑 V7", "apex_roi"), ("🌌 V8", "oracle_roi"), ("🧬 V9", "genesis_roi")]

    if trained_items:
        podium_scores = []
        for lbl, k_meta in key_map:
            vals = [float(it[k_meta]) for it in trained_items if it.get(k_meta) is not None]
            podium_scores.append((round(sum(vals) / len(vals), 1) if vals else 0.0, lbl))
        podium = sorted(podium_scores, reverse=True)[:3]
    else:
        podium = sorted([(round(float(df_top[k].dropna().mean()), 1) if df_top[k].notna().any() else 0.0, k) for k, _ in key_map], reverse=True)[:3]

    with st.container(border=True):
        st.markdown(f"**{'🏅 Podium Moyen Global' if fr else '🏅 Global Average Podium'}**")
        for col, med, (val, nom) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium):
            col.metric(f"{med} {nom}", f"{val:+.1f}%")

    st.dataframe(df_top, use_container_width=True, hide_index=True)

    t_logs = meta.get("_train_logs") if isinstance(meta.get("_train_logs"), list) and meta.get("_train_logs") else meta.get("_train_history")

    with st.expander("🧬 Journal Auto-Trains (04h30)" if fr else "🧬 Nightly Auto-Train Logs", expanded=True):
        if isinstance(t_logs, list) and t_logs:
            df_j = pd.DataFrame([
                {
                    "Date": _dt_cols(x)[0],
                    ("Heure" if fr else "Time"): _dt_cols(x)[1],
                    ("Durée" if fr else "Duration"): str(x.get("duree", "—")),
                    "Records": x.get("records", "—"),
                }
                for x in t_logs
            ])
            st.dataframe(df_j, use_container_width=True, hide_index=True)
        else:
            st.caption("Aucun cycle enregistré pour le moment." if fr else "No cycle recorded yet.")

    if isinstance(t_logs, list) and t_logs and t_logs[0].get("v5") is not None:
        cur = t_logs[0]
        dc, hc = _dt_cols(cur)
        rm = cur.get("rec_m") if isinstance(cur.get("rec_m"), dict) else {}
        lig_s = cur.get("ligues", f"{len(df_top)}/{len(df_top)}")
        rec_s = f" • **{cur['records']}** records" if cur.get("records") is not None else ""
        par_s = f" • **{cur['paris_oos']}** paris OOS" if cur.get("paris_oos") is not None else ""
        mig_s = f" ({cur['migrants']} migrants)" if cur.get("migrants") is not None else ""
        top3_s = cur.get("top3") or _fmt_flag(cur.get("top", "—"))
        for c_code, flag in _FLAGS.items():
            top3_s = top3_s.replace(f"{c_code} (", f"{flag} {c_code} (")

        with st.container(border=True):
            st.markdown(f"**📋 {'Rapport complet du dernier cycle' if fr else 'Full Last Cycle Report'} — {dc} • {hc}**")
            st.caption(f"{lig_s} {'ligues actives' if fr else 'active leagues'}{rec_s}{par_s}")
            c1, c2, c3 = st.columns(3)
            c1.markdown(f"🤖 **V4** : `{float(cur.get('v4', 0)):+.1f}%` ({rm.get('v4', '—')} rec)")
            c2.markdown(f"🦖 **V5** : `{float(cur.get('v5', 0)):+.1f}%` ({rm.get('v5', '—')} rec)")
            c3.markdown(f"⚛️ **V6** : `{float(cur.get('v6', 0)):+.1f}%` ({rm.get('v6', '—')} rec)")
            c4, c5, c6 = st.columns(3)
            c4.markdown(f"👑 **V7** : `{float(cur.get('v7', 0)):+.1f}%` ({rm.get('v7', '—')} rec)")
            c5.markdown(f"🌌 **V8** : `{float(cur.get('v8', 0)):+.1f}%` ({rm.get('v8', '—')} rec)")
            c6.markdown(f"🧬 **V9** : `{float(cur.get('v9', 0)):+.1f}%` ({rm.get('v9', '—')} rec){mig_s}")
            st.markdown(f"🏆 **{'Top ligues' if fr else 'Top leagues'}** : {top3_s}")
    elif isinstance(meta.get("_last_report"), str) and meta.get("_last_report"):
        st.info(meta["_last_report"])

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
        v5, v6, v7, v8, v9, tv2 = p.get("darwin_roi"), p.get("quant_roi"), p.get("apex_roi"), p.get("oracle_roi"), p.get("genesis_roi"), p.get("tony_v2_roi")
        _, lead = max([(v4, "🤖 V4")] + [(float(x), lb) for x, lb in ((v5, "🦖 V5"), (v6, "⚛️ V6"), (v7, "👑 V7"), (v8, "🌌 V8"), (v9, "🧬 V9"), (tv2, "📐 Tony v2")) if x is not None])
        rows.append({col_lig: n, "Leader": lead, "🤖 V4": v4, "🦖 V5": v5, "⚛️ V6": v6, "👑 V7": v7, "🌌 V8": v8, "🧬 V9": v9, "📐 Tony v2": tv2})
    df_top = pd.DataFrame(rows).sort_values("🧬 V9", ascending=False, na_position="last")

    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    trained_items = [v for k, v in meta.items() if not str(k).startswith("_") and isinstance(v, dict) and v.get("trained")]
    key_map = [("🤖 V4", "roi_bt"), ("🦖 V5", "darwin_roi"), ("⚛️ V6", "quant_roi"), ("👑 V7", "apex_roi"), ("🌌 V8", "oracle_roi"), ("🧬 V9", "genesis_roi"), ("📐 Tony v2", "tony_v2_roi")]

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

    with st.expander("🧬 Journal Auto-Trains (04h30)" if fr else "🧬 Nightly Auto-Train Logs", expanded=False):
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
        prev = t_logs[1] if len(t_logs) > 1 and isinstance(t_logs[1], dict) else None
        dc, hc = _dt_cols(cur)
        rm = cur.get("rec_m") if isinstance(cur.get("rec_m"), dict) else {}
        deltas = cur.get("deltas") if isinstance(cur.get("deltas"), dict) else {}
        lig_s = cur.get("ligues", f"{len(df_top)}/{len(df_top)}")
        rec_s = f" • **{cur['records']}** records" if cur.get("records") is not None else ""
        par_lbl = "paris test" if fr else "test bets"
        par_s = f" • **{cur['paris_oos']}** {par_lbl}" if cur.get("paris_oos") is not None else ""
        mig_s = f" • **{cur['migrants']}** mig." if cur.get("migrants") is not None else ""

        raw_top3 = cur.get("top3") or _fmt_flag(cur.get("top", "—"))
        top_items = [x.strip() for x in raw_top3.split("•") if x.strip()]
        fmt_tops = []
        for it in top_items:
            for c_code, flag in _FLAGS.items():
                if it.startswith(f"{c_code} "):
                    it = f"{flag} {it}"
                    break
            fmt_tops.append(it)

        with st.container(border=True):
            st.markdown(f"**📋 {'Rapport du dernier cycle' if fr else 'Last Cycle Report'}** (`{dc} • {hc}`)")
            st.caption(f"{lig_s} {'ligues' if fr else 'leagues'}{rec_s}{par_s}{mig_s}")
            st.divider()
            st.markdown(f"**🏆 {'Podium ligues' if fr else 'Top leagues'}**")
            for med, item in zip(("🥇", "🥈", "🥉"), fmt_tops):
                st.markdown(f"{med} {item}")

            if prev and prev.get("v9") is not None:
                st.divider()
                st.markdown(f"**🔍 {'Transparence (vs cycle précédent)' if fr else 'Transparency (vs previous cycle)'}**")
                d_oos = int(cur.get("paris_oos", 0)) - int(prev.get("paris_oos", 0))
                all_m = [("🧬 V9", "v9"), ("🌌 V8", "v8"), ("👑 V7", "v7"), ("⚛️ V6", "v6"), ("🦖 V5", "v5"), ("🤖 V4", "v4"), ("📐 Tony v2", "tv2")]
                all_m.sort(key=lambda x: float(cur.get(x[1], 0)), reverse=True)
                for lbl_m, k_m in all_m:
                    if cur.get(k_m) is None:
                        continue
                    v_now = float(cur.get(k_m, 0))
                    v_old = float(prev.get(k_m, v_now))
                    diff = round(v_now - v_old, 1)
                    nb_r = int(rm.get(k_m, 0))
                    td = deltas.get(k_m) if isinstance(deltas.get(k_m), dict) else None
                    lig_tag = ""
                    if td and td.get("fd"):
                        fd_c = str(td["fd"])
                        lig_tag = f" · {_FLAGS.get(fd_c, '')} {fd_c} `{float(td.get('d', 0)):+.1f} pt`"
                    if diff == 0 and nb_r == 0:
                        why = "stable (aucun record)" if fr else "stable (no new record)"
                    elif diff == 0 and nb_r > 0:
                        why = f"génome renforcé ({nb_r} rec)" if fr else f"genome upgraded ({nb_r} rec)"
                    elif diff < 0 and nb_r > 0:
                        why = f"score ajusté au volume ({nb_r} rec, volume test {d_oos:+d})" if fr else f"volume-adjusted score ({nb_r} rec, test vol {d_oos:+d})"
                    elif diff < 0:
                        why = "variance court terme" if fr else "short-term variance"
                    else:
                        why = f"+{nb_r} record(s)" if fr else f"+{nb_r} new record(s)"
                    st.markdown(f"- {lbl_m} : `{v_old:+.1f}%` → **`{v_now:+.1f}%`** (`{diff:+.1f} pt` · {why}{lig_tag})")
    elif isinstance(meta.get("_last_report"), str) and meta.get("_last_report"):
        st.info(meta["_last_report"])
        

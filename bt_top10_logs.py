import streamlit as st
import pandas as pd


def _dt_cols(x: dict) -> tuple[str, str]:
    pts = str(x.get("date", "—")).split(" ", 1)
    return next(iter(pts)), str(x.get("heure") or (pts[1] if len(pts) > 1 else "04:30 UTC"))


def _fmt_flag(s: str, flags: dict) -> str:
    txt = str(s or "—")
    for c, f in flags.items():
        if txt.startswith(f"{c} "):
            return f"{f}{txt[len(c):]}"
    return txt


def render_train_logs_and_report(meta: dict, df_top: pd.DataFrame, flags: dict, fr: bool) -> None:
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
        par_s = f" • **{cur['paris_oos']}** {'paris test' if fr else 'test bets'}" if cur.get("paris_oos") is not None else ""
        mig_s = f" • **{cur['migrants']}** mig." if cur.get("migrants") is not None else ""

        raw_top3 = cur.get("top3") or _fmt_flag(cur.get("top", "—"), flags)
        fmt_tops = []
        for it in [x.strip() for x in raw_top3.split("•") if x.strip()]:
            for c_code, flag in flags.items():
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

            if prev and prev.get("v7") is not None:
                st.divider()
                st.markdown(f"**🔍 {'Transparence (vs cycle précédent)' if fr else 'Transparency (vs previous cycle)'}**")
                d_oos = int(cur.get("paris_oos", 0)) - int(prev.get("paris_oos", 0))
                all_m = [("🧪 V7", "v7"), ("🦖 V5", "v5"), ("🤖 V4", "v4"), ("🎯 Tv2", "tv2")]
                all_m.sort(key=lambda x: float(cur.get(x[1], 0)), reverse=True)
                for lbl_m, k_m in all_m:
                    if cur.get(k_m) is None:
                        continue
                    v_now, v_old = float(cur.get(k_m, 0)), float(prev.get(k_m, cur.get(k_m, 0)))
                    diff = round(v_now - v_old, 1)
                    nb_r = int(rm.get(k_m, 0))
                    td = deltas.get(k_m) if isinstance(deltas.get(k_m), dict) else None
                    lig_tag = f" · {flags.get(str(td['fd']), '')} {td['fd']} `{float(td.get('d', 0)):+.1f} pt`" if (td and td.get("fd")) else ""
                    if diff == 0 and nb_r == 0:
                        why = "stable"
                    elif diff == 0 and nb_r > 0:
                        why = f"génome renforcé ({nb_r} rec)" if fr else f"genome upgraded ({nb_r} rec)"
                    elif diff < 0 and nb_r > 0:
                        why = f"ajusté au volume ({nb_r} rec, test {d_oos:+d})" if fr else f"volume-adjusted ({nb_r} rec, test {d_oos:+d})"
                    elif diff < 0:
                        why = "variance court terme" if fr else "short-term variance"
                    else:
                        why = f"+{nb_r} record(s)" if fr else f"+{nb_r} new record(s)"
                    st.markdown(f"- {lbl_m} : `{v_old:+.1f}%` → **`{v_now:+.1f}%`** (`{diff:+.1f} pt` · {why}{lig_tag})")
    elif isinstance(meta.get("_last_report"), str) and meta.get("_last_report"):
        st.info(meta["_last_report"])

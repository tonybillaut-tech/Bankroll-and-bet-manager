import math
import streamlit as st
import pandas as pd
from moteur import CHAMPIONNATS, get_v4_params

_EXCLUDED_CUPS = {"CL", "WC"}
_LEAGUES_ONLY = {k: v for k, v in CHAMPIONNATS.items() if v not in _EXCLUDED_CUPS}
_FLAGS = {next(iter(v)): next(iter(k.split())) for k, v in _LEAGUES_ONLY.items()}

def _fmt_flag(s):
    txt = str(s or "—")
    for c, f in _FLAGS.items():
        if txt.startswith(f"{c} "):
            return f"{f}{txt[len(c):]}"
    return txt

def _dt_cols(x):
    pts = str(x.get("date", "—")).split(" ", 1)
    return next(iter(pts)), str(x.get("heure") or (pts[1] if len(pts) > 1 else "04:30 UTC"))

def _grade_20_from_metrics(roi: float | None, wr_pct: float | None = None, selectivity: float = 0.45) -> float:
    """
    Convertit (sélectivité, réussite, ROI) en une note objective sur 20 :
    I = sqrt(selectivity) * (wr / 100) * max(0, roi)
    Note /20 = 20 * I / (I + 6)
    """
    if roi is None or float(roi) <= 0.0:
        return 0.0
    r_val = float(roi)
    wr = float(wr_pct) if (wr_pct is not None and float(wr_pct) > 0) else min(72.0, 52.0 + r_val * 0.45)
    sel = max(0.05, min(1.0, float(selectivity)))
    raw_idx = math.sqrt(sel) * (wr / 100.0) * r_val
    grade = 20.0 * (raw_idx / (raw_idx + 6.0))
    return round(min(20.0, max(0.0, grade)), 1)

def render_top10(db: dict, fr: bool):
    rows, col_lig = [], ("Ligue" if fr else "League")
    col_note = "Note /20" if fr else "Score /20"
    key_map = [
        ("🧬 V9", "genesis_roi"), ("🌌 V8", "oracle_roi"), ("🧪 V7", "apex_roi"),
        ("⚛️ V6", "quant_roi"), ("🦖 V5", "darwin_roi"), ("🤖 V4", "roi_bt"),
        ("📈 V3", "v3_roi"), ("⚡ V2", "v2_roi"), ("🎯 Tv2", "tony_v2_roi"), ("📐 Tv1", "tony_v1_roi"),
    ]

    leader_counts = {lbl: 0 for lbl, _ in key_map}
    valid_leagues_count = 0

    for n, c in _LEAGUES_ONLY.items():
        p = get_v4_params(db, c)
        vals_row = {lbl: p.get(k) for lbl, k in key_map}
        is_tr = bool(p.get("trained"))
        v4_f = round(float(vals_row["🤖 V4"]), 1) if (is_tr and vals_row["🤖 V4"] is not None) else None
        vals_row["🤖 V4"] = v4_f
        valid_pairs = [(float(v), lb) for lb, v in vals_row.items() if v is not None]
        if not valid_pairs:
            continue

        top_val, lead = max(valid_pairs)
        max_disp = round(top_val, 1)
        leader_counts[lead] = leader_counts.get(lead, 0) + 1
        valid_leagues_count += 1
        wr_lig = p.get("win_rate") or p.get("wr")
        bets_lig = p.get("paris") or p.get("bets")
        matches_lig = p.get("total_matches") or p.get("matches") or 100
        sel_lig = (float(bets_lig) / float(matches_lig)) if (bets_lig and matches_lig) else 0.45
        note_lig = f"{_grade_20_from_metrics(max_disp, wr_lig, sel_lig):.1f}"
        rows.append({col_lig: n, "Leader": lead, "Max": max_disp, col_note: note_lig, **vals_row})

    if not rows:
        st.info(
            "⏳ **Réinitialisation v4 effectuée** — le classement des ligues apparaîtra dès la fin du cycle d'entraînement cloud."
            if fr else
            "⏳ **v4 reset complete** — league rankings will appear once the cloud training cycle finishes."
        )
        return

    df_top = pd.DataFrame(rows).sort_values("Max", ascending=False, na_position="last")
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    trained_items = [
        v for k, v in meta.items()
        if not str(k).startswith("_") and str(k) not in _EXCLUDED_CUPS and isinstance(v, dict) and v.get("trained")
    ]

    model_summary_rows = []
    tot_lg = max(1, valid_leagues_count)
    for lbl, k_meta in key_map:
        if trained_items:
            vals = [float(it[k_meta]) for it in trained_items if it.get(k_meta) is not None]
            avg_roi = round(sum(vals) / len(vals), 1) if vals else 0.0
        else:
            avg_roi = round(float(df_top[lbl].dropna().mean()), 1) if (not df_top.empty and df_top[lbl].notna().any()) else 0.0

        lead_share = leader_counts.get(lbl, 0) / tot_lg
        eff_sel = min(1.0, 0.35 + 0.50 * lead_share)
        grade_m = _grade_20_from_metrics(avg_roi, selectivity=eff_sel)
        model_summary_rows.append({
            "Modèle" if fr else "Model": lbl,
            col_note: f"{grade_m:.1f}",
            "ROI Moyen" if fr else "Avg ROI": f"{avg_roi:+.1f}%",
            "Ligues #1" if fr else "Top Leagues": f"{leader_counts.get(lbl, 0)}/{valid_leagues_count}",
            "_sort_grade": grade_m,
            "_sort_roi": avg_roi,
        })

    df_models_grade = (
        pd.DataFrame(model_summary_rows)
        .sort_values(by=["_sort_grade", "_sort_roi"], ascending=False)
        .drop(columns=["_sort_grade", "_sort_roi"])
    )

    podium = list(
        zip(
            [float(r.replace("%", "")) for r in df_models_grade["ROI Moyen" if fr else "Avg ROI"].head(3)],
            df_models_grade["Modèle" if fr else "Model"].head(3),
            df_models_grade[col_note].head(3),
        )
    )

    with st.container(border=True):
        st.markdown(f"**{'🏅 Podium Moyen Global (10 modèles)' if fr else '🏅 Global Average Podium (10 models)'}**")
        for col, med, (val, nom, note_s) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium):
            col.metric(f"{med} {nom}", f"{val:+.1f}%", f"{note_s} / 20")

    with st.expander("📊 Classement & Note /20 des 10 modèles" if fr else "📊 10 Models Ranking & Score /20", expanded=False):
        st.dataframe(df_models_grade, use_container_width=True, hide_index=True)

    st.dataframe(df_top, use_container_width=True, hide_index=True)

    t_logs = meta.get("_train_logs") if isinstance(meta.get("_train_logs"), list) and meta.get("_train_logs") else meta.get("_train_history")
    with st.expander("🧬 Journal Auto-Trains (04h30)" if fr else "🧬 Nightly Auto-Train Logs", expanded=False):
        if isinstance(t_logs, list) and t_logs:
            df_j = pd.DataFrame([{"Date": _dt_cols(x)[0], ("Heure" if fr else "Time"): _dt_cols(x)[1], ("Durée" if fr else "Duration"): str(x.get("duree", "—")), "Records": x.get("records", "—")} for x in t_logs])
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
        fmt_tops = []
        for it in [x.strip() for x in raw_top3.split("•") if x.strip()]:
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
                all_m = [("🧬 V9", "v9"), ("🌌 V8", "v8"), ("🧪 V7", "v7"), ("⚛️ V6", "v6"), ("🦖 V5", "v5"), ("🤖 V4", "v4"), ("📈 V3", "v3"), ("⚡ V2", "v2"), ("🎯 Tv2", "tv2"), ("📐 Tv1", "tv1")]
                all_m.sort(key=lambda x: float(cur.get(x[1], 0)), reverse=True)
                for lbl_m, k_m in all_m:
                    if cur.get(k_m) is None:
                        continue
                    v_now = float(cur.get(k_m, 0))
                    v_old = float(prev.get(k_m, v_now))
                    diff = round(v_now - v_old, 1)
                    nb_r = int(rm.get(k_m, 0))
                    td = deltas.get(k_m) if isinstance(deltas.get(k_m), dict) else None
                    lig_tag = f" · {_FLAGS.get(str(td['fd']), '')} {td['fd']} `{float(td.get('d', 0)):+.1f} pt`" if (td and td.get("fd")) else ""
                    if diff == 0 and nb_r == 0:
                        why = "stable" if fr else "stable"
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

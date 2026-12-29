import math
import streamlit as st
import pandas as pd
from bt_clv_helpers import get_clv_summary_from_meta, resolve_clv_badge
from bt_top10_logs import render_train_logs_and_report
from moteur import CHAMPIONNATS, get_v4_params

_EXCLUDED_CUPS = {"CL", "WC"}
_LEAGUES_ONLY = {k: v for k, v in CHAMPIONNATS.items() if v not in _EXCLUDED_CUPS}
_FLAGS = {next(iter(v)): next(iter(k.split())) for k, v in _LEAGUES_ONLY.items()}


def _grade_20_from_metrics(roi: float | None, wr_pct: float | None = None, selectivity: float = 0.45) -> float:
    if roi is None or float(roi) <= 0.0:
        return 0.0
    r_val = float(roi)
    wr = float(wr_pct) if (wr_pct is not None and float(wr_pct) > 0) else min(72.0, 52.0 + r_val * 0.45)
    sel = max(0.05, min(1.0, float(selectivity)))
    raw_idx = math.sqrt(sel) * (wr / 100.0) * r_val
    return round(min(20.0, max(0.0, 20.0 * (raw_idx / (raw_idx + 6.0)))), 1)


def render_top10(db: dict, fr: bool):
    rows, col_lig = [], ("Ligue" if fr else "League")
    col_note = "Note /20" if fr else "Score /20"
    key_map = [("🧪 V7", "apex_roi"), ("🦖 V5", "darwin_roi"), ("🤖 V4", "roi_bt"), ("🎯 Tv2", "tony_v2_roi")]
    leader_counts = {lbl: 0 for lbl, _ in key_map}
    valid_leagues_count = 0

    for n, c in _LEAGUES_ONLY.items():
        p = get_v4_params(db, c)
        vals_row = {lbl: p.get(k) for lbl, k in key_map}
        vals_row["🤖 V4"] = round(float(vals_row["🤖 V4"]), 1) if (bool(p.get("trained")) and vals_row["🤖 V4"] is not None) else None
        valid_pairs = [(float(v), lb) for lb, v in vals_row.items() if v is not None]
        if not valid_pairs:
            continue

        top_val, lead = max(valid_pairs)
        max_disp = round(top_val, 1)
        leader_counts[lead] = leader_counts.get(lead, 0) + 1
        valid_leagues_count += 1
        bets_lig = p.get("paris") or p.get("bets")
        matches_lig = p.get("total_matches") or p.get("matches") or 100
        sel_lig = (float(bets_lig) / float(matches_lig)) if (bets_lig and matches_lig) else 0.45
        note_lig = f"{_grade_20_from_metrics(max_disp, p.get('win_rate') or p.get('wr'), sel_lig):.1f}"
        rows.append({col_lig: n, "Leader": lead, "Max": max_disp, col_note: note_lig, **vals_row})

    if not rows:
        st.info("⏳ **Réinitialisation v4 effectuée** — le classement apparaîtra dès la fin du cycle cloud." if fr else "⏳ **v4 reset complete** — rankings will appear after the cloud cycle.")
        return

    df_top = pd.DataFrame(rows).sort_values("Max", ascending=False, na_position="last")
    meta = db.get("_v4_meta", {}) if isinstance(db, dict) else {}
    clv_summary = get_clv_summary_from_meta(meta)
    trained_items = [v for k, v in meta.items() if not str(k).startswith("_") and str(k) not in _EXCLUDED_CUPS and isinstance(v, dict) and v.get("trained")]

    model_summary_rows = []
    tot_lg = max(1, valid_leagues_count)
    for lbl, k_meta in key_map:
        if trained_items:
            vals = [float(it[k_meta]) for it in trained_items if it.get(k_meta) is not None]
            avg_roi = round(sum(vals) / len(vals), 1) if vals else 0.0
        else:
            avg_roi = round(float(df_top[lbl].dropna().mean()), 1) if (not df_top.empty and df_top[lbl].notna().any()) else 0.0

        eff_sel = min(1.0, 0.35 + 0.50 * (leader_counts.get(lbl, 0) / tot_lg))
        grade_m = _grade_20_from_metrics(avg_roi, selectivity=eff_sel)
        model_summary_rows.append({
            "Modèle" if fr else "Model": lbl,
            col_note: f"{grade_m:.1f}",
            "ROI Moyen" if fr else "Avg ROI": f"{avg_roi:+.1f}%",
            "CLV (Forward)": resolve_clv_badge(lbl, clv_summary),
            "Ligues #1" if fr else "Top Leagues": f"{leader_counts.get(lbl, 0)}/{valid_leagues_count}",
            "_sort_grade": grade_m,
            "_sort_roi": avg_roi,
        })

    df_models_grade = pd.DataFrame(model_summary_rows).sort_values(by=["_sort_grade", "_sort_roi"], ascending=False).drop(columns=["_sort_grade", "_sort_roi"])
    podium = list(zip(
        [float(r.replace("%", "")) for r in df_models_grade["ROI Moyen" if fr else "Avg ROI"].head(3)],
        df_models_grade["Modèle" if fr else "Model"].head(3),
        df_models_grade[col_note].head(3),
        df_models_grade["CLV (Forward)"].head(3),
    ))

    with st.container(border=True):
        st.markdown(f"**{'🏅 Podium Moyen Global (4 modèles)' if fr else '🏅 Global Average Podium (4 models)'}**")
        for col, med, (val, nom, note_s, clv_s) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium):
            col.metric(f"{med} {nom}", f"{val:+.1f}%", f"{note_s} / 20" if clv_s == "CLV —" else f"{note_s} / 20 • {clv_s}")

    with st.expander("📊 Classement & Note /20 des 4 modèles" if fr else "📊 4 Models Ranking & Score /20", expanded=False):
        st.dataframe(df_models_grade, use_container_width=True, hide_index=True)

    st.dataframe(df_top, use_container_width=True, hide_index=True)
    render_train_logs_and_report(meta, df_top, _FLAGS, fr)

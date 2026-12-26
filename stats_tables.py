import streamlit as st
import pandas as pd

TABLE_CSS = """
<style>
.ss-tbl-wrap { overflow-x: auto; margin: 8px 0 6px 0; border-radius: 10px; border: 1px solid rgba(148,163,184,0.18); background: rgba(15,23,42,0.45); }
.ss-tbl-wrap table { width: 100%; border-collapse: collapse; font-size: 13px; color: #e2e8f0; }
.ss-tbl-wrap th { background: rgba(30,41,59,0.85); color: #94a3b8; font-weight: 600; text-align: left; padding: 8px 10px; border-bottom: 1px solid rgba(148,163,184,0.2); white-space: nowrap; }
.ss-tbl-wrap td { padding: 7px 10px; border-bottom: 1px solid rgba(148,163,184,0.1); white-space: nowrap; }
.ss-tbl-wrap tr:last-child td { border-bottom: none; }
</style>
"""

def _table_insight(data_dict: dict, use_clv: bool, is_motor: bool, fr: bool) -> str:
    if use_clv:
        valid = [(k, sum(v["CLV"]) / len(v["CLV"]), len(v["CLV"])) for k, v in data_dict.items() if len(v["CLV"]) >= 2]
        if not valid:
            return ""
        valid.sort(key=lambda x: x[1], reverse=True)
        best_k, best_c, best_n = valid[0]
        worst_k, worst_c, _ = valid[-1]
        if len(valid) == 1 or best_k == worst_k:
            return f"💡 **Lecture CLV :** **{best_k}** affiche **{best_c:+.2f}%** sur {best_n} paris." if fr else f"💡 **CLV Insight:** **{best_k}** averages **{best_c:+.2f}%** over {best_n} bets."
        return (
            f"💡 **Lecture CLV :** Meilleure anticipation sur **{best_k}** (**{best_c:+.2f}%**) • Plus fragile sur **{worst_k}** (**{worst_c:+.2f}%**)."
            if fr else
            f"💡 **CLV Insight:** Best closing edge on **{best_k}** (**{best_c:+.2f}%**) • Weakest on **{worst_k}** (**{worst_c:+.2f}%**)."
        )

    valid = [(k, v["B"], (v["B"] / v["M"] * 100.0) if v["M"] > 0 else 0.0, v["P"]) for k, v in data_dict.items() if v["P"] >= 2]
    if not valid:
        return ""
    valid.sort(key=lambda x: (x[1], x[2]), reverse=True)
    best_k, best_b, best_r, best_p = valid[0]
    worst_k, worst_b, worst_r, worst_p = valid[-1]
    lbl = ("moteur" if is_motor else "championnat") if fr else ("engine" if is_motor else "league")

    parts = []
    if best_b > 0:
        parts.append(f"🏆 Top {lbl} : **{best_k}** (**{best_b:+.2f} €**, ROI **{best_r:+.1f}%** sur {best_p}p)" if fr else f"🏆 Top {lbl}: **{best_k}** (**{best_b:+.2f} €**, ROI **{best_r:+.1f}%** over {best_p}b)")
    if worst_b < 0 and worst_k != best_k:
        parts.append(f"⚠️ Point faible : **{worst_k}** (**{worst_b:+.2f} €**, ROI **{worst_r:+.1f}%** sur {worst_p}p)" if fr else f"⚠️ Weak spot: **{worst_k}** (**{worst_b:+.2f} €**, ROI **{worst_r:+.1f}%** over {worst_p}b)")
    if not parts:
        return f"💡 **Lecture :** Équilibre global sur les {lbl}s actifs (≥ 2 paris)." if fr else f"💡 **Insight:** Balanced performance across active {lbl}s (≥ 2 bets)."
    return " • ".join(parts)

def render_stats_table(data_dict: dict, label_col: str, use_clv: bool, is_motor: bool, fr: bool):
    if not data_dict:
        return
    rows = []
    if use_clv:
        for k, v in sorted(data_dict.items(), key=lambda x: (len(x[1]["CLV"]) > 0, (sum(x[1]["CLV"]) / len(x[1]["CLV"])) if x[1]["CLV"] else -999.0), reverse=True):
            n_clv = len(v["CLV"]); avg_c = (sum(v["CLV"]) / n_clv) if n_clv > 0 else None
            rows.append({
                label_col: k,
                ("Paris" if fr else "Bets"): n_clv if n_clv > 0 else v["P"],
                ("Clôture %" if fr else "CLV %"): f"{avg_c:+.2f}%" if avg_c is not None else "—",
                ("Battus" if fr else "Beat"): f"{(sum(1 for c in v['CLV'] if c > 0) / n_clv * 100.0):.0f}%" if n_clv > 0 else "—",
            })
    else:
        for k, v in sorted(data_dict.items(), key=lambda x: (x[1]["P"] > 0, x[1]["B"]), reverse=True):
            rows.append({
                label_col: k,
                ("Paris" if fr else "Bets"): v["P"],
                "%": f"{v['G'] / max(1, v['P']) * 100:.0f}%",
                ("Rend. %" if fr else "ROI %"): f"{(v['B'] / v['M'] * 100.0) if v['M'] > 0 else 0.0:+.1f}%",
                "€": f"{v['B']:+.2f}",
            })
    html = pd.DataFrame(rows).to_html(index=False, border=0)
    st.markdown(f'<div class="ss-tbl-wrap">{html}</div>', unsafe_allow_html=True)
    if (note := _table_insight(data_dict, use_clv, is_motor, fr)):
        st.caption(note)

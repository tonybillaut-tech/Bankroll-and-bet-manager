from datetime import datetime
import pandas as pd
import streamlit as st
from post_match_calibrator import get_calibrated_probability

def sync_lambdas(t1, t2, l1, l2):
    tot_l = max(1.2, float(l1) + float(l2))
    r = max(0.25, min(4.0, (float(t1) / max(1.0, float(t2))) ** 0.55))
    return round(tot_l * r / (1.0 + r), 2), round(tot_l / (1.0 + r), 2)

def format_data_freshness(df, fr: bool) -> str:
    if not isinstance(df, pd.DataFrame) or df.empty:
        return ""
    src = str(df.attrs.get("source") or "CSV Football-Data")
    last_d = str(df.attrs.get("last_date") or (df["Date"].iloc[-1] if "Date" in df.columns else "")).strip()
    ico = "📡" if "Live" in src else "📊"
    stale = ""
    if len(last_d) >= 8:
        for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
            try:
                dt_m = datetime.strptime(last_d[:10], fmt)
                if (datetime.now() - dt_m).days >= 6:
                    stale = " ⚠️ (CSV non actualisé)" if fr else " ⚠️ (CSV delayed)"
                break
            except Exception:
                continue
    d_txt = f" • {'au' if fr else 'as of'} **{last_d}**" if last_d else ""
    return f"{ico} **{src}**{d_txt} ({len(df)} {'matchs' if fr else 'matches'}){stale}"

def apply_post_match_calib(mot_lbl: str, code_val: str, pr_c: float, c_th: float, fr: bool) -> tuple[float, float]:
    p_cal, diag = get_calibrated_probability(mot_lbl or "IA", str(code_val or "GLOBAL"), pr_c / 100.0)
    if diag.get("calibrated"):
        pr_c = round(p_cal * 100.0, 1)
        c_th = round(100.0 / max(1.0, pr_c), 2)
        d_pct = diag["delta"] * 100.0
        st.caption(
            f"🎯 **Calibration Post-Match** : Brier **{diag['brier']:.3f}** • Ajustement **{d_pct:+.1f}%** ({diag['n']} verdicts)"
            if fr else
            f"🎯 **Post-Match Calibration**: Brier **{diag['brier']:.3f}** • Adjustment **{d_pct:+.1f}%** ({diag['n']} verdicts)"
        )
    return pr_c, c_th

def render_panier_shortcut(u: dict, fr: bool):
    plist = u.get("paris") if isinstance(u, dict) else []
    nb_pan = sum(1 for p in (plist or []) if isinstance(p, dict) and ("🛒" in str(p.get("Statut", "")) or "Panier" in str(p.get("Statut", ""))))
    lbl = f"🛒 Aller au Panier ({nb_pan} match{'s' if nb_pan > 1 else ''})" if fr else f"🛒 Go to Bet Slip ({nb_pan} match{'es' if nb_pan > 1 else ''})"
    if st.button(lbl, key="ana_go_panier_btn", use_container_width=True):
        for nav_k in ("nav_tab", "active_tab", "menu", "tab", "page", "onglet"):
            if nav_k in st.session_state:
                st.session_state[nav_k] = "🛒 Panier"
        st.session_state["_jump_to_panier"] = True
        st.query_params["tab"] = "panier"
        st.rerun()

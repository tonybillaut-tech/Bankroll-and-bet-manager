from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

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

    ranked = []
    for mot, d in par_moteur.items():
        if d.get("P", 0) > 0 and d.get("M", 0) > 0:
            roi = (d["B"] / d["M"]) * 100.0
            wr = (d["G"] / d["P"]) * 100.0
            ranked.append((roi, d["B"], d["P"], wr, mot))
    ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)

    if ranked:
        best_roi, best_prof, best_n, best_wr, best_mot = ranked[0]
        worst_roi, worst_prof, worst_n, _, worst_mot = ranked[-1]
        if best_roi > 0:
            st.success(
                f"🏆 **Moteur Leader : {best_mot}** → ROI **{best_roi:+.1f}%** (`{best_prof:+.2f} €` sur {best_n} paris • {best_wr:.0f}% réussite)"
                if fr else
                f"🏆 **Top Engine: {best_mot}** → ROI **{best_roi:+.1f}%** (`{best_prof:+.2f} €` over {best_n} bets • {best_wr:.0f}% win rate)"
            )

        # Règle Unique harmonisée : >= 15 paris avec CLV mesuré, ROI <= -8.0% ET CLV moyen <= -1.0%
        if len(ranked) > 1 and worst_n >= 15 and worst_roi <= -8.0:
            w_clvs = (par_moteur.get(worst_mot, {}).get("CLV") or [])[-25:]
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
            mot = str(p.get("Moteur") or p.get("Algo") or ("🤖 IA" if fr else "🤖 AI"))
            if mot in ("—", "-", "None", "nan", ""):
                mot = "🤖 IA" if fr else "🤖 AI"
            if mot in cum:
                cum[mot] = round(cum[mot] + (mise * (cote - 1.0) if ("✅" in st_p or "Gagné" in st_p) else -mise), 2)
                rows.append(dict(cum))
        st.caption("📈 **Évolution du Profit Net (€) par Moteur IA**" if fr else "📈 **Net Profit (€) Curve by AI Engine**")
        st.line_chart(pd.DataFrame(rows), height=210, use_container_width=True)

import streamlit as st
from stats_charts import get_clv as _get_clv

def is_contrarian(p: dict) -> bool:
    """Identifie un pari contrarian (contre le favori bookmaker ou divergence >= +8% vs proba juste)."""
    c_played = float(p.get("Cote") or 0.0)
    pr_model = float(p.get("Proba") or 0.0)
    c3 = p.get("Cotes3")
    pr_str = str(p.get("Pronostic") or "")

    not_fav = False
    p_fair = (100.0 / c_played) if c_played > 1.01 else 0.0

    if isinstance(c3, (list, tuple)) and len(c3) == 3:
        try:
            odds = [float(x) for x in c3]
            if all(x > 1.01 for x in odds):
                min_odd = min(odds)
                inv_sum = sum(1.0 / x for x in odds)
                idx = 0 if "(1)" in pr_str or pr_str.startswith("1 ") else (1 if "(N)" in pr_str else (2 if "(2)" in pr_str or pr_str.startswith("2 ") else -1))
                if idx >= 0:
                    not_fav = odds[idx] > (min_odd + 0.05)
                    p_fair = ((1.0 / odds[idx]) / inv_sum) * 100.0
                elif c_played > 1.01:
                    not_fav = c_played > (min_odd + 0.05)
        except (ValueError, TypeError):
            pass

    if not_fav:
        return True
    if pr_model > 0.0 and p_fair > 0.0 and (pr_model - p_fair) >= 8.0:
        return True
    try:
        edge_v = float(p.get("Edge") or 0.0)
        if edge_v >= 18.0:
            return True
    except (ValueError, TypeError):
        pass
    return False

def render_contrarian_section(paris_ia: list, cap_dep: float, render_block_fn, fr: bool):
    contra = [p for p in paris_ia if is_contrarian(p)]
    consen = [p for p in paris_ia if not is_contrarian(p)]

    def _quick_kpis(sub: list):
        g = l = 0
        m_tot = prof = 0.0
        clvs = []
        for p in sub:
            st_p = str(p.get("Statut", ""))
            mise, cote, clv = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0), float(p.get("Cote", 1.0) or 1.0), _get_clv(p)
            if clv is not None:
                clvs.append(clv)
            if "✅" in st_p or "Gagné" in st_p:
                g += 1; m_tot += mise; prof += mise * (cote - 1.0)
            elif "❌" in st_p or "Perdu" in st_p:
                l += 1; m_tot += mise; prof -= mise
        term = g + l
        wr = (g / term * 100.0) if term > 0 else 0.0
        roi = (prof / m_tot * 100.0) if m_tot > 0 else 0.0
        clv_m = (sum(clvs) / len(clvs)) if clvs else None
        return term, wr, roi, prof, clv_m

    t_co, wr_co, roi_co, prof_co, clv_co = _quick_kpis(contra)
    t_cs, wr_cs, roi_cs, prof_cs, clv_cs = _quick_kpis(consen)

    with st.container(border=True):
        st.markdown("### ⚡ Contrarian vs 🤝 Consensus")
        st.caption(
            "Mesure la vraie valeur ajoutée des modèles IA lorsqu'ils s'opposent au favori du bookmaker ou dépassent sa proba juste de **≥ +8%**."
            if fr else
            "Measures true AI edge when opposing the bookmaker favorite or beating fair implied probability by **≥ +8%**."
        )
        c1, c2 = st.columns(2)
        clv_co_s = f" • CLV {clv_co:+.1f}%" if clv_co is not None else ""
        clv_cs_s = f" • CLV {clv_cs:+.1f}%" if clv_cs is not None else ""
        c1.metric(f"⚡ Contrarian ({t_co})", f"{roi_co:+.1f}%", f"{wr_co:.0f}% • {prof_co:+.2f} €{clv_co_s}")
        c2.metric(f"🤝 Consensus ({t_cs})", f"{roi_cs:+.1f}%", f"{wr_cs:.0f}% • {prof_cs:+.2f} €{clv_cs_s}")

        if t_co >= 5 and t_cs >= 5:
            if roi_co > roi_cs and roi_co > 0:
                st.caption("💡 **Verdict :** Tes modèles créent leur meilleur avantage en **contre-courant** du marché." if fr else "💡 **Verdict:** Your models generate their strongest edge **against** market consensus.")
            elif roi_cs > 0 and roi_co <= 0:
                st.caption("💡 **Verdict :** Le **Consensus** porte la rentabilité ; surveille les moteurs perdants en Contrarian ci-dessous." if fr else "💡 **Verdict:** **Consensus** drives profitability; check losing contrarian engines below.")

    render_block_fn("⚡ Détail des Paris Contrarians IA" if fr else "⚡ AI Contrarian Bets Breakdown", contra, cap_dep, show_motors=True, fr=fr, key_prefix="contra")

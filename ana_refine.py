import streamlit as st
from i18n import get_lang
from refine_core import get_refine_factor, run_top3_refine

def render_refine(df, eq1, eq2, c1, cn, c2, dnb, v4c, res):
    fr = (get_lang() == "fr")
    btn_txt = f"🔬 Entraîner & Affiner le Top 3 IA sur {eq1} vs {eq2}" if fr else f"🔬 Train & Fine-Tune Top 3 AI on {eq1} vs {eq2}"
    if st.button(btn_txt, key="btn_ref_t3", use_container_width=True):
        bar = st.progress(0.05, text=f"📂 Extraction ({eq1} & {eq2})..." if fr else f"📂 Extracting ({eq1} & {eq2})...")
        res["ref"] = run_top3_refine(df, eq1, eq2, c1, cn, c2, dnb, v4c, bar, selected_moteur=res.get("moteur"))
        bar.empty()
        st.rerun()

    if res.get("ref"):
        n_m = res["ref"][0].get("n", 0)
        tot_b = max(1.0, res["t1"] + res["tn"] + res["t2"])
        base_c = [(f"1 DNB ({eq1})", 1.0 + res["t2"]/max(1.0, res["t1"]), c1*(cn-1)/cn), (f"2 DNB ({eq2})", 1.0 + res["t1"]/max(1.0, res["t2"]), c2*(cn-1)/cn)] if dnb else [(f"Victoire {eq1} (1)", tot_b/max(1.0, res["t1"]), c1), ("Match Nul (N)", tot_b/max(1.0, res["tn"]), cn), (f"Victoire {eq2} (2)", tot_b/max(1.0, res["t2"]), c2)]
        base_edges = {lbl: ((cr / ct) - 1.0) * 100.0 for lbl, ct, cr in base_c if ((cr / ct) - 1.0) * 100.0 >= 5.0 and cr >= 1.40}
        inv_s = (1.0 / c1) + (1.0 / cn) + (1.0 / c2)
        mkt = {"1": round((1.0 / c1) * 100 / inv_s, 1), "N": round((1.0 / cn) * 100 / inv_s, 1), "2": round((1.0 / c2) * 100 / inv_s, 1)}

        exp_lbl = f"🔬 Verdict Spécialisé Top 3 IA ({n_m} matchs • Marché {mkt['1']}% / {mkt['N']}% / {mkt['2']}%)" if fr else f"🔬 Top 3 AI Specialized Verdict ({n_m} matches • Market {mkt['1']}% / {mkt['N']}% / {mkt['2']}%)"
        with st.expander(exp_lbl, expanded=True):
            votes = {}
            for it in res["ref"]:
                v_txt = f"💎 **{it['vb'][1]}** *(+{it['vb'][0]}%)*" if it["vb"] else ("🛡️ Abstention" if fr else "🛡️ No Bet")
                meta_lbl = it.get("roi_lbl") or f"ROI {it['roi']:+.1f}%"
                st.write(f"• **{it['mot']}** *({meta_lbl})* : {it['p1']}% / {it['pn']}% / {it['p2']}% → {v_txt}")
                if it["vb"]:
                    votes[it["vb"][1]] = votes.get(it["vb"][1], 0) + 1
            if not votes:
                st.warning("🛡️ **Les 3 meilleures IA s'abstiennent après spécialisation → Prudence (mise 50%).**" if fr else "🛡️ **Top 3 AI abstain after specialization → Caution (50% stake).**")
            else:
                top_lbl, nb_v = max(votes.items(), key=lambda x: x[1])
                side_k = "1" if "(1)" in top_lbl or "1 DNB" in top_lbl else ("2" if "(2)" in top_lbl or "2 DNB" in top_lbl else "N")
                avg_p = sum(it[f"p{side_k.lower()}"] for it in res["ref"]) / len(res["ref"])
                edge_base = base_edges.get(top_lbl, 0.0)
                if base_edges and top_lbl not in base_edges:
                    st.error(f"🚨 **Contradiction frontale** : l'analyse initiale voit **{next(iter(base_edges))}** mais l'IA spécialisée bascule sur **{top_lbl}** !" if fr else f"🚨 **Direct Contradiction**: initial analysis sees **{next(iter(base_edges))}** but specialized AI flips to **{top_lbl}**!")
                elif mkt[side_k] < avg_p * 0.65 or edge_base >= 45.0:
                    st.warning(f"⚡ **Alerte Cote Fraîche ({mkt[side_k]}% marché vs {avg_p:.1f}% IA • Edge +{edge_base:.0f}%)** → mise réduite à **50%**.")
                elif nb_v >= 2:
                    coef = 100 if nb_v == 3 else 75
                    st.success(f"✅ **Signal Confirmé ({nb_v}/3)** sur **{top_lbl}** → Confiance Kelly : **{coef}%**.")
                else:
                    st.warning(f"⚠️ **Signal Isolé (1/3)** sur **{top_lbl}** → Mise prudente à **50%**.")


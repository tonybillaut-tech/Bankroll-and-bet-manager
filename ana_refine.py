import streamlit as st
from ana_core import eval_match
from algo_v5 import run_evolution
from quant import evolve_quant
from apex import evolve_apex
from oracle import evolve_oracle
from i18n import get_lang

def get_refine_factor(res, dnb, target_lbl=None):
    ref = res.get("ref")
    if not ref:
        return 1.0, ""
    eq1, eq2, c1, cn, c2 = res["eq1"], res["eq2"], res["c1"], res["cn"], res["c2"]
    tot_b = max(1.0, res["t1"] + res["tn"] + res["t2"])
    base_c = [(f"1 DNB ({eq1})", 1.0 + res["t2"]/max(1.0, res["t1"]), c1*(cn-1)/cn), (f"2 DNB ({eq2})", 1.0 + res["t1"]/max(1.0, res["t2"]), c2*(cn-1)/cn)] if dnb else [(f"Victoire {eq1} (1)", tot_b/max(1.0, res["t1"]), c1), ("Match Nul (N)", tot_b/max(1.0, res["tn"]), cn), (f"Victoire {eq2} (2)", tot_b/max(1.0, res["t2"]), c2)]
    base_edges = {lbl: ((cr / ct) - 1.0) * 100.0 for lbl, ct, cr in base_c if ((cr / ct) - 1.0) * 100.0 >= 5.0 and cr >= 1.40}
    inv_s = (1.0 / c1) + (1.0 / cn) + (1.0 / c2)
    mkt = {"1": round((1.0 / c1) * 100 / inv_s, 1), "N": round((1.0 / cn) * 100 / inv_s, 1), "2": round((1.0 / c2) * 100 / inv_s, 1)}
    votes = {}
    for it in ref:
        if it["vb"]:
            votes[it["vb"][1]] = votes.get(it["vb"][1], 0) + 1
    if not votes:
        return 0.0, "Abstention 3/3"
    top_lbl, nb_v = max(votes.items(), key=lambda x: x[1])
    if target_lbl and top_lbl != target_lbl:
        return 0.0, f"Contradiction → {top_lbl}"
    if base_edges and top_lbl not in base_edges:
        return 0.0, f"Contradiction → {top_lbl}"
    side_k = "1" if "(1)" in top_lbl or "1 DNB" in top_lbl else ("2" if "(2)" in top_lbl or "2 DNB" in top_lbl else "N")
    avg_p = sum(it[f"p{side_k.lower()}"] for it in ref) / len(ref)
    edge_base = base_edges.get(top_lbl, 0.0)
    if mkt[side_k] < avg_p * 0.65 or edge_base >= 45.0:
        return 0.50, "Cote Fraîche 50%"
    if nb_v == 3:
        return 1.0, "Confirmé 3/3"
    if nb_v == 2:
        return 0.75, "Confirmé 2/3 (75%)"
    return 0.50, "Isolé 1/3 (50%)"

def render_refine(df, eq1, eq2, c1, cn, c2, dnb, v4c, res):
    fr = (get_lang() == "fr")
    btn_txt = f"🔬 Entraîner & Affiner le Top 3 IA sur {eq1} vs {eq2}" if fr else f"🔬 Train & Fine-Tune Top 3 AI on {eq1} vs {eq2}"
    if st.button(btn_txt, key="btn_ref_t3", use_container_width=True):
        bar = st.progress(0.05, text=f"📂 1/5 • Extraction ({eq1} & {eq2})..." if fr else f"📂 1/5 • Extracting ({eq1} & {eq2})...")
        sub = df[(df["HomeTeam"].isin([eq1, eq2])) | (df["AwayTeam"].isin([eq1, eq2]))].reset_index(drop=True)
        df_fit = sub if len(sub) >= 12 else df
        dg, qc, ac, oc = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params"), v4c.get("oracle_params")
        r4 = float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0
        r5 = float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0
        r6 = float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -997.0
        r7 = float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -996.0
        r8 = float(v4c["oracle_roi"]) if v4c.get("oracle_roi") is not None else -995.0
        top3 = sorted([(r4, "🤖 V4"), (r5, "🦖 V5"), (r6, "⚛️ V6"), (r7, "👑 V7"), (r8, "🌌 V8")], reverse=True)[:3]

        if any(x in m for _, m in top3 for x in ("V5", "V7", "V8")):
            bar.progress(0.22, text=f"🦖 2/5 • V5 Darwin ({len(df_fit)} matchs)...")
            dg, _ = run_evolution(df_fit, n_pop=20, n_gen=12, seed_genome=dg)
        if any(x in m for _, m in top3 for x in ("V6", "V7", "V8")):
            bar.progress(0.45, text="⚛️ 3/5 • V6 Quant (xG & repos)...")
            qc, _, _ = evolve_quant(df_fit, seed_params=qc, n_iter=15)
        if any(x in m for _, m in top3 for x in ("V7", "V8")):
            bar.progress(0.68, text="👑 4/5 • V7 Apex...")
            ac, _, _ = evolve_apex(df_fit, darwin_genes=dg, quant_params=qc, seed_apex=ac, n_iter=15)
        meta_loc = {**v4c, "darwin_genes": dg, "quant_params": qc, "apex_params": ac, "oracle_params": oc}
        if any("V8" in m for _, m in top3):
            bar.progress(0.84, text="🌌 4.5/5 • V8 Oracle...")
            oc, _, _ = evolve_oracle(df_fit, v4c=meta_loc, seed_oracle=oc, n_iter=15)
            meta_loc["oracle_params"] = oc

        bar.progress(0.94, text="⚖️ 5/5 • Confrontation Top 3 IA..." if fr else "⚖️ 5/5 • Comparing Top 3 AI...")
        out = []
        for roi_m, name_m in top3:
            t1, tn, t2, _, _, _ = eval_match(name_m, df, eq1, eq2, c1, cn, c2, dg, qc, ac, meta_loc)
            tot = max(1.0, t1 + tn + t2)
            cands = [(f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1*(cn-1)/cn), (f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2*(cn-1)/cn)] if dnb else [(f"Victoire {eq1} (1)", tot/max(1.0, t1), c1), ("Match Nul (N)", tot/max(1.0, tn), cn), (f"Victoire {eq2} (2)", tot/max(1.0, t2), c2)]
            vbs = [(round(((cr / ct) - 1.0) * 100.0, 1), lbl) for lbl, ct, cr in cands if ((cr / ct) - 1.0) * 100.0 >= 5.0 and cr >= 1.40]
            out.append({"mot": name_m, "roi": roi_m, "p1": round(t1, 1), "pn": round(tn, 1), "p2": round(t2, 1), "vb": max(vbs, default=None), "n": len(df_fit)})
        bar.empty()
        res["ref"] = out
        st.rerun()

    if res.get("ref"):
        n_m = res["ref"][0].get("n", 0)
        tot_b = max(1.0, res["t1"] + res["tn"] + res["t2"])
        base_c = [(f"1 DNB ({eq1})", 1.0 + res["t2"]/max(1.0, res["t1"]), c1*(cn-1)/cn), (f"2 DNB ({eq2})", 1.0 + res["t1"]/max(1.0, res["t2"]), c2*(cn-1)/cn)] if dnb else [(f"Victoire {eq1} (1)", tot_b/max(1.0, res["t1"]), c1), ("Match Nul (N)", tot_b/max(1.0, res["tn"]), cn), (f"Victoire {eq2} (2)", tot_b/max(1.0, res["t2"]), c2)]
        base_edges = {lbl: ((cr / ct) - 1.0) * 100.0 for lbl, ct, cr in base_c if ((cr / ct) - 1.0) * 100.0 >= 5.0 and cr >= 1.40}
        inv_s = (1.0 / c1) + (1.0 / cn) + (1.0 / c2)
        mkt = {"1": round((1.0 / c1) * 100 / inv_s, 1), "N": round((1.0 / cn) * 100 / inv_s, 1), "2": round((1.0 / c2) * 100 / inv_s, 1)}

        exp_lbl = (
            f"🔬 Verdict Spécialisé Top 3 IA ({n_m} matchs • Marché {mkt['1']}% / {mkt['N']}% / {mkt['2']}%)"
            if fr else
            f"🔬 Top 3 AI Specialized Verdict ({n_m} matches • Market {mkt['1']}% / {mkt['N']}% / {mkt['2']}%)"
        )
        with st.expander(exp_lbl, expanded=True):
            votes = {}
            for it in res["ref"]:
                v_txt = f"💎 **{it['vb'][1]}** *(+{it['vb'][0]}%)*" if it["vb"] else ("🛡️ Abstention" if fr else "🛡️ No Bet")
                st.write(f"• **{it['mot']}** *(ROI {it['roi']:+.1f}%)* : {it['p1']}% / {it['pn']}% / {it['p2']}% → {v_txt}")
                if it["vb"]: votes[it["vb"][1]] = votes.get(it["vb"][1], 0) + 1
            if not votes:
                st.warning("🛡️ **Les 3 meilleures IA s'abstiennent après spécialisation → Prudence (mise 50%).**" if fr else "🛡️ **Top 3 AI abstain after specialization → Caution (50% stake).**")
            else:
                top_lbl, nb_v = max(votes.items(), key=lambda x: x[1])
                side_k = "1" if "(1)" in top_lbl or "1 DNB" in top_lbl else ("2" if "(2)" in top_lbl or "2 DNB" in top_lbl else "N")
                avg_p = sum(it[f"p{side_k.lower()}"] for it in res["ref"]) / len(res["ref"])
                edge_base = base_edges.get(top_lbl, 0.0)
                if base_edges and top_lbl not in base_edges:
                    st.error(
                        f"🚨 **Contradiction frontale** : l'analyse initiale voit **{next(iter(base_edges))}** mais l'IA spécialisée bascule sur **{top_lbl}** !"
                        if fr else
                        f"🚨 **Direct Contradiction**: initial analysis sees **{next(iter(base_edges))}** but specialized AI flips to **{top_lbl}**!"
                    )
                elif mkt[side_k] < avg_p * 0.65 or edge_base >= 45.0:
                    st.warning(f"⚡ **Alerte Cote Fraîche ({mkt[side_k]}% marché vs {avg_p:.1f}% IA • Edge +{edge_base:.0f}%)** → mise réduite à **50%**.")
                elif nb_v >= 2:
                    coef = 100 if nb_v == 3 else 75
                    st.success(f"✅ **Signal Confirmé ({nb_v}/3)** sur **{top_lbl}** → Confiance Kelly : **{coef}%**.")
                else:
                    st.warning(f"⚠️ **Signal Isolé (1/3)** sur **{top_lbl}** → Mise prudente à **50%**.")
    

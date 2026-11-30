import streamlit as st
from ana_core import eval_match

def render_refine(df, eq1, eq2, c1, cn, c2, dnb, v4c, res):
    if st.button("🔬 Affiner l'analyse (Top 3 IA de la ligue)", key="btn_ref_t3", use_container_width=True):
        dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
        r4 = float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0
        r5 = float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0
        r6 = float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -997.0
        r7 = float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -996.0
        top3 = sorted([(r4, "🤖 V4"), (r5, "🦖 V5"), (r6, "⚛️ V6"), (r7, "👑 V7")], reverse=True)[:3]
        out = []
        for roi_m, name_m in top3:
            t1, tn, t2, _, _, _ = eval_match(name_m, df, eq1, eq2, c1, cn, c2, dg, qc, ac, v4c)
            tot = max(1.0, t1 + tn + t2)
            cands = [(f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1*(cn-1)/cn), (f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2*(cn-1)/cn)] if dnb else [(f"Victoire {eq1} (1)", tot/max(1.0, t1), c1), ("Match Nul (N)", tot/max(1.0, tn), cn), (f"Victoire {eq2} (2)", tot/max(1.0, t2), c2)]
            vbs = [(round(((cr / ct) - 1.0) * 100.0, 1), lbl) for lbl, ct, cr in cands if ((cr / ct) - 1.0) * 100.0 >= 8.0 and cr >= 1.50]
            out.append({"mot": name_m, "roi": roi_m, "p1": round(t1, 1), "pn": round(tn, 1), "p2": round(t2, 1), "vb": max(vbs, default=None)})
        res["ref"] = out
        st.rerun()

    if res.get("ref"):
        with st.expander("🔬 Consensus du Top 3 IA sur cette ligue", expanded=True):
            votes = {}
            for it in res["ref"]:
                v_txt = f"💎 **{it['vb'][1]}** *(+{it['vb'][0]}%)*" if it["vb"] else "🛡️ Abstention"
                st.write(f"• **{it['mot']}** *(ROI {it['roi']:+.1f}%)* : {it['p1']}% / {it['pn']}% / {it['p2']}% → {v_txt}")
                if it["vb"]: votes[it["vb"][1]] = votes.get(it["vb"][1], 0) + 1
            if votes:
                top_lbl, nb_v = max(votes.items(), key=lambda x: x)
                coef = 100 if nb_v == 3 else (75 if nb_v == 2 else 50)
                badge = "🔥 Convergence Totale (3/3)" if nb_v == 3 else ("✅ Majorité IA (2/3)" if nb_v == 2 else "⚠️ Signal Isolé (1/3)")
                st.info(f"**{badge}** sur **{top_lbl}** → Confiance Kelly conseillée : **{coef}%**")
            else:
                st.warning("🛡️ **Les 3 meilleures IA s'abstiennent toutes sur ce match.**")
              

import streamlit as st
from moteur import calc_v2, calc_v3_dixon_coles, calc_v4_meta, calc_v5_darwin
from quant import predict_v6_quant
from apex import predict_v7_apex

def pick_opt(titre, opts, key, idx=0):
    if key not in st.session_state or st.session_state[key] not in opts:
        st.session_state[key] = opts[min(idx, len(opts) - 1)]
    cur = st.session_state[key]
    with st.expander(f"{titre} : {cur}", expanded=False):
        cols = st.columns(2) if len(opts) > 12 else [st.container()]
        for i, op in enumerate(opts):
            c = cols[i % len(cols)]
            if c.button(op, key=f"b_{key}_{i}", type="primary" if cur == op else "secondary", use_container_width=True):
                st.session_state[key] = op
                st.rerun()
    return st.session_state[key]

def eval_match(algo, df, eq1, eq2, c1, cn, c2, dg, qc, ac, v4c):
    if "V7" in algo:
        ax = predict_v7_apex(df, eq1, eq2, darwin_genes=dg, quant_params=qc, apex_params=ac)
        if ax:
            wd, cs = int(round(ax["w_d"] * 100)), int(round(ax["consensus"] * 100))
            return ax["p1"]*100.0, ax["pn"]*100.0, ax["p2"]*100.0, ax["lam_h"], ax["lam_a"], f"👑 Apex • Fusion : {wd}% 🦖 / {100-wd}% ⚛️ • Consensus : {cs}%"
    elif "V6" in algo:
        qr = predict_v6_quant(df, eq1, eq2, c1=c1, cn=cn, c2=c2, cloud_params=qc)
        if qr:
            rd = qr.get("rest_days")
            inf = f"⚛️ Quant • Repos : {eq1} ({rd}j) vs {eq2} ({rd}j)" if rd and all(rd) else ""
            return qr["p1"]*100.0, qr["pn"]*100.0, qr["p2"]*100.0, qr["lam_h"], qr["lam_a"], inf
    if "V4" in algo: return (*calc_v4_meta(df, eq1, eq2, C_val=v4c.get("C", 0.5), alpha=v4c.get("alpha", 0.8)), "")
    if "V3" in algo: return (*calc_v3_dixon_coles(df, eq1, eq2), "")
    if "V2" in algo: return (*calc_v2(df, eq1, eq2), "")
    return (*calc_v5_darwin(df, eq1, eq2, cloud_genome=dg), "")

def add_combo(match_s, lbl_s, cote_s, prob_s, code_s):
    legs = st.session_state.setdefault("combo_legs", [])
    legs[:] = [x for x in legs if x["match"] != match_s]
    if len(legs) < 4:
        legs.append({"match": match_s, "lbl": lbl_s, "cote": round(float(cote_s), 2), "prob": float(prob_s), "code": code_s})
        st.toast(f"🎫 Ajouté au Combiné ({len(legs)}/4)")
        

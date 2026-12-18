import streamlit as st
from moteur import calc_v2, calc_v3_dixon_coles, calc_v4_meta, calc_v5_darwin
from quant import predict_v6_quant
from apex import predict_v7_apex
from oracle import predict_v8_oracle
from genesis import predict_v9_genesis
from tony_v1 import calc_tony_v1
from tony_v2 import calc_tony_v2
from custom_algo import eval_custom_algo

def add_combo(*args, **kwargs): pass
def render_combo_box(*args, **kwargs): pass

def pick_opt(titre, opts, key, idx=0):
    if key not in st.session_state or st.session_state[key] not in opts:
        st.session_state[key] = opts[min(idx, len(opts) - 1)]
    cur = st.session_state[key]
    with st.expander(f"{titre} : {cur}", expanded=False):
        cols = st.columns(2) if len(opts) > 12 else [st.container()]
        for i, op in enumerate(opts):
            if cols[i % len(cols)].button(op, key=f"b_{key}_{i}", type="primary" if cur == op else "secondary", use_container_width=True):
                st.session_state[key] = op
                st.rerun()
    return st.session_state[key]

def _safe_probs(res_tuple):
    t1, tn, t2, l1, l2, inf = res_tuple
    tot = float(t1) + float(tn) + float(t2)
    if tot < 90.0:
        return 38.0, 31.0, 31.0, max(0.8, float(l1)), max(0.8, float(l2)), inf
    return float(t1), float(tn), float(t2), float(l1), float(l2), inf

def _probs_to_lambdas(p1_pct: float, p2_pct: float) -> tuple[float, float]:
    r = max(0.30, min(3.5, (max(1.0, p1_pct) / max(1.0, p2_pct)) ** 0.55))
    return round(2.55 * r / (1.0 + r), 2), round(2.55 / (1.0 + r), 2)

def _run_eval_raw(algo, df, eq1, eq2, c1, cn, c2, dg, qc, ac, v4c):
    df_s = df.tail(120).reset_index(drop=True)
    if eq1 not in set(df_s["HomeTeam"]) or eq2 not in set(df_s["AwayTeam"]):
        df_s = df.reset_index(drop=True)
    custom_map = v4c.get("_user_custom_algos") if isinstance(v4c.get("_user_custom_algos"), dict) else {}
    clean_name = str(algo).replace("🛠️", "").strip()
    if clean_name in custom_map:
        return _safe_probs(eval_custom_algo(df, eq1, eq2, custom_map[clean_name]))
    if "Tony (v2)" in algo or "TONY2" in algo:
        tv2 = calc_tony_v2(df, eq1, eq2, c1=c1, cn=cn, c2=c2, tony_params=v4c.get("tony_v2_params"))
        p1, pn, p2 = tv2["p1"] * 100.0, tv2["pn"] * 100.0, tv2["p2"] * 100.0
        g2 = tv2.get("detail", {}).get("params", (11, 6, 1.0, 1.0))
        return _safe_probs((p1, pn, p2, *_probs_to_lambdas(p1, p2), f"🎯 Tony (v2) • Fenêtre {g2[0]}m/{g2[1]}m • Terrain {g2[2]}"))
    if "Tony (v1)" in algo or "TONY" in algo:
        tv1 = calc_tony_v1(df, eq1, eq2, c1=c1, cn=cn, c2=c2)
        p1, pn, p2 = tv1["p1"] * 100.0, tv1["pn"] * 100.0, tv1["p2"] * 100.0
        return _safe_probs((p1, pn, p2, *_probs_to_lambdas(p1, p2), "📐 Tony (v1) • Heuristique 11m/6m"))
    if "V9" in algo:
        gn = predict_v9_genesis(df_s, eq1, eq2, c1=c1, cn=cn, c2=c2, genesis_genes=v4c.get("genesis_genes"), migrant_pool=v4c.get("_v9_migrants"))
        if gn: return _safe_probs((gn["p1"]*100.0, gn["pn"]*100.0, gn["p2"]*100.0, gn["lam_h"], gn["lam_a"], "🧬 Genesis • Évolution inter-ligues (13 gènes polyvalents)"))
    if "V8" in algo:
        oc = predict_v8_oracle(df_s, eq1, eq2, c1=c1, cn=cn, c2=c2, v4c=v4c)
        if oc: return _safe_probs((oc["p1"]*100.0, oc["pn"]*100.0, oc["p2"]*100.0, oc["lam_h"], oc["lam_a"], f"🌌 Oracle • Accord 5 IA : {oc['agree']}%{oc['sharp_tag']}"))
    if "V7" in algo:
        ax = predict_v7_apex(df_s, eq1, eq2, darwin_genes=dg, quant_params=qc, apex_params=ac)
        if ax: return _safe_probs((ax["p1"]*100.0, ax["pn"]*100.0, ax["p2"]*100.0, ax["lam_h"], ax["lam_a"], "🧪 V7 Symbolic • Programmation Génétique"))
    if "V6" in algo:
        qr = predict_v6_quant(df_s, eq1, eq2, c1=c1, cn=cn, c2=c2, cloud_params=qc)
        if qr:
            rd = qr.get("rest_days")
            inf = f"⚛️ Quant • Repos : {eq1} ({rd[0]}j) vs {eq2} ({rd[1]}j)" if isinstance(rd, (tuple, list)) and len(rd) >= 2 and all(rd) else ""
            return _safe_probs((qr["p1"]*100.0, qr["pn"]*100.0, qr["p2"]*100.0, qr["lam_h"], qr["lam_a"], inf))
    if "V4" in algo: return _safe_probs((*calc_v4_meta(df_s, eq1, eq2, C_val=v4c.get("C", 0.5), alpha=v4c.get("alpha", 0.8)), ""))
    if "V3" in algo: return _safe_probs((*calc_v3_dixon_coles(df_s, eq1, eq2), ""))
    if "V2" in algo:
        v2_r = calc_v2(df_s, eq1, eq2)
        s2 = max(0.01, float(v2_r[0]) + float(v2_r[1]) + float(v2_r[2]))
        return _safe_probs(((v2_r[0]/s2)*100.0, (v2_r[1]/s2)*100.0, (v2_r[2]/s2)*100.0, v2_r[3], v2_r[4], "⚡ V2 Poisson"))
    return _safe_probs((*calc_v5_darwin(df_s, eq1, eq2, cloud_genome=dg), ""))

def eval_match(algo, df, eq1, eq2, c1, cn, c2, dg, qc, ac, v4c):
    cache = st.session_state.setdefault("_eval_match_cache", {})
    last_d = str(df.iloc[-1].get("Date", "")) if (df is not None and not df.empty) else ""
    ckey = (str(algo), str(eq1), str(eq2), round(float(c1), 2), round(float(cn), 2), round(float(c2), 2), len(df), last_d, str(v4c.get("last_trained_sig", "")))
    if ckey in cache:
        return cache[ckey]
    res = _run_eval_raw(algo, df, eq1, eq2, c1, cn, c2, dg, qc, ac, v4c)
    if len(cache) >= 40:
        cache.pop(next(iter(cache)))
    cache[ckey] = res
    return res

def refine_top3(df, eq1, eq2, c1, cn, c2, dnb, v4c):
    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    pool = (("roi_bt", "🤖 V4", -999.0), ("darwin_roi", "🦖 V5", -998.0), ("quant_roi", "⚛️ V6", -997.0), ("apex_roi", "🧪 V7", -996.0), ("oracle_roi", "🌌 V8", -995.0), ("genesis_roi", "🧬 V9", -994.0), ("tony_v2_roi", "🎯 Tony (v2)", -993.0))
    top3 = sorted([(float(v4c.get(k) if v4c.get(k) is not None else d), lbl) for k, lbl, d in pool], reverse=True)[:3]
    out = []
    for roi_m, name_m in top3:
        t1, tn, t2, _, _, _ = eval_match(name_m, df, eq1, eq2, c1, cn, c2, dg, qc, ac, v4c)
        tot = max(1.0, t1 + tn + t2)
        cands = [(f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1*(cn-1)/cn, t1), (f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2*(cn-1)/cn, t2)] if dnb else [(f"Victoire {eq1} (1)", tot/max(1.0, t1), c1, t1), ("Match Nul (N)", tot/max(1.0, tn), cn, tn), (f"Victoire {eq2} (2)", tot/max(1.0, t2), c2, t2)]
        top_lbl, top_ct, top_cr, _ = max(cands, key=lambda x: x[3])
        edge_top = ((top_cr / top_ct) - 1.0) * 100.0
        vb = (round(edge_top, 1), top_lbl, round(top_ct, 2), top_cr) if (edge_top >= 8.0 and top_cr >= 1.50) else None
        out.append({"mot": name_m, "roi": roi_m, "p1": round(t1, 1), "pn": round(tn, 1), "p2": round(t2, 1), "vb": vb})
    return out


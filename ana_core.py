import streamlit as st
from datetime import datetime
from database import save_db
from moteur import calc_v2, calc_v3_dixon_coles, calc_v4_meta, calc_v5_darwin
from quant import predict_v6_quant
from apex import predict_v7_apex
from oracle import predict_v8_oracle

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
    if "V8" in algo:
        oc = predict_v8_oracle(df, eq1, eq2, c1=c1, cn=cn, c2=c2, v4c=v4c)
        if oc:
            return oc["p1"]*100.0, oc["pn"]*100.0, oc["p2"]*100.0, oc["lam_h"], oc["lam_a"], f"🌌 Oracle • Accord 4 IA : {oc['agree']}%{oc['sharp_tag']}"
    if "V7" in algo:
        ax = predict_v7_apex(df, eq1, eq2, darwin_genes=dg, quant_params=qc, apex_params=ac)
        if ax:
            wd, cs = int(round(ax["w_d"] * 100)), int(round(ax["consensus"] * 100))
            return ax["p1"]*100.0, ax["pn"]*100.0, ax["p2"]*100.0, ax["lam_h"], ax["lam_a"], f"👑 Apex • Fusion : {wd}% 🦖 / {100-wd}% ⚛️ • Consensus : {cs}%"
    elif "V6" in algo:
        qr = predict_v6_quant(df, eq1, eq2, c1=c1, cn=cn, c2=c2, cloud_params=qc)
        if qr:
            rd = qr.get("rest_days")
            inf = f"⚛️ Quant • Repos : {eq1} ({rd[0]}j) vs {eq2} ({rd[1]}j)" if isinstance(rd, (tuple, list)) and len(rd) >= 2 and all(rd) else ""
            return qr["p1"]*100.0, qr["pn"]*100.0, qr["p2"]*100.0, qr["lam_h"], qr["lam_a"], inf
    if "V4" in algo: return (*calc_v4_meta(df, eq1, eq2, C_val=v4c.get("C", 0.5), alpha=v4c.get("alpha", 0.8)), "")
    if "V3" in algo: return (*calc_v3_dixon_coles(df, eq1, eq2), "")
    if "V2" in algo: return (*calc_v2(df, eq1, eq2), "")
    return (*calc_v5_darwin(df, eq1, eq2, cloud_genome=dg), "")

def add_combo(match_s, lbl_s, cote_s, prob_s, code_s, src_s="🤖 IA"):
    legs = st.session_state.setdefault("combo_legs", [])
    legs[:] = [x for x in legs if x["match"] != match_s]
    if len(legs) < 5:
        legs.append({"match": match_s, "lbl": lbl_s, "cote": round(float(cote_s), 2), "prob": float(prob_s), "code": code_s, "src": src_s})
        st.session_state["flash_msg"] = f"🎫 Sélection ajoutée au Ticket Combiné ({len(legs)}/5) : {match_s} → {lbl_s} @ {float(cote_s):.2f}"

def render_combo_box(db, user, u, cap, dd_m):
    legs = st.session_state.get("combo_legs", [])
    if not legs: return
    with st.expander(f"🎫 Ticket Combiné ({len(legs)}/5 sélections)", expanded=True):
        c_tot = 1.0
        for idx, lg in enumerate(legs):
            c_tot *= lg["cote"]
            r1, r2 = st.columns((5, 1))
            r1.markdown(f"**{idx+1}. {lg['match']}** • `{lg['lbl']}` @ **{lg['cote']:.2f}**")
            if r2.button("✖️", key=f"cb_del_{idx}", use_container_width=True):
                legs.pop(idx); st.rerun()
        c_tot = round(c_tot, 2)
        kelly_def = min(max(0.50, round(cap * 0.015 * dd_m, 2)), max(0.50, float(cap)))
        st.caption(f"Cote totale : **{c_tot:.2f}** • Conseil Kelly : **{kelly_def:.2f} €**")
        m_cb = st.number_input("Mise Combiné (€)", 0.50, max(1.0, float(cap)), kelly_def, step=0.50, key="cb_mise_in")
        st.caption(f"Gain potentiel : **{round(m_cb * c_tot, 2):.2f} €**")
        b1, b2, b3 = st.columns(3)
        if b1.button("🗑️ Vider", key="cb_clr_all", use_container_width=True):
            st.session_state["combo_legs"] = []; st.rerun()
        if len(legs) >= 2 and b2.button("📝 Brouillon", key="cb_br_all", use_container_width=True):
            is_h = all("Humain" in str(x.get("src", "")) for x in legs)
            u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": next(iter(legs)).get("code", "CUP"), "Moteur": "👤 Humain" if is_h else "🎫 Combiné", "Match": " + ".join(x["match"] for x in legs), "Pronostic": " | ".join(x["lbl"] for x in legs), "Cote": c_tot, "Cote_init": c_tot, "Mise (€)": round(float(m_cb), 2), "Statut": "📝 Brouillon"})
            db[user] = u; save_db(db); st.session_state["combo_legs"] = []; st.session_state["flash_msg"] = f"📝 Combiné sauvegardé en brouillon (Cote {c_tot:.2f}) !"; st.rerun()
        if len(legs) >= 2 and b3.button(f"📥 ({m_cb:.2f} €)", key="cb_save_all", type="primary", use_container_width=True):
            is_h = all("Humain" in str(x.get("src", "")) for x in legs)
            u.setdefault("paris", []).append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": next(iter(legs)).get("code", "CUP"), "Moteur": "👤 Humain" if is_h else "🎫 Combiné", "Match": " + ".join(x["match"] for x in legs), "Pronostic": " | ".join(x["lbl"] for x in legs), "Cote": c_tot, "Mise (€)": round(float(m_cb), 2), "Statut": "⏳ En cours"})
            db[user] = u; save_db(db); st.session_state["combo_legs"] = []; st.session_state["flash_msg"] = f"✅ Ticket Combiné validé ({len(legs)} matchs • Cote {c_tot:.2f} • {m_cb:.2f} €) !"; st.rerun()

def refine_top3(df, eq1, eq2, c1, cn, c2, dnb, v4c):
    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    r4 = float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0
    r5 = float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0
    r6 = float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -997.0
    r7 = float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -996.0
    r8 = float(v4c["oracle_roi"]) if v4c.get("oracle_roi") is not None else -995.0
    top3 = sorted([(r4, "🤖 V4"), (r5, "🦖 V5"), (r6, "⚛️ V6"), (r7, "👑 V7"), (r8, "🌌 V8")], reverse=True)[:3]
    out = []
    for roi_m, name_m in top3:
        t1, tn, t2, _, _, _ = eval_match(name_m, df, eq1, eq2, c1, cn, c2, dg, qc, ac, v4c)
        tot = max(1.0, t1 + tn + t2)
        if dnb:
            cands = [(f"1 DNB ({eq1})", 1.0 + t2/max(1.0, t1), c1*(cn-1)/cn), (f"2 DNB ({eq2})", 1.0 + t1/max(1.0, t2), c2*(cn-1)/cn)]
        else:
            cands = [(f"Victoire {eq1} (1)", tot/max(1.0, t1), c1), ("Match Nul (N)", tot/max(1.0, tn), cn), (f"Victoire {eq2} (2)", tot/max(1.0, t2), c2)]
        vbs = [(round(((cr / ct) - 1.0) * 100.0, 1), lbl, round(ct, 2), cr) for lbl, ct, cr in cands if ((cr / ct) - 1.0) * 100.0 >= 8.0 and cr >= 1.50]
        out.append({"mot": name_m, "roi": roi_m, "p1": round(t1, 1), "pn": round(tn, 1), "p2": round(t2, 1), "vb": max(vbs, default=None)})
    return out
                     

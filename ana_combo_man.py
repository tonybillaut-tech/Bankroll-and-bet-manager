import streamlit as st
import pandas as pd
from datetime import datetime
from database import save_db
from moteur import CHAMPIONNATS, fetch_matches, get_v4_params
from ana_core import pick_opt, eval_match

_CODE_TO_FD = {next(iter(v)): v for v in CHAMPIONNATS.values()}

def _match_probs(db, fd_tup, eq1, eq2, cote_ref=2.00):
    sig = f"{next(iter(fd_tup))}:{eq1}:{eq2}"
    cache = st.session_state.setdefault("_mcm_prob_cache", {})
    if sig in cache:
        return cache[sig]
    v4c = get_v4_params(db, fd_tup)
    df, _ = fetch_matches(fd_tup)
    if df.empty:
        return None
    dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")
    cb = [(float(v4c["darwin_roi"]) if v4c.get("darwin_roi") is not None else -998.0, "🦖 V5"),
          (float(v4c["roi_bt"]) if v4c.get("roi_bt") is not None else -999.0, "🤖 V4"),
          (float(v4c["quant_roi"]) if v4c.get("quant_roi") is not None else -999.0, "⚛️ V6"),
          (float(v4c["apex_roi"]) if v4c.get("apex_roi") is not None else -999.0, "👑 V7")]
    _, best_m = max(cb)
    t1, tn, t2, _, _, _ = eval_match(best_m, df, eq1, eq2, cote_ref, 3.30, 3.30, dg, qc, ac, v4c)
    res = {"mot": best_m, "1": round(t1, 1), "N": round(tn, 1), "2": round(t2, 1)}
    cache[sig] = res
    return res

def _best_ai_pick(db, fd_tup, lg):
    mp = _match_probs(db, fd_tup, lg["eq1"], lg["eq2"], lg["cote"])
    if not mp: return None
    probs = {"1": mp["1"], "N": mp["N"], "2": mp["2"]}
    fav_k = max(probs, key=probs.get)
    fav_lbl = f"1 ({lg['eq1']})" if fav_k == "1" else ("N (Nul)" if fav_k == "N" else f"2 ({lg['eq2']})")
    pk = lg["p_code"]
    if lg.get("dnb") and pk in ("1", "2"):
        p_win, p_lose = (mp["1"], mp["2"]) if pk == "1" else (mp["2"], mp["1"])
        p_user = max(1.0, (p_win / max(1.0, p_win + p_lose)) * 100.0)
    else:
        p_user = max(1.0, probs.get(pk, 33.3))
    juste = round(100.0 / p_user, 2)
    edge = round(((lg["cote"] / juste) - 1.0) * 100.0, 1)
    avis = "💎 Value" if edge >= 8.0 else ("✅ Favori IA" if fav_k == pk else "⚠️ Outsider")
    return {"mot": mp["mot"], "fav": fav_lbl, "p_u": round(p_user, 1), "juste": juste, "edge": edge, "avis": avis}

def render_combo_manual(db, user, u, cap):
    st.markdown("### 🎫 Créateur de Ticket Combiné Manuel")
    st.caption("Compose librement un combiné de 2 à 6 matchs, active le DNB à la carte et compare à l'IA.")

    lig = pick_opt("🏟️ Compétition", list(CHAMPIONNATS.keys()), "cm_lig", 0)
    fd = CHAMPIONNATS.get(lig)
    code_fd = next(iter(fd))
    with st.spinner("Chargement des équipes..."):
        df, err = fetch_matches(fd)
    if df.empty: st.error(f"⚠️ Flux indisponible ({err})."); return

    eqs = sorted(set(df["HomeTeam"]).union(df["AwayTeam"]))
    eq1 = pick_opt("🏠 Domicile", eqs, "cm_eq1", 0)
    eq2 = pick_opt("✈️ Extérieur", eqs, "cm_eq2", 1)
    if eq1 == eq2: st.warning("Choisis deux équipes différentes."); return

    mp = _match_probs(db, fd, eq1, eq2)
    p1_s = f" ({mp['1']:.1f}%)" if mp else ""
    pn_s = f" ({mp['N']:.1f}%)" if mp else ""
    p2_s = f" ({mp['2']:.1f}%)" if mp else ""

    c_ch, c_ct = st.columns((2, 1))
    choix_map = {
        f"1 • {eq1}{p1_s}": ("1", f"Victoire {eq1} (1)"),
        f"N • Match Nul{pn_s}": ("N", "Match Nul (N)"),
        f"2 • {eq2}{p2_s}": ("2", f"Victoire {eq2} (2)")
    }
    sel_k = c_ch.selectbox("Issue choisie" + (f" • IA {mp['mot']}" if mp else ""), list(choix_map.keys()), key="cm_issue")
    cote_in = c_ct.number_input("Cote", 1.01, 50.0, value=None, placeholder="1.85", step=0.05, key="cm_cote")

    legs = st.session_state.setdefault("man_combo_legs", [])
    if st.button("➕ Ajouter ce match au Ticket", type="secondary", use_container_width=True):
        if not cote_in: st.warning("⚠️ Saisis la cote de ta sélection."); return
        match_lbl = f"{eq1} vs {eq2}"
        p_code, p_lbl = choix_map[sel_k]
        legs[:] = [x for x in legs if x["match"] != match_lbl]
        if len(legs) >= 6: st.warning("Maximum 6 sélections par ticket combiné."); return
        legs.append({"match": match_lbl, "eq1": eq1, "eq2": eq2, "p_code": p_code, "lbl": p_lbl, "cote": round(float(cote_in), 2), "base_cote": round(float(cote_in), 2), "dnb": False, "code": code_fd})
        st.session_state.pop("mcm_cmp", None)
        st.session_state["flash_msg"] = f"➕ Ajouté ({len(legs)}/6) : {match_lbl} → {p_lbl} @ {float(cote_in):.2f}"
        st.rerun()

    if legs:
        st.divider()
        st.markdown(f"#### 📋 Ton Ticket ({len(legs)}/6 sélections)")
        c_tot = 1.0
        for i, lg in enumerate(legs):
            c_tot *= lg["cote"]
            can_dnb = lg["p_code"] in ("1", "2")
            cols = st.columns((4, 2, 1)) if can_dnb else st.columns((6, 1))
            cols[0].markdown(f"**{i+1}. {lg['match']}** • `{lg['lbl']}` @ **{lg['cote']:.2f}**")
            if can_dnb:
                dnb_lbl = "✅ DNB" if lg.get("dnb") else "🔄 DNB"
                if cols[1].button(dnb_lbl, key=f"mcm_dnb_{i}", type="primary" if lg.get("dnb") else "secondary", use_container_width=True):
                    if lg.get("dnb"):
                        lg["dnb"], lg["cote"] = False, lg["base_cote"]
                        lg["lbl"] = f"Victoire {lg['eq1']} (1)" if lg["p_code"] == "1" else f"Victoire {lg['eq2']} (2)"
                        st.session_state.pop("mcm_cmp", None); st.rerun()
                    else:
                        st.session_state["mcm_dnb_edit"] = i; st.rerun()
            if cols[-1].button("✖️", key=f"mcm_del_{i}", use_container_width=True):
                legs.pop(i); st.session_state.pop("mcm_cmp", None); st.session_state.pop("mcm_dnb_edit", None); st.rerun()

            if st.session_state.get("mcm_dnb_edit") == i:
                dc1, dc2 = st.columns((3, 1))
                c_dnb_new = dc1.number_input("Cote DNB bookmaker", 1.01, 50.0, value=max(1.01, round(lg["base_cote"] * 0.72, 2)), step=0.05, key=f"mcm_dnb_in_{i}")
                if dc2.button("OK", key=f"mcm_dnb_ok_{i}", type="primary", use_container_width=True):
                    eq_n = lg["eq1"] if lg["p_code"] == "1" else lg["eq2"]
                    lg["dnb"], lg["cote"], lg["lbl"] = True, round(float(c_dnb_new), 2), f"{lg['p_code']} DNB ({eq_n})"
                    st.session_state.pop("mcm_dnb_edit", None); st.session_state.pop("mcm_cmp", None); st.rerun()

        c_tot = round(c_tot, 2)
        def_m = min(max(0.50, round(cap * 0.02, 2)), max(0.50, float(cap)))
        m_val = st.number_input("Mise du combiné (€)", 0.50, max(1.0, float(cap)), def_m, step=0.50, key="mcm_mise")
        st.info(f"📊 Cote totale : **{c_tot:.2f}** • Gain potentiel : **{round(m_val * c_tot, 2):.2f} €**")

        if st.button("🤖 Comparer mon ticket avec l'IA Leader", use_container_width=True):
            with st.spinner("Analyse comparative IA en cours..."):
                rows, p_glob = [], 1.0
                for lg in legs:
                    fd_t = _CODE_TO_FD.get(lg["code"])
                    res_ai = _best_ai_pick(db, fd_t, lg) if fd_t else None
                    if res_ai:
                        p_glob *= (res_ai["p_u"] / 100.0)
                        tag = f"{lg['p_code']} DNB" if lg.get("dnb") else lg["p_code"]
                        rows.append({"Match": lg["match"], "Toi 👤": f"{tag} @{lg['cote']:.2f}", "IA 🤖": f"{res_ai['fav']} ({res_ai['mot']})", "Juste IA": f"{res_ai['juste']:.2f}", "Verdict": f"{res_ai['avis']} ({res_ai['edge']:+.0f}%)"})
                st.session_state["mcm_cmp"] = {"rows": rows, "p_glob": round(p_glob * 100.0, 1), "c_tot": c_tot}

        cmp_data = st.session_state.get("mcm_cmp")
        if cmp_data and cmp_data.get("rows"):
            st.dataframe(pd.DataFrame(cmp_data["rows"]), use_container_width=True, hide_index=True)
            pg = cmp_data["p_glob"]
            edge_g = round(((c_tot * (pg / 100.0)) - 1.0) * 100.0, 1)
            if edge_g >= 5.0:
                st.success(f"💎 **Consensus IA positif :** probabilité combinée estimée à **{pg:.1f}%** (Edge global **{edge_g:+.1f}%**).")
            else:
                st.warning(f"⚖️ **Avis IA prudent :** probabilité combinée estimée à **{pg:.1f}%** (Edge global **{edge_g:+.1f}%** vs cote **{c_tot:.2f}**).")

        b1, b2, b3 = st.columns(3)
        if b1.button("🗑️ Vider", key="mcm_clr", use_container_width=True):
            st.session_state["man_combo_legs"] = []; st.session_state.pop("mcm_cmp", None); st.session_state.pop("mcm_dnb_edit", None); st.rerun()
        if len(legs) >= 2 and b2.button("📝 Brouillon", key="mcm_br", use_container_width=True):
            codes = {x["code"] for x in legs}
            u.setdefault("paris", []).append({
                "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "Code": next(iter(codes)) if len(codes) == 1 else "MULTI",
                "Moteur": "👤 Humain",
                "Match": " + ".join(x["match"] for x in legs),
                "Pronostic": " | ".join(x["lbl"] for x in legs),
                "Cote": c_tot,
                "Cote_init": c_tot,
                "Mise (€)": round(float(m_val), 2),
                "Statut": "📝 Brouillon"
            })
            db[user] = u; save_db(db); st.session_state["man_combo_legs"] = []; st.session_state.pop("mcm_cmp", None); st.session_state.pop("mcm_dnb_edit", None)
            st.session_state["flash_msg"] = f"📝 Ticket Combiné Manuel en brouillon (Cote {c_tot:.2f}) !"
            st.rerun()
        if len(legs) >= 2 and b3.button(f"📥 ({m_val:.2f} €)", key="mcm_save", type="primary", use_container_width=True):
            codes = {x["code"] for x in legs}
            u.setdefault("paris", []).append({
                "Date": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "Code": next(iter(codes)) if len(codes) == 1 else "MULTI",
                "Moteur": "👤 Humain",
                "Match": " + ".join(x["match"] for x in legs),
    

import streamlit as st
from datetime import datetime
from database import load_db, save_db
from bk_view import render_bk_table

def _get_uid(db):
    if isinstance(db, dict):
        v_users = {k.lower(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")] + list(st.session_state.values()):
            if isinstance(v, str) and v.strip().lower() in v_users:
                return v_users[v.strip().lower()]
    return st.session_state.get("user_id", "")

def count_recent_losses(paris: list) -> int:
    streak = 0
    for p in reversed(paris or []):
        if not isinstance(p, dict): continue
        st_p = str(p.get("Statut", ""))
        if "❌" in st_p or "Perdu" in st_p: streak += 1
        elif "✅" in st_p or "Gagné" in st_p: break
    return streak

def render_bankroll(user_data, db, capital_actuel):
    st.subheader("💰 Gestion de Bankroll")
    fresh_db = load_db() or db
    uid = _get_uid(fresh_db)
    u_fresh = fresh_db.get(uid, user_data) if uid else user_data
    cap_depart = float(u_fresh.get("capital_depart") or 20.0)
    paris = u_fresh.get("paris") if isinstance(u_fresh.get("paris"), list) else []

    gains_potentiels = mises_en_cours = 0.0
    for p in paris:
        st_p = str(p.get("Statut", ""))
        if "⏳" in st_p or "cours" in st_p:
            mise, cote = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0), float(p.get("Cote", 1.0) or 1.0)
            mises_en_cours += mise; gains_potentiels += mise * cote

    st.metric("💰 Montant de la Bankroll", f"{capital_actuel:.2f} €", delta=f"{round(capital_actuel - cap_depart, 2):+.2f} € vs départ ({cap_depart:.2f} €)")
    c1, c2 = st.columns(2)
    c1.metric("📈 Si gain(s)", f"{round(capital_actuel + gains_potentiels, 2):.2f} €", delta=f"+{gains_potentiels:.2f} €" if mises_en_cours > 0 else "Aucun pari en cours")
    c2.metric("📉 Si perte(s)", f"{round(capital_actuel, 2):.2f} €", delta=f"-{mises_en_cours:.2f} € engagés" if mises_en_cours > 0 else "0.00 € en jeu", delta_color="inverse" if mises_en_cours > 0 else "off")

    pertes_suite = count_recent_losses(paris)
    dd_default = bool(st.session_state.get("anti_drawdown", u_fresh.get("anti_drawdown", False)))
    dd_on = st.toggle("🛡️ Bouclier Anti-Drawdown (mise ÷ 2 après 3 pertes d'affilée)", value=dd_default, key="tgl_anti_dd")
    if dd_on != dd_default:
        st.session_state["anti_drawdown"] = dd_on; u_fresh["anti_drawdown"] = dd_on
        if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
    dd_m = 0.5 if (dd_on and pertes_suite >= 3) else 1.0
    st.session_state["dd_factor"] = dd_m
    if dd_on:
        st.warning(f"🛡️ **Bouclier actif ({pertes_suite} pertes)** : mises réduites de **50 %**.") if pertes_suite >= 3 else st.caption(f"🛡️ Bouclier armé • Série : **{pertes_suite} / 3** perte(s).")

    r_cur = float(st.session_state.get("risque_max", u_fresh.get("risque_max") or 5.0))
    st.caption(f"🎯 Profil de risque Kelly : **{r_cur:.1f} %** *(Prudent 2% • Équilibré 5% • Offensif 8%)*")
    rc1, rc2, rc3 = st.columns(3)
    for col_r, lbl_r, val_r in ((rc1, "🛡️ 2 %", 2.0), (rc2, "⚖️ 5 %", 5.0), (rc3, "🔥 8 %", 8.0)):
        if col_r.button(lbl_r, key=f"rk_p_{int(val_r)}", type="primary" if abs(r_cur - val_r) < 0.1 else "secondary", use_container_width=True):
            st.session_state["risque_max"] = val_r; u_fresh["risque_max"] = val_r
            if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
            st.rerun()

    with st.expander("⚙️ Modifier la Bankroll ou le Risque précis", expanded=False):
        nouveau_solde = st.number_input("Nouveau solde de Bankroll (€)", 1.0, 100000.0, float(capital_actuel), step=5.0, key="in_bk_act")
        r_custom = st.number_input("Risque max personnalisé (%)", 1.0, 10.0, r_cur, step=0.5, key="in_bk_rsk")
        if st.button("💾 Enregistrer ces paramètres", type="primary", use_container_width=True):
            u_fresh["capital_depart"] = max(0.0, round(cap_depart + (float(nouveau_solde) - float(capital_actuel)), 2))
            u_fresh["risque_max"] = float(r_custom); st.session_state["risque_max"] = float(r_custom)
            if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
            st.session_state["flash_msg"] = f"💾 Paramètres enregistrés ({float(nouveau_solde):.2f} € • Risque {float(r_custom):.1f} %)"; st.rerun()

    brouillons = [(i, p) for i, p in enumerate(paris) if "📝" in str(p.get("Statut", "")) or "Brouillon" in str(p.get("Statut", ""))]
    if brouillons:
        with st.expander(f"📝 Paris en brouillon & Créateur de Combiné ({len(brouillons)})", expanded=True):
            sel_cb = []
            for idx_b, pb in brouillons:
                m_b, pr_b = pb.get("Match", "Match"), pb.get("Pronostic") or ""
                c_init, ms_b = float(pb.get("Cote_init", pb.get("Cote", 1.0)) or 1.0), float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
                c_cur = float(pb.get("Cote", c_init) or c_init)
                is_h_item = "Humain" in str(pb.get("Moteur", ""))
                has_val = is_h_item or ms_b > 0.0
                chk_c, txt_c = st.columns((0.5, 4.5))
                if len(brouillons) >= 2 and chk_c.checkbox("", key=f"cb_chk_{idx_b}", label_visibility="collapsed"):
                    sel_cb.append((idx_b, pb, c_cur, has_val))
                txt_c.markdown(f"**{m_b}** • `{pr_b}` *(Mise : {ms_b:.2f} € • Cote : {c_init:.2f} → **{c_cur:.2f}** `{c_cur - c_init:+.2f}`)*")
                bc1, bc2, bc3 = st.columns((1.6, 1.6, 0.8))
                if bc1.button("✏️ Rouvrir", key=f"br_ed_{idx_b}", use_container_width=True):
                    pts = m_b.split(" vs ", 1)
                    st.session_state["edit_draft"] = {"code": pb.get("Code", ""), "eq1": pts[0] if pts else "", "eq2": pts[1] if len(pts) > 1 else "", "c3": pb.get("Cotes3")}
                    st.session_state["active_tab"], st.query_params["tab"] = "⚽ Analyse", "analyse"; st.rerun()
                if has_val:
                    if bc2.button("▶️ Valider", key=f"br_go_{idx_b}", type="primary", use_container_width=True):
                        paris[idx_b]["Statut"], u_fresh["paris"] = "⏳ En cours", paris
                        if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
                        st.session_state["flash_msg"] = f"▶️ Brouillon validé : {m_b} @ {c_cur:.2f}"; st.rerun()
                else:
                    bc2.button("🔒 Sans Value", key=f"br_lk_{idx_b}", disabled=True, use_container_width=True)
                if bc3.button("🗑️", key=f"br_del_{idx_b}", use_container_width=True):
                    paris.pop(idx_b); u_fresh["paris"] = paris
                    if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
                    st.session_state["flash_msg"] = f"🗑️ Brouillon supprimé : {m_b}"; st.rerun()

            if len(sel_cb) >= 2:
                st.divider()
                c_tot = round(eval("*".join(str(x[2]) for x in sel_cb)), 2)
                no_val = [x[1].get("Match", "Match") for x in sel_cb if not x[3]]
                st.markdown(f"🎫 **Combiné ({len(sel_cb)} sélections)** • Cote totale : **{c_tot:.2f}**")
                if no_val:
                    st.warning(f"🛡️ **Validation combinée IA bloquée** : **{', '.join(no_val)}** n'a pas encore de **Value Bet favorable** (écart ≥ +8 % requis).\n\n👉 Clique sur **✏️ Rouvrir** pour actualiser les cotes si elles ont monté, ou saisis le pronostic en mode **👤 Humain**.")
                else:
                    k_cb = min(max(0.50, round(capital_actuel * (r_cur / 350.0) * dd_m, 2)), max(0.50, float(capital_actuel)))
                    m_cb = st.number_input("Mise Combiné (€)", 0.50, max(1.0, float(capital_actuel)), k_cb, step=0.50, key="bk_cb_mise")
                    if st.button(f"📥 Valider ce Combiné ({m_cb:.2f} € → Gain {round(m_cb * c_tot, 2):.2f} €)", key="bk_cb_go", type="primary", use_container_width=True):
                        is_h = all("Humain" in str(x[1].get("Moteur", "")) for x in sel_cb)
                        paris.append({"Date": datetime.now().strftime("%d/%m/%Y %H:%M"), "Code": sel_cb[0][1].get("Code", "CUP"), "Moteur": "👤 Humain" if is_h else "🎫 Combiné", "Match": " + ".join(x[1].get("Match", "") for x in sel_cb), "Pronostic": " | ".join(x[1].get("Pronostic", "") for x in sel_cb), "Cote": c_tot, "Mise (€)": round(float(m_cb), 2), "Statut": "⏳ En cours"})
                        for idx_del in sorted([x[0] for x in sel_cb], reverse=True): paris.pop(idx_del)
                        u_fresh["paris"] = paris
                        if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
                        st.session_state["flash_msg"] = f"✅ Ticket Combiné validé ({len(sel_cb)} matchs • Cote {c_tot:.2f}) !"; st.rerun()

    if paris: render_bk_table(fresh_db, uid, u_fresh, paris)
    else: st.info("Aucun pari enregistré pour le moment. Lance une analyse dans l'onglet ⚽ Analyse.")
    

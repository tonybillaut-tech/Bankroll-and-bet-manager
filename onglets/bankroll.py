import streamlit as st
import pandas as pd
from database import load_db, save_db
from moteur import CHAMPIONNATS

_CODE_TO_FLAG = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}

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

def _fmt_source(val) -> str:
    s = str(val or "").strip()
    if "Manuel" in s or "Humain" in s: return "👤 Humain"
    if not s or s in ("—", "-", "None", "nan"): return "🤖 IA"
    return s

def _net_gain(row) -> float:
    st_p = str(row.get("Statut", ""))
    m = float(row.get("Mise (€)", row.get("Mise", 0.0)) or 0.0)
    c = float(row.get("Cote", 1.0) or 1.0)
    if "✅" in st_p or "Gagné" in st_p: return round(m * (c - 1.0), 2)
    if "❌" in st_p or "Perdu" in st_p: return round(-m, 2)
    return 0.0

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
            mises_en_cours += mise
            gains_potentiels += mise * cote

    diff_depart = round(capital_actuel - cap_depart, 2)
    st.metric("💰 Montant de la Bankroll", f"{capital_actuel:.2f} €", delta=f"{diff_depart:+.2f} € vs départ ({cap_depart:.2f} €)")

    c1, c2 = st.columns(2)
    c1.metric("📈 Si gain(s)", f"{round(capital_actuel + gains_potentiels, 2):.2f} €", delta=f"+{gains_potentiels:.2f} €" if mises_en_cours > 0 else "Aucun pari en cours")
    c2.metric("📉 Si perte(s)", f"{round(capital_actuel, 2):.2f} €", delta=f"-{mises_en_cours:.2f} € engagés" if mises_en_cours > 0 else "0.00 € en jeu", delta_color="inverse" if mises_en_cours > 0 else "off")

    pertes_suite = count_recent_losses(paris)
    dd_default = bool(st.session_state.get("anti_drawdown", u_fresh.get("anti_drawdown", False)))
    dd_on = st.toggle("🛡️ Bouclier Anti-Drawdown (mise ÷ 2 après 3 pertes d'affilée)", value=dd_default, key="tgl_anti_dd")
    if dd_on != dd_default:
        st.session_state["anti_drawdown"] = dd_on; u_fresh["anti_drawdown"] = dd_on
        if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
    st.session_state["dd_factor"] = 0.5 if (dd_on and pertes_suite >= 3) else 1.0

    if dd_on:
        if pertes_suite >= 3: st.warning(f"🛡️ **Bouclier actif ({pertes_suite} pertes)** : mises réduites de **50 %**.")
        else: st.caption(f"🛡️ Bouclier armé • Série actuelle : **{pertes_suite} / 3** perte(s).")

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
        with st.expander(f"📝 Paris en brouillon / Suivi des cotes ({len(brouillons)})", expanded=True):
            for idx_b, pb in brouillons:
                m_b, pr_b = pb.get("Match", "Match"), pb.get("Pronostic") or ""
                c_init = float(pb.get("Cote_init", pb.get("Cote", 1.0)) or 1.0)
                c_cur = float(pb.get("Cote", c_init) or c_init)
                ms_b = float(pb.get("Mise (€)", pb.get("Mise", 0.0)) or 0.0)
                st.markdown(f"**{m_b}** • `{pr_b}` *(Mise : {ms_b:.2f} € • Cote : {c_init:.2f} → **{c_cur:.2f}** `{c_cur - c_init:+.2f}`)*")
                bc1, bc2, bc3 = st.columns((2, 2, 1))
                new_c = bc1.number_input("Cote", 1.01, 50.0, c_cur, step=0.05, key=f"br_c_{idx_b}", label_visibility="collapsed")
                if bc2.button("▶️ Valider", key=f"br_go_{idx_b}", type="primary", use_container_width=True):
                    paris[idx_b]["Cote"], paris[idx_b]["Statut"], u_fresh["paris"] = round(float(new_c), 2), "⏳ En cours", paris
                    if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
                    st.session_state["flash_msg"] = f"▶️ Brouillon validé : {m_b} @ {float(new_c):.2f}"; st.rerun()
                if bc3.button("🗑️", key=f"br_del_{idx_b}", use_container_width=True):
                    paris.pop(idx_b); u_fresh["paris"] = paris
                    if uid: fresh_db[uid] = u_fresh; save_db(fresh_db)
                    st.session_state["flash_msg"] = f"🗑️ Brouillon supprimé : {m_b}"; st.rerun()

    if paris:
        df_p = pd.DataFrame(paris)
        df_p["_ord"] = range(len(df_p))
        df_p["Gain (€)"] = df_p.apply(_net_gain, axis=1)
        if "Code" in df_p.columns:
            df_p["Ligue"] = df_p["Code"].map(_CODE_TO_FLAG).fillna(df_p["Code"])
            df_p = df_p.drop(columns=["Code"])
        if "Cote_init" in df_p.columns: df_p = df_p.drop(columns=["Cote_init"])
        raw_m = df_p["Moteur"] if "Moteur" in df_p.columns else (df_p["Algo"] if "Algo" in df_p.columns else pd.Series(["—"] * len(df_p)))
        df_p["Moteur"] = raw_m.map(_fmt_source)

        f_opts = ["📋 Tout", "🤖 IA", "👤 Humain"]
        if st.session_state.get("bk_src_flt") not in f_opts: st.session_state["bk_src_flt"] = "📋 Tout"
        fcols = st.columns(3)
        for fi, fl in enumerate(f_opts):
            if fcols[fi].button(fl, key=f"bkf_{fi}", type="primary" if st.session_state["bk_src_flt"] == fl else "secondary", use_container_width=True):
                st.session_state["bk_src_flt"] = fl; st.rerun()

        flt = st.session_state["bk_src_flt"]
        if flt == "🤖 IA": df_p = df_p[df_p["Moteur"] != "👤 Humain"]
        elif flt == "👤 Humain": df_p = df_p[df_p["Moteur"] == "👤 Humain"]

        sc1, sc2 = st.columns(2)
        tri = sc1.selectbox("🔽 Trier par", ["🕒 Plus récents", "🕰️ Plus anciens", "💰 Gains (élevés → faibles)", "📈 Cotes (élevées → faibles)", "📉 Cotes (faibles → élevées)", "💵 Mises (élevées → faibles)"], key="bk_sort")
        st_flt = sc2.selectbox("🎯 Statut", ["Tous", "⏳ En cours", "✅ Gagnés", "❌ Perdus", "📝 Brouillons"], key="bk_st_flt")

        if st_flt == "⏳ En cours": df_p = df_p[df_p["Statut"].astype(str).str.contains("⏳|cours")]
        elif st_flt == "✅ Gagnés": df_p = df_p[df_p["Statut"].astype(str).str.contains("✅|Gagné")]
        elif st_flt == "❌ Perdus": df_p = df_p[df_p["Statut"].astype(str).str.contains("❌|Perdu")]
        elif st_flt == "📝 Brouillons": df_p = df_p[df_p["Statut"].astype(str).str.contains("📝|Brouillon")]

        df_p["_c_num"] = pd.to_numeric(df_p.get("Cote", 1.0), errors="coerce").fillna(1.0)
        df_p["_m_num"] = pd.to_numeric(df_p.get("Mise (€)", df_p.get("Mise", 0.0)), errors="coerce").fillna(0.0)
        if tri == "🕒 Plus récents": df_p = df_p.sort_values("_ord", ascending=False)
        elif tri == "🕰️ Plus anciens": df_p = df_p.sort_values("_ord", ascending=True)
        elif tri == "💰 Gains (élevés → faibles)": df_p = df_p.sort_values("Gain (€)", ascending=False)
        elif tri == "📈 Cotes (élevées → faibles)": df_p = df_p.sort_values("_c_num", ascending=False)
        elif tri == "📉 Cotes (faibles → élevées)": df_p = df_p.sort_values("_c_num", ascending=True)
        elif tri == "💵 Mises (élevées → faibles)": df_p = df_p.sort_values("_m_num", ascending=False)

        df_p = df_p.drop(columns=["_ord", "_c_num", "_m_num"], errors="ignore")
        ordre = [c for c in ("Statut", "Ligue", "Match", "Pronostic", "Cote", "Mise (€)", "Gain (€)", "Moteur", "Date") if c in df_p.columns]
        autres = [c for c in df_p.columns if c not in ordre and c != "Algo"]
        df_show = df_p[ordre + autres].reset_index(drop=True)
        st.dataframe(df_show, key=f"df_bk_{flt}_{tri}_{st_flt}", use_container_width=True, hide_index=True)


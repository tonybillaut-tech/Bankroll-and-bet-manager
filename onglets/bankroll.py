import streamlit as st
from database import load_db, save_db
from bk_view import render_bk_table
from i18n import get_lang
from moteur import get_cap

def _get_uid(db):
    if isinstance(db, dict):
        v_users = {k.lower().strip(): k for k in db if k != "_v4_meta"}
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login", "current_user")] + list(st.session_state.values()):
            if isinstance(v, str):
                s = v.strip().lower()
                if s in v_users:
                    return v_users[s]
                if f"user_{s}" in v_users:
                    return v_users[f"user_{s}"]
                if s.startswith("user_") and s[5:] in v_users:
                    return v_users[s[5:]]
    return str(st.session_state.get("user_id") or st.session_state.get("user") or "").strip()

def count_recent_losses(paris: list) -> int:
    streak = 0
    for p in reversed(paris or []):
        if not isinstance(p, dict):
            continue
        st_p = str(p.get("Statut", ""))
        if "❌" in st_p or "Perdu" in st_p:
            streak += 1
        elif "✅" in st_p or "Gagné" in st_p:
            break
    return streak

def render_clv_summary(paris: list, fr: bool = True, min_bets: int = 20):
    clvs = []
    for p in paris:
        if not isinstance(p, dict):
            continue
        raw_clv = p.get("clv_percent")
        if raw_clv not in (None, ""):
            try:
                clvs.append(float(raw_clv))
                continue
            except (TypeError, ValueError):
                pass
        c_prise = float(p.get("Cote_init") or p.get("Cote") or 0.0)
        c_clot = float(p.get("Cote_close") or p.get("Cote_cloture") or p.get("CLV_close") or 0.0)
        if c_prise > 1.0 and c_clot > 1.0:
            clvs.append(((c_prise / c_clot) - 1.0) * 100.0)

    n = len(clvs)
    if n == 0:
        return

    beaten = sum(1 for x in clvs if x > 0)
    if n < min_bets:
        st.caption(
            f"📉 Cote de clôture battue : **{beaten}/{n}** (bilan complet dès {min_bets} paris)"
            if fr
            else f"📉 Closing odds beaten: **{beaten}/{n}** (full view at {min_bets} bets)"
        )
        return

    avg_clv = sum(clvs) / n
    with st.expander(
        f"📉 {'Bilan marché' if fr else 'Market check'} • {beaten}/{n}",
        expanded=False,
    ):
        st.metric(
            "Écart moyen à la clôture" if fr else "Avg closing edge",
            f"{avg_clv:+.1f} %",
        )
        st.caption(
            "Mesure si la cote a baissé après ta prise. Utile sur la durée, pas sur un match."
            if fr
            else "Tracks whether odds dropped after your entry. Useful over volume, not one match."
        )

def render_bankroll(user_data, db, capital_actuel):
    fr = (get_lang() == "fr")
    st.subheader("💰 Gestion du Capital" if fr else "💰 Bankroll Management")
    if st.session_state.get("flash_msg"):
        st.success(st.session_state.pop("flash_msg"))

    fresh_db = load_db() or db or {}
    uid = _get_uid(fresh_db)
    u_fresh = fresh_db.get(uid, user_data) if (uid and isinstance(fresh_db.get(uid), dict)) else (user_data if isinstance(user_data, dict) else {})
    cap_depart = float(u_fresh.get("capital_depart") or 20.0)
    paris = u_fresh.get("paris") if isinstance(u_fresh.get("paris"), list) else []
    cap_live = get_cap(u_fresh) if isinstance(u_fresh, dict) else float(capital_actuel)

    gains_potentiels = mises_en_cours = 0.0
    for p in paris:
        st_p = str(p.get("Statut", ""))
        if "⏳" in st_p or "cours" in st_p:
            mise, cote = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0), float(p.get("Cote", 1.0) or 1.0)
            mises_en_cours += mise
            gains_potentiels += mise * cote

    st.metric(
        "💰 Montant du Capital" if fr else "💰 Current Bankroll",
        f"{cap_live:.2f} €",
        delta=f"{round(cap_live - cap_depart, 2):+.2f} € {'vs départ' if fr else 'vs start'} ({cap_depart:.2f} €)",
    )
    c1, c2 = st.columns(2)
    c1.metric(
        "📈 Si gain(s)" if fr else "📈 If won",
        f"{round(cap_live + gains_potentiels, 2):.2f} €",
        delta=f"+{gains_potentiels:.2f} €" if mises_en_cours > 0 else ("Aucun pari en cours" if fr else "No pending bets"),
    )
    c2.metric(
        "📉 Si perte(s)" if fr else "📉 If lost",
        f"{round(cap_live, 2):.2f} €",
        delta=f"-{mises_en_cours:.2f} € {'engagés' if fr else 'at risk'}" if mises_en_cours > 0 else ("0.00 € en jeu" if fr else "0.00 € at risk"),
        delta_color="inverse" if mises_en_cours > 0 else "off",
    )

    pertes_suite = count_recent_losses(paris)
    dd_default = bool(st.session_state.get("anti_drawdown", u_fresh.get("anti_drawdown", False)))
    dd_on = st.toggle(
        "🛡️ Bouclier Anti-Série Noire (mise ÷ 2 après 3 pertes d'affilée)" if fr else "🛡️ Anti-Drawdown Shield (stake ÷ 2 after 3 consecutive losses)",
        value=dd_default,
        key="tgl_anti_dd",
    )
    if dd_on != dd_default:
        st.session_state["anti_drawdown"] = dd_on
        u_fresh["anti_drawdown"] = dd_on
        if uid:
            fresh_db[uid] = u_fresh
            save_db(fresh_db)
    st.session_state["dd_factor"] = 0.5 if (dd_on and pertes_suite >= 3) else 1.0
    if dd_on:
        if pertes_suite >= 3:
            st.warning(f"🛡️ **Bouclier actif ({pertes_suite} pertes)** : mises réduites de **50 %**." if fr else f"🛡️ **Shield active ({pertes_suite} losses)**: stakes reduced by **50%**.")
        else:
            st.caption(f"🛡️ Bouclier armé • Série : **{pertes_suite} / 3** perte(s)." if fr else f"🛡️ Shield armed • Streak: **{pertes_suite} / 3** loss(es).")

    r_cur = float(st.session_state.get("risque_max", u_fresh.get("risque_max") or 5.0))
    st.caption(
        f"🎯 Profil de risque : **{r_cur:.1f} %** *(Prudent 2 % • Équilibré 5 % • Offensif 8 %)*"
        if fr else
        f"🎯 Kelly risk profile: **{r_cur:.1f}%** *(Conservative 2% • Balanced 5% • Aggressive 8%)*"
    )
    rc1, rc2, rc3 = st.columns(3)
    for col_r, lbl_r, val_r in ((rc1, "🛡️ 2 %", 2.0), (rc2, "⚖️ 5 %", 5.0), (rc3, "🔥 8 %", 8.0)):
        if col_r.button(lbl_r, key=f"rk_p_{int(val_r)}", type="primary" if abs(r_cur - val_r) < 0.1 else "secondary", use_container_width=True):
            st.session_state["risque_max"] = val_r
            u_fresh["risque_max"] = val_r
            if uid:
                fresh_db[uid] = u_fresh
                save_db(fresh_db)
            st.rerun()

    with st.expander("⚙️ Modifier le Capital ou le Risque précis" if fr else "⚙️ Edit Bankroll or Exact Risk", expanded=False):
        nouveau_depart = st.number_input("Capital de départ (€)" if fr else "Starting Bankroll (€)", 0.50, 100000.0, round(float(cap_depart), 2), step=0.01, key="in_bk_dep")
        nouveau_solde = st.number_input("Solde actuel du Capital (€)" if fr else "Current Bankroll balance (€)", 0.50, 100000.0, round(float(cap_live), 2), step=0.01, key="in_bk_act")
        r_custom = st.number_input("Risque max personnalisé (%)" if fr else "Custom max risk (%)", 1.0, 10.0, round(float(r_cur), 1), step=0.5, key="in_bk_rsk")
        if st.button("💾 Enregistrer ces paramètres" if fr else "💾 Save settings", type="primary", use_container_width=True, key="btn_save_bk_params"):
            if not uid:
                st.error("⚠️ Utilisateur non identifié : impossible de sauvegarder." if fr else "⚠️ User not identified: cannot save.")
            else:
                dep_val = round(float(nouveau_depart), 2)
                solde_val = round(float(nouveau_solde), 2)
                net_paris = round(cap_live - cap_depart, 2)
                if abs(dep_val - round(cap_depart, 2)) >= 0.01:
                    new_cap_dep = dep_val
                    final_solde = round(max(0.0, dep_val + net_paris), 2)
                else:
                    new_cap_dep = max(0.0, round(solde_val - net_paris, 2))
                    final_solde = solde_val
                u_fresh["capital_depart"] = new_cap_dep
                u_fresh["capital"] = final_solde
                u_fresh["bankroll"] = final_solde
                u_fresh["risque_max"] = float(r_custom)
                st.session_state["risque_max"] = float(r_custom)
                st.session_state.pop("in_bk_dep", None)
                st.session_state.pop("in_bk_act", None)
                fresh_db[uid] = u_fresh
                save_db(fresh_db)
                st.session_state["flash_msg"] = (
                    f"💾 Paramètres enregistrés (Départ {new_cap_dep:.2f} € • Actuel {final_solde:.2f} € • Risque {float(r_custom):.1f} %)"
                    if fr else
                    f"💾 Settings saved (Start {new_cap_dep:.2f} € • Current {final_solde:.2f} € • Risk {float(r_custom):.1f}%)"
                )
                st.rerun()

    if paris:
        render_clv_summary(paris, fr)
        render_bk_table(fresh_db, uid, u_fresh, paris)
    else:
        st.info(
            "Aucun pari enregistré pour le moment. Lance une analyse dans l'onglet ⚽ Analyse."
            if fr else
            "No bets recorded yet. Run an analysis in the ⚽ Analysis tab."
        )

def selftest(db: dict, user: str, fr: bool):
    uid = _get_uid(db) or user
    u = db.get(uid, {}) if isinstance(db, dict) else {}
    cap_dep = float(u.get("capital_depart") or 20.0)
    r_cur = float(u.get("risque_max") or 5.0)
    new_dep = max(0.0, round(cap_dep - 0.01, 2))
    ok = bool(uid) and (new_dep >= 0.0) and (1.0 <= r_cur <= 10.0)
    return ("💰 SelfTest Capital" if fr else "💰 Bankroll SelfTest", ok, f"UID: {uid or 'KO'} • Risque {r_cur:.1f}% OK")

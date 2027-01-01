import urllib.parse
import pandas as pd
import streamlit as st
from database import HTTP_SESS, SUPABASE_URL, _sb_headers, load_db, save_db
from quotas import get_daily_quota_status, sync_tier_in_essai
from onboarding_modal import ONBOARDING_VERSION

def _admin_set_tier(target_u: str, new_tier: str):
    fresh_db = load_db() or {}
    u_t = dict(fresh_db.get(target_u) or {"capital_depart": 20.0, "paris": []})
    u_t["is_pro"] = (new_tier != "Gratuit")
    u_t["vip_tier"] = new_tier
    sync_tier_in_essai(u_t)
    ok = save_db({target_u: u_t})
    if isinstance(st.session_state.get("db"), dict):
        st.session_state["db"][target_u] = u_t
    try:
        st.cache_data.clear()
    except Exception:
        pass
    if ok:
        st.session_state["vip_admin_msg"] = ("ok", f"✅ {target_u} → VIP {new_tier} !" if new_tier != "Gratuit" else f"✅ {target_u} → Gratuit (2/j) !")
    else:
        st.session_state["vip_admin_msg"] = ("err", f"⚠️ Échec Supabase : {st.session_state.get('last_db_err', '')}")

def _admin_reset_onboarding(target_u: str):
    fresh_db = load_db() or {}
    u_t = dict(fresh_db.get(target_u) or {"capital_depart": 20.0, "paris": []})
    u_t["onboarding_version"] = None
    u_t["onboarding_completed_at"] = None
    ok = save_db({target_u: u_t})
    if isinstance(st.session_state.get("db"), dict):
        st.session_state["db"][target_u] = u_t
    try:
        st.cache_data.clear()
    except Exception:
        pass
    if ok:
        st.session_state["vip_admin_msg"] = ("ok", f"🔄 Onboarding réinitialisé pour {target_u} !")
    else:
        st.session_state["vip_admin_msg"] = ("err", f"⚠️ Échec Supabase : {st.session_state.get('last_db_err', '')}")

def _admin_delete_user(target_u: str):
    try:
        q_uid = urllib.parse.quote(str(target_u), safe="")
        r = HTTP_SESS.delete(
            f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq.{q_uid}",
            headers=_sb_headers(),
            timeout=8,
        )
        if isinstance(st.session_state.get("db"), dict):
            st.session_state["db"].pop(target_u, None)
        try:
            st.cache_data.clear()
        except Exception:
            pass
        if 200 <= r.status_code < 300:
            st.session_state["vip_admin_msg"] = ("ok", f"🗑️ Compte supprimé : {target_u}")
        else:
            st.session_state["vip_admin_msg"] = ("err", f"⚠️ Échec suppression HTTP {r.status_code}")
    except Exception as e:
        st.session_state["vip_admin_msg"] = ("err", f"⚠️ Erreur suppression : {e}")

def render_vip_admin(db: dict, fr: bool):
    st.divider()
    with st.expander("🛡️ Administration des accès VIP (Admin)" if fr else "🛡️ VIP Access Management (Admin)", expanded=True):
        adm_msg = st.session_state.pop("vip_admin_msg", None)
        if isinstance(adm_msg, tuple):
            (st.success if adm_msg[0] == "ok" else st.error)(adm_msg[1])

        users_list = sorted([
            k for k in db.keys()
            if not str(k).startswith("_") and isinstance(db.get(k), dict)
        ])
        if users_list:
            rows_u = []
            for k in users_list:
                uk_data = db.get(k, {})
                t_u, u_used, u_lim, _ = get_daily_quota_status(uk_data)
                src_lbl = "🤖 Android (GP)" if uk_data.get("is_android") else "🌐 Web"
                onb_ok = "✅" if uk_data.get("onboarding_version") == ONBOARDING_VERSION else "⏳"
                rows_u.append({
                    "Utilisateur": k,
                    "App": src_lbl,
                    "Guide": onb_ok,
                    "Statut": "🌌 VIP Oracle+" if t_u == "Oracle+" else ("👑 VIP Pro" if t_u == "Pro" else "🆓 Gratuit"),
                    "Quota jour": f"{u_used}/∞" if u_lim >= 999999 else f"{u_used}/{u_lim}",
                    "Paris": len(uk_data.get("paris") or []),
                })
            st.dataframe(pd.DataFrame(rows_u), use_container_width=True, hide_index=True)

        target_u = st.radio("Sélectionner un compte" if fr else "Select account", users_list, key="adm_vip_sel") if users_list else ""
        if target_u:
            u_t = dict(db.get(target_u, {"capital_depart": 20.0, "paris": []}))
            t_cur, _, _, _ = get_daily_quota_status(u_t)
            src_cur = "🤖 Android (Google Play)" if u_t.get("is_android") else "🌐 Web"
            onb_cur = "✅ Validé" if u_t.get("onboarding_version") == ONBOARDING_VERSION else "⏳ En attente"
            st.caption(f"Compte : **`{target_u}`** • Origine : **{src_cur}** • Guide : **{onb_cur}** • Statut : **{t_cur}**")
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.button("👑 VIP Pro", key="adm_set_pro", use_container_width=True, on_click=_admin_set_tier, args=(target_u, "Pro"))
            c2.button("🌌 Oracle+", key="adm_set_ora", use_container_width=True, on_click=_admin_set_tier, args=(target_u, "Oracle+"))
            c3.button("🔓 Gratuit", key="adm_set_free", use_container_width=True, on_click=_admin_set_tier, args=(target_u, "Gratuit"))
            c4.button("🔄 Reset Guide", key="adm_rst_onb", use_container_width=True, on_click=_admin_reset_onboarding, args=(target_u,))
            if target_u.lower() != "frexitony":
                c5.button("🗑️ Suppr.", key="adm_del_usr", use_container_width=True, on_click=_admin_delete_user, args=(target_u,))

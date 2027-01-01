import hashlib, hmac, re
import streamlit as st
from database import hash_pin, save_db
from quotas import get_daily_quota_status
from i18n import t
from ui_legal import apply_theme, render_footer
from onboarding_modal import render_onboarding_modal

_VALID_USER_RE = re.compile(r"^[a-zA-Z0-9_-]{3,24}$")

def make_token(u: str, ph: str) -> str:
    sec = st.secrets.get("SUPABASE_KEY", "smartstake_secret_2026").encode("utf-8")
    return hmac.new(sec, f"{u.lower()}:{ph}".encode("utf-8"), hashlib.sha256).hexdigest()

def play_confirm_sound(kind: str = "ok"):
    if st.session_state.get("sound_on", True):
        st.session_state["_play_sound"] = kind

def _find_user(db: dict, username: str):
    if not isinstance(db, dict) or not username:
        return None
    target = username.lower()
    return next((k for k in db if not str(k).startswith("_") and str(k).lower() == target), None)

def render_auth(db: dict, lang: str) -> str:
    fr = (lang == "fr")
    st.session_state.setdefault("user", "")
    if not st.session_state["user"]:
        su, st_k = st.query_params.get("u", ""), st.query_params.get("t", "")
        mu = _find_user(db, su)
        if mu and st_k and hmac.compare_digest(st_k, make_token(mu, str(db[mu].get("pin_hash", "")))):
            st.session_state["user"] = mu
    if not st.session_state["user"]:
        t1, t2 = st.tabs(["🔐 Connexion" if fr else "🔐 Sign In", "📝 Créer un compte" if fr else "📝 Create Account"])
        with t1:
            ui = st.text_input("Identifiant" if fr else "Username", key="login_u").strip()
            pi = st.text_input("Code PIN" if fr else "PIN Code", type="password", key="login_p").strip()
            stay = st.checkbox("🔒 Rester connecté" if fr else "🔒 Keep me signed in", value=True)
            if st.button("Se connecter" if fr else "Sign In", type="primary", use_container_width=True):
                mu = _find_user(db, ui)
                if mu and (not db[mu].get("pin_hash") or db[mu].get("pin_hash") == hash_pin(pi)):
                    st.session_state["user"] = mu
                    if stay:
                        st.query_params.update(u=mu, t=make_token(mu, str(db[mu].get("pin_hash", ""))))
                    st.rerun()
                else:
                    st.error("Identifiant ou PIN incorrect." if fr else "Invalid username or PIN.")
        with t2:
            nu = st.text_input("Identifiant (3-24 car., sans espaces)" if fr else "Username (3-24 chars, no spaces)", key="reg_u").strip()
            np_i = st.text_input("Code PIN (4-8 car.)" if fr else "PIN Code (4-8 chars)", type="password", key="reg_p").strip()
            cd = st.number_input("Capital (€)" if fr else "Starting Bankroll (€)", 5.0, 50000.0, 20.0, step=5.0)
            if st.button("Créer mon compte" if fr else "Create Account", type="primary", use_container_width=True):
                if not _VALID_USER_RE.match(nu):
                    st.warning("Identifiant invalide : utilise 3 à 24 caractères (lettres, chiffres, - ou _, sans espaces)." if fr else "Invalid username: use 3–24 characters (letters, digits, - or _, no spaces).")
                elif _find_user(db, nu):
                    st.warning("Cet identifiant est déjà pris." if fr else "This username is already taken.")
                elif len(np_i) < 4:
                    st.warning("Le code PIN doit contenir au moins 4 caractères." if fr else "PIN code must be at least 4 characters.")
                else:
                    ph = hash_pin(np_i)
                    db[nu] = {"capital_depart": float(cd), "paris": [], "is_pro": False, "essai": 0, "pin_hash": ph}
                    save_db(db)
                    st.session_state["user"] = nu
                    st.query_params.update(u=nu, t=make_token(nu, ph))
                    st.rerun()
        render_footer()
        st.stop()

    curr_u = st.session_state["user"]
    st.session_state["user_id"] = curr_u

    if isinstance(db, dict) and curr_u in db and isinstance(db[curr_u], dict):
        is_android_qp = (
            (st.query_params.get("platform", "") == "android")
            or (str(st.query_params.get("android", "")) == "1")
        )
        if is_android_qp and not db[curr_u].get("is_android"):
            db[curr_u]["is_android"] = True
            save_db({curr_u: db[curr_u]})

        def _save_onboarding_fields(target_u: str, fields: dict):
            u_rec = dict(db.get(target_u) or {"capital_depart": 20.0, "paris": []})
            u_rec.update(fields)
            db[target_u] = u_rec
            save_db({target_u: u_rec})
            try:
                st.cache_data.clear()
            except Exception:
                pass

        tg_url = st.secrets.get("TELEGRAM_CHANNEL_URL", None)
        render_onboarding_modal(
            username=curr_u,
            user_data=db[curr_u],
            save_user_callback=_save_onboarding_fields,
            lang=lang,
            telegram_channel_url=tg_url,
        )

    return curr_u

def render_user_bar(user: str, ud: dict, cap: float, is_pro: bool, lang: str):
    tier, _, limit, rem = get_daily_quota_status(ud)
    if tier == "Oracle+":
        vip_badge = "🌌 `VIP ORACLE+`"
    elif tier == "Pro":
        vip_badge = f"👑 `VIP PRO ({rem}/{limit})`"
    else:
        vip_badge = f"🆓 `{rem}/{limit} /j`" if lang == "fr" else f"🆓 `{rem}/{limit} /d`"
    c1, c2, c3 = st.columns(3)
    c1.markdown(f"👤 **{user}** {vip_badge}")
    c2.markdown(f"{t('capital_label')} **{cap:.2f} €**")
    if c3.button(t("logout_btn"), use_container_width=True):
        st.session_state["user"] = st.session_state["user_id"] = ""
        for qp in ("u", "t", "tab"):
            st.query_params.pop(qp, None)
        st.rerun()

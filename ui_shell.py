import hashlib, hmac
import streamlit as st
from database import hash_pin, save_db
from i18n import get_lang, t
from ui_sound import inject_sound_script

_TH = {
    "analyse": ("radial-gradient(circle at 50% 0%,#0d3b29 0%,#091c16 42%,#0b0f14 100%)", "#10b981", "rgba(16,185,129,0.28)"),
    "panier": ("radial-gradient(circle at 50% 0%,#33240a 0%,#1a1307 45%,#0b0f14 100%)", "#f59e0b", "rgba(245,158,11,0.30)"),
    "backtest": ("radial-gradient(circle at 50% 0%,#13254c 0%,#0b1429 45%,#0b0f14 100%)", "#3b82f6", "rgba(59,130,246,0.30)"),
    "donnees": ("radial-gradient(circle at 50% 0%,#0e3342 0%,#091a24 45%,#0b0f14 100%)", "#06b6d4", "rgba(6,182,212,0.28)"),
    "bankroll": ("radial-gradient(circle at 50% 0%,#113038 0%,#0b1a20 45%,#0b0f14 100%)", "#14b8a6", "rgba(20,184,166,0.28)"),
    "stats": ("radial-gradient(circle at 50% 0%,#24194a 0%,#120e26 45%,#0b0f14 100%)", "#8b5cf6", "rgba(139,92,246,0.30)"),
    "vip": ("radial-gradient(circle at 50% 0%,#3d2b0b 0%,#1d1508 45%,#0b0f14 100%)", "#f59e0b", "rgba(245,158,11,0.35)"),
    "guide": ("radial-gradient(circle at 50% 0%,#1b283b 0%,#101722 45%,#0b0f14 100%)", "#60a5fa", "rgba(96,165,250,0.28)"),
}

_THEME_ALIASES = {
    "panier": "panier", "bank": "bankroll", "hist": "bankroll",
    "stat": "stats", "vip": "vip", "abo": "vip",
    "info": "guide", "guide": "guide", "charte": "guide",
}

def make_token(u: str, ph: str) -> str:
    sec = st.secrets.get("SUPABASE_KEY", "smartstake_secret_2026").encode("utf-8")
    return hmac.new(sec, f"{u.lower()}:{ph}".encode("utf-8"), hashlib.sha256).hexdigest()

def play_confirm_sound(kind: str = "ok"):
    if st.session_state.get("sound_on", True):
        st.session_state["_play_sound"] = kind

def _find_user(db: dict, username: str) -> str | None:
    if not isinstance(db, dict) or not username:
        return None
    target = username.lower()
    return next((k for k in db if k != "_v4_meta" and k.lower() == target), None)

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
            nu = st.text_input("Identifiant" if fr else "Username", key="reg_u").strip()
            np_i = st.text_input("Code PIN (4-8 car.)" if fr else "PIN Code (4-8 chars)", type="password", key="reg_p").strip()
            cd = st.number_input("Capital (€)" if fr else "Starting Bankroll (€)", 5.0, 50000.0, 20.0, step=5.0)
            if st.button("Créer mon compte" if fr else "Create Account", type="primary", use_container_width=True):
                if len(nu) < 3 or nu == "_v4_meta" or _find_user(db, nu) or len(np_i) < 4:
                    st.warning("Vérifie l'identifiant (≥3 car.) et le PIN (≥4 car.)." if fr else "Check username (≥3 chars) and PIN (≥4 chars).")
                else:
                    ph = hash_pin(np_i)
                    db[nu] = {"capital_depart": float(cd), "paris": [], "is_pro": False, "essai": 0, "pin_hash": ph}
                    save_db(db)
                    st.session_state["user"] = nu
                    st.query_params.update(u=nu, t=make_token(nu, ph))
                    st.rerun()

        render_footer()
        st.stop()

    st.session_state["user_id"] = st.session_state["user"]
    return st.session_state["user"]

def render_user_bar(user: str, ud: dict, cap: float, is_pro: bool, lang: str):
    ef = int(ud.get("essai") or 0)
    trial_lbl = f"🆓 `Essai ({ef}/10)`" if lang == "fr" else f"🆓 `Trial ({ef}/10)`"
    vip_badge = "🌌 `VIP ORACLE`" if ud.get("is_oracle") else ("👑 `VIP PRO`" if is_pro else trial_lbl)
    c1, c2, c3 = st.columns(3)
    c1.markdown(f"👤 **{user}** {vip_badge}")
    c2.markdown(f"{t('capital_label')} **{cap:.2f} €**")
    if c3.button(t("logout_btn"), use_container_width=True):
        st.session_state["user"] = st.session_state["user_id"] = ""
        for qp in ("u", "t", "tab"):
            st.query_params.pop(qp, None)
        st.rerun()

def apply_theme(mk: str):
    st.session_state.setdefault("sound_on", True)
    k = next((v for alias, v in _THEME_ALIASES.items() if alias in mk), mk)
    bg, acc, brd = _TH.get(k, _TH["analyse"])

    st.markdown(f"""<style>
[data-stale='true']{{display:none!important;}}
[data-testid="stAppViewContainer"],.main .block-container{{overflow-anchor:none!important;}}
.main .block-container{{min-height:120vh!important;padding-top:1.2rem;padding-bottom:2rem;}}
div[data-testid="stVerticalBlock"]{{gap:0.65rem;}}
:root,.stApp{{--primary-color:{acc}!important;}}
.stApp{{background:{bg}!important;background-attachment:fixed!important;color:#f1f5f9!important;}}
.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp p,.stApp label,.stApp li,.stApp span,.stApp strong{{color:#f1f5f9!important;}}
.stApp h1{{font-size:1.65rem!important;line-height:1.2!important;}}
.stApp h2{{font-size:1.35rem!important;line-height:1.25!important;}}
.stApp h3{{font-size:1.12rem!important;line-height:1.3!important;}}
.stApp small,.stApp [data-testid='stCaptionContainer'] p{{color:#cbd5e1!important;}}
div[data-testid='stVerticalBlockBorderWrapper'],div[data-testid='stMetric'],div[data-testid='stExpander'],div[data-testid='stExpander'] details,div[data-testid='stExpander'] summary,div[data-testid='stAlert']{{background:rgba(15,23,42,0.92)!important;color:#f1f5f9!important;border:1px solid {brd}!important;border-radius:12px!important;}}
div[data-testid='stMetric']{{backdrop-filter:blur(8px);padding:8px 6px!important;}}
div[data-testid='stMetricValue']{{font-size:1.15rem!important;color:#fff!important;}}
div[data-testid='stMetricLabel'] p{{font-size:0.74rem!important;color:#cbd5e1!important;white-space:normal!important;line-height:1.15!important;}}
div[data-testid='stMetricDelta']{{font-size:0.70rem!important;}}
div[data-testid='stMetricDelta'] > div{{white-space:nowrap!important;overflow:visible!important;text-overflow:clip!important;}}
button[kind='primary']{{background:linear-gradient(135deg,{acc},#0f172a 190%)!important;color:#fff!important;border:1px solid {brd}!important;}}
button[kind='secondary']{{background:rgba(30,41,59,0.92)!important;color:#f8fafc!important;border:1px solid {brd}!important;}}
span[data-baseweb='tag'],div[data-baseweb='tag']{{background-color:{acc}!important;color:#fff!important;border-radius:8px!important;}}
div[data-baseweb='select'] > div,div[data-baseweb='button-group']{{background:rgba(15,23,42,0.92)!important;border:1px solid {brd}!important;border-radius:10px!important;}}
div[data-baseweb='button-group'] button[aria-pressed='true'],div[data-baseweb='button-group'] button[aria-checked='true']{{background:linear-gradient(135deg,{acc},#0f172a 190%)!important;border-color:{acc}!important;color:#fff!important;}}
div[data-baseweb='checkbox'] input:checked + div{{background-color:{acc}!important;border-color:{acc}!important;}}
input,textarea{{background-color:#1e293b!important;color:#f8fafc!important;}}
div[data-testid='stHorizontalBlock']{{flex-wrap:nowrap!important;gap:0.35rem!important;}}
div[data-testid='stHorizontalBlock'] > div[data-testid='stColumn']{{min-width:0!important;flex:1 1 0!important;}}
div[data-testid='stHorizontalBlock'] button{{padding:0.45rem 0.25rem!important;font-size:0.84rem!important;border-radius:10px!important;}}
div[data-testid='stDataFrame'],div[data-testid='stDataFrame'] > div,div[data-testid='stElementContainer']:has([data-testid='stDataFrame']),div[data-testid='stFullScreenFrame']{{overflow:visible!important;}}
div[data-testid='stDataFrame'],div[data-testid='stFullScreenFrame']{{margin-top:26px!important;}}
div[data-testid='stFullScreenFrame'] [data-testid='stElementToolbar'],div[data-testid='stDataFrame'] [data-testid='stElementToolbar'],[data-testid='stElementToolbar']{{top:-2.4rem!important;inset-block-start:-2.4rem!important;right:0!important;inset-inline-end:0!important;left:auto!important;transform:none!important;z-index:9999!important;}}
</style><div style='height:24px'></div>""", unsafe_allow_html=True)

def render_footer():
    fr = (get_lang() == "fr")
    st.divider()
    s_on = st.session_state.get("sound_on", True)
    btn_sound = (
        ("🔊 Effets sonores : Activés (couper)" if s_on else "🔇 Effets sonores : Coupés (activer)")
        if fr else
        ("🔊 Sound effects: On (mute)" if s_on else "🔇 Sound effects: Muted (unmute)")
    )
    if st.button(btn_sound, key="btn_mute_ss", use_container_width=True):
        st.session_state["sound_on"] = not s_on
        st.rerun()

    if fr:
        

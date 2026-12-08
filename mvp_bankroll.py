import hmac, importlib, inspect, pkgutil
from database import hash_pin, load_db, save_db
from i18n import get_lang, render_lang_selector, t
from moteur import get_cap
from onglets.analyse import render_analyse
from onglets.backtest import render_backtest
from onglets.donnees import render_donnees
from onglets.panier import render_panier
import streamlit as st
from ui_shell import apply_theme, make_token, play_confirm_sound, render_footer

st.set_page_config(
    page_title="SmartStake — Value Bet & Bankroll AI",
    page_icon="⚽",
    layout="centered",
)
lang = get_lang()
is_android = st.query_params.get("platform", "") == "android"
st_tab = st.query_params.get("tab", "")
apply_theme(st_tab or "analyse")

st.markdown(
    """
    <style>
    [data-testid="stDataFrame"],
    [data-testid="stDataFrame"] > div,
    [data-testid="stElementContainer"]:has([data-testid="stDataFrame"]) {
        overflow: visible !important;
    }
    [data-testid="stDataFrame"] [data-testid="stElementToolbar"],
    [data-testid="stElementToolbar"] {
        top: -2.4rem !important;
        inset-block-start: -2.4rem !important;
        right: 0 !important;
        inset-inline-end: 0 !important;
        left: auto !important;
        transform: none !important;
        z-index: 9999 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
render_lang_selector()
st.title("⚽ SmartStake")
st.caption(t("subtitle"))

db = load_db()
if "user" not in st.session_state:
    st.session_state["user"] = ""
if not st.session_state["user"]:
    su, st_k = st.query_params.get("u", ""), st.query_params.get("t", "")
    if su and st_k and isinstance(db, dict):
        m = next(
            (k for k in db if k != "_v4_meta" and k.lower() == su.lower()), None
        )
        if m and hmac.compare_digest(
            st_k, make_token(m, str(db[m].get("pin_hash", "")))
        ):
            st.session_state["user"] = m

if not st.session_state["user"]:
    t1, t2 = st.tabs([
        "🔐 Connexion" if lang == "fr" else "🔐 Sign In",
        "📝 Créer un compte" if lang == "fr" else "📝 Create Account",
    ])
    with t1:
        ui = st.text_input(
            "Identifiant" if lang == "fr" else "Username", key="login_u"
        ).strip()
        pi = st.text_input(
            "Code PIN" if lang == "fr" else "PIN Code",
            type="password",
            key="login_p",
        ).strip()
        stay = st.checkbox(
            "🔒 Rester connecté" if lang == "fr" else "🔒 Keep me signed in",
            value=True,
        )
        if st.button(
            "Se connecter" if lang == "fr" else "Sign In",
            type="primary",
            use_container_width=True,
        ):
            mu = next(
                (k for k in db if k != "_v4_meta" and k.lower() == ui.lower()),
                None,
            )
            if mu and (
                not db[mu].get("pin_hash")
                or db[mu].get("pin_hash") == hash_pin(pi)
            ):
                st.session_state["user"] = mu
                if stay:
                    st.query_params["u"], st.query_params["t"] = (
                        mu,
                        make_token(mu, str(db[mu].get("pin_hash", ""))),
                    )
                st.rerun()
            else:
                st.error(
                    "Identifiant ou PIN incorrect."
                    if lang == "fr"
                    else "Invalid username or PIN."
                )
    with t2:
        nu = st.text_input(
            "Identifiant" if lang == "fr" else "Username", key="reg_u"
        ).strip()
        np_i = st.text_input(
            "Code PIN (4-8 car.)" if lang == "fr" else "PIN Code (4-8 chars)",
            type="password",
            key="reg_p",
        ).strip()
        cd = st.number_input(
            "Capital (€)" if lang == "fr" else "Starting Bankroll (€)",
            5.0,
            50000.0,
            20.0,
            step=5.0,
        )
        if st.button(
            "Créer mon compte" if lang == "fr" else "Create Account",
            type="primary",
            use_container_width=True,
        ):
            if (
                len(nu) < 3
                or nu == "_v4_meta"
                or any(k.lower() == nu.lower() for k in db)
                or len(np_i) < 4
            ):
                st.warning(
                    "Vérifie l'identifiant (≥3 car.) et le PIN (≥4 car.)."
                    if lang == "fr"
                    else "Check username (≥3 chars) and PIN (≥4 chars)."
                )
            else:
                ph = hash_pin(np_i)
                db[nu] = {
                    "capital_depart": float(cd),
                    "paris": [],
                    "is_pro": False,
                    "essai": 0,
                    "pin_hash": ph,
                }
                save_db(db)
                st.session_state["user"] = nu
                st.query_params["u"], st.query_params["t"] = nu, make_token(
                    nu, ph
                )
                st.rerun()
    render_footer()
    st.stop()

user = st.session_state["user"]
st.session_state["user_id"] = user
ud = db.get(
    user, {"capital_depart": 20.0, "paris": [], "is_pro": False, "essai": 0}
)
if is_android and st.query_params.get("gp_tier") in ("pro", "oracle"):
    gp_t = st.query_params["gp_tier"]
    ud.update(is_pro=True, vip_tier=gp_t, is_oracle=(gp_t == "oracle"))
    db[user] = ud
    save_db(db)
    del st.query_params["gp_tier"]
    st.session_state["active_tab"] = t("nav_vip")
    st.session_state["flash_msg"] = (
        f"✅ Abonnement **VIP {gp_t.upper()}** activé via Google Play !"
        if lang == "fr"
        else f"✅ **VIP {gp_t.upper()}** subscription activated via Google Play!"
    )

cap, is_pro, ef = (
    get_cap(ud),
    bool(ud.get("is_pro", False)),
    int(ud.get("essai") or 0),
)
trial_lbl = (
    f"🆓 `Essai ({ef}/10)`" if lang == "fr" else f"🆓 `Trial ({ef}/10)`"
)
vip_badge = (
    "🌌 `VIP ORACLE`"
    if ud.get("is_oracle")
    else ("👑 `VIP PRO`" if is_pro else trial_lbl)
)
c1, c2, c3 = st.columns(3)
c1.markdown(f"👤 **{user}** {vip_badge}")
c2.markdown(f"{t('capital_label')} **{cap:.2f} €**")
if c3.button(t("logout_btn"), use_container_width=True):
    st.session_state["user"] = st.session_state["user_id"] = ""
    for qp in ("u", "t", "tab"):
        if qp in st.query_params:
            del st.query_params[qp]
    st.rerun()

NAV_MAP = {
    "bank": "nav_bankroll",
    "hist": "nav_bankroll",
    "stat": "nav_stats",
    "vip": "nav_vip",
    "abo": "nav_vip",
    "info": "nav_guide",
    "guide": "nav_guide",
    "charte": "nav_charte",
}
SKIP_MODS = {
    "analyse",
    "backtest",
    "donnees",
    "bt_core",
    "panier",
    "panier_clean",
    "panier_actions",
}

extra = []
for _, mn, _ in pkgutil.iter_modules(["onglets"]):
    if mn not in SKIP_MODS:
        try:
            mod = importlib.import_module(f"onglets.{mn}")
            fn = next(
                (
                    v
                    for k, v in inspect.getmembers(mod, inspect.isfunction)
                    if k.startswith("render_")
                ),
                None,
            )
            if fn:
                k_nav = next((v for k, v in NAV_MAP.items() if k in mn), None)
                extra.append(
                    (t(k_nav) if k_nav else f"📌 {mn.capitalize()}", mn, fn)
                )
        except Exception:
            pass

nav = [
    (t("nav_analyse"), "analyse", None),
    (t("nav_panier"), "panier", render_panier),
    (t("nav_backtest"), "backtest", None),
    (t("nav_csv"), "donnees", None),
] + extra

ORDRE_ONGLETS = [
    t("nav_analyse"),
    t("nav_panier"),
    t("nav_bankroll"),
    t("nav_stats"),
    t("nav_backtest"),
    t("nav_csv"),
    t("nav_guide"),
    t("nav_charte"),
    t("nav_vip"),
]
nav.sort(
    key=lambda x: ORDRE_ONGLETS.index(x[0]) if x[0] in ORDRE_ONGLETS else 999
)

labels, mods = [x[0] for x in nav], [x[1] for x in nav]
if st.session_state.get("active_tab") not in labels:
    st.session_state["active_tab"] = (
        labels[mods.index(st_tab)] if st_tab in mods else labels[0]
    )
ci = labels.index(st.session_state["active_tab"])
_, cm, cfn = nav[ci]
if cm != (st_tab or "analyse"):
    apply_theme(cm)

for rs in range(0, len(labels), 3):
    cols = st.columns(3)
    for ic in range(min(3, len(labels) - rs)):
        lb = labels[rs + ic]
        if cols[ic].button(
            lb,
            key=f"nav_{rs+ic}",
            type="primary"
            if st.session_state["active_tab"] == lb
            else "secondary",
            use_container_width=True,
        ):
            st.session_state["active_tab"], st.query_params["tab"] = (
                lb,
                mods[rs + ic],
            )
            st.rerun()

st.divider()
if st.session_state.get("flash_msg"):
    fmsg = st.session_state.pop("flash_msg")
    st.success(fmsg)
    if str(fmsg).startswith(("✅", "▶️")):
        play_confirm_sound()

if cm == "analyse":
    render_analyse(user, db, cap, is_pro)
elif cm == "panier":
    render_panier()
elif cm == "backtest":
    render_backtest()
elif cm == "donnees":
    render_donnees()
elif cfn:
    np_ = len(inspect.signature(cfn).parameters)
    if np_ == 0:
        cfn()
    elif np_ == 2:
        cfn(db, user)
    elif np_ == 3:
        cfn(ud, db, cap)
    else:
        cfn(db, user, is_pro, is_android)

st.divider()
cp, cn = st.columns(2)
if ci > 0 and cp.button(
    f"◀ {labels[ci-1]}", key="nav_prev", use_container_width=True
):
    st.session_state["active_tab"], st.query_params["tab"] = (
        labels[ci - 1],
        mods[ci - 1],
    )
    st.rerun()
if ci < len(labels) - 1 and cn.button(
    f"{labels[ci+1]} ▶", key="nav_next", use_container_width=True
):
    st.session_state["active_tab"], st.query_params["tab"] = (
        labels[ci + 1],
                

import importlib, inspect, pkgutil
import streamlit as st
from database import load_db, save_db
from i18n import get_lang, render_lang_selector, t
from moteur import get_cap
from onglets.analyse import render_analyse
from onglets.backtest import render_backtest
from onglets.donnees import render_donnees
from onglets.panier import render_panier
from ui_shell import apply_theme, play_confirm_sound, render_auth, render_footer, render_user_bar

st.set_page_config(page_title="SmartStake — Value Bet & Bankroll AI", page_icon="⚽", layout="centered")
lang = get_lang()
is_android = st.query_params.get("platform", "") == "android"
st_tab = st.query_params.get("tab", "")

NAV_MAP = {"bank": "nav_bankroll", "hist": "nav_bankroll", "stat": "nav_stats", "vip": "nav_vip", "abo": "nav_vip", "info": "nav_guide", "guide": "nav_guide", "charte": "nav_charte"}
SKIP_MODS = {"analyse", "backtest", "donnees", "bt_core", "panier", "panier_clean", "panier_actions", "infos_fr", "infos_en"}
ORDRE_KEYS = ["nav_analyse", "nav_panier", "nav_bankroll", "nav_stats", "nav_backtest", "nav_csv", "nav_guide", "nav_charte", "nav_vip"]

@st.cache_resource
def _discover_extra_tabs():
    found = []
    for _, mn, _ in pkgutil.iter_modules(["onglets"]):
        if mn in SKIP_MODS:
            continue
        try:
            mod = importlib.import_module(f"onglets.{mn}")
            fn = next((v for k, v in inspect.getmembers(mod, inspect.isfunction) if k.startswith("render_")), None)
            if fn:
                k_nav = next((v for k, v in NAV_MAP.items() if k in mn), None)
                found.append((k_nav, mn, fn, len(inspect.signature(fn).parameters)))
        except Exception:
            pass
    return found

extra_raw = _discover_extra_tabs()
nav = [
    (t("nav_analyse"), "analyse", None, 4),
    (t("nav_panier"), "panier", render_panier, 0),
    (t("nav_backtest"), "backtest", None, 0),
    (t("nav_csv"), "donnees", None, 0),
]
for k_nav, mn, fn, n_params in extra_raw:
    nav.append((t(k_nav) if k_nav else f"📌 {mn.capitalize()}", mn, fn, n_params))

ordre_onglets = [t(k) for k in ORDRE_KEYS]
nav.sort(key=lambda x: ordre_onglets.index(x[0]) if x[0] in ordre_onglets else 999)

labels = [x[0] for x in nav]
mods = [x[1] for x in nav]

if st.session_state.get("active_tab") not in labels:
    st.session_state["active_tab"] = labels[mods.index(st_tab)] if st_tab in mods else labels[0]

ci = labels.index(st.session_state["active_tab"])
_, cm, cfn, np_ = nav[ci]

apply_theme(cm)
st.markdown("""
<style>
[data-testid="stAppViewContainer"], .main .block-container { overflow-anchor: none !important; }
div[data-testid="stVerticalBlock"] { gap: 0.65rem; }
</style>
<div style='height:28px'></div>
""", unsafe_allow_html=True)

def _go_tab(target_label: str, target_mod: str):
    st.session_state["active_tab"] = target_label
    st.query_params["tab"] = target_mod

render_lang_selector()
st.title("⚽ SmartStake")

db = load_db()
user = render_auth(db, lang)
ud = db.get(user, {"capital_depart": 20.0, "paris": [], "is_pro": False, "essai": 0})
if is_android and st.query_params.get("gp_tier") in ("pro", "oracle"):
    gp_t = st.query_params["gp_tier"]
    ud.update(is_pro=True, vip_tier=gp_t, is_oracle=(gp_t == "oracle"))
    db[user] = ud
    save_db(db)
    del st.query_params["gp_tier"]
    st.session_state["active_tab"] = t("nav_vip")
    st.session_state["flash_msg"] = f"✅ Abonnement **VIP {gp_t.upper()}** activé via Google Play !" if lang == "fr" else f"✅ **VIP {gp_t.upper()}** subscription activated via Google Play!"

cap, is_pro = get_cap(ud), bool(ud.get("is_pro", False))
render_user_bar(user, ud, cap, is_pro, lang)

for rs in range(0, len(labels), 3):
    cols = st.columns(3)
    for ic in range(min(3, len(labels) - rs)):
        idx = rs + ic
        lb = labels[idx]
        cols[ic].button(
            lb,
            key=f"nav_{idx}",
            type="primary" if ci == idx else "secondary",
            use_container_width=True,
            on_click=_go_tab,
            args=(lb, mods[idx]),
        )

st.divider()
if st.session_state.get("flash_msg"):
    fmsg = st.session_state.pop("flash_msg")
    st.success(fmsg)
    if str(fmsg).startswith(("✅", "▶️")):
        play_confirm_sound()

with st.container():
    if cm == "analyse":
        render_analyse(user, db, cap, is_pro)
    elif cm == "panier":
        render_panier()
    elif cm == "backtest":
        render_backtest()
    elif cm == "donnees":
        render_donnees()
    elif cfn:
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
if ci > 0:
    cp.button(
        f"◀ {labels[ci-1]}",
        key="nav_prev",
        use_container_width=True,
        on_click=_go_tab,
        args=(labels[ci - 1], mods[ci - 1]),
    )
if ci < len(labels) - 1:
    cn.button(
        f"{labels[ci+1]} ▶",
        key="nav_next",
        use_container_width=True,
        on_click=_go_tab,
        args=(labels[ci + 1], mods[ci + 1]),
    )

if str(user).lower() == "frexitony":
    from auto_check import render_autocheck_panel
    render_autocheck_panel(user)
render_footer()

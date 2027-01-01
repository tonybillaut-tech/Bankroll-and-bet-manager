import hashlib, hmac, importlib, inspect, json, pkgutil
import streamlit as st
import streamlit.components.v1 as components

if st.query_params.get("bg_poll") == "1":
    from algo_studio_bg import get_studio_job_snapshot
    st.markdown(f'<div id="ss-bg-json">{json.dumps(get_studio_job_snapshot())}</div>', unsafe_allow_html=True)
    st.stop()

from advisor_ui import render_advisor_banner
from database import load_db, save_db
from i18n import get_lang, render_lang_selector, t
from moteur import get_cap
from onglets.analyse import render_analyse
from onglets.backtest import render_backtest
from onglets.panier import render_panier
from onglets.studio import render_studio
from post_match_calibrator import bootstrap_calibration_from_db
from state_sync import restore_user_workspace, sync_url_params
from ui_shell import apply_theme, play_confirm_sound, render_auth, render_footer, render_user_bar

st.set_page_config(page_title="SmartStake — Value Bet & Bankroll AI", page_icon="⚽", layout="centered")

def _auth_sig(uid: str) -> str:
    sec = str(st.secrets.get("SUPABASE_KEY", "smartstake_salt")).encode("utf-8")
    return hmac.new(sec, str(uid).lower().encode("utf-8"), hashlib.sha256).hexdigest()[:16]

def _persist_browser_auth(u: str, tok: str):
    if not u or not tok:
        return
    components.html(
        f"""
        <script>
        try {{
            window.parent.localStorage.setItem("ss_u", "{u}");
            window.parent.localStorage.setItem("ss_tok", "{tok}");
        }} catch(e) {{}}
        </script>
        """,
        height=0,
        width=0,
    )

lang = get_lang()
is_android = (st.query_params.get("platform", "") == "android") or (str(st.query_params.get("android", "")) == "1")
st_tab = st.query_params.get("tab", "")

NAV_MAP = {
    "bank": "nav_bankroll", "hist": "nav_bankroll", "stat": "nav_stats",
    "vip": "nav_vip", "abo": "nav_vip", "info": "nav_guide",
    "guide": "nav_guide", "charte": "nav_charte",
}
SKIP_MODS = {
    "studio", "analyse", "backtest", "donnees", "bt_core", "panier", "panier_clean",
    "panier_actions", "infos_fr", "infos_en", "ana_refine", "refine_core", "ana_view",
}
ORDRE_KEYS = [
    "nav_analyse", "nav_panier", "nav_bankroll", "nav_stats",
    "nav_backtest", "nav_studio", "nav_guide", "nav_charte", "nav_vip",
]

def _load_tabs():
    tabs = [
        ("nav_analyse", "analyse", render_analyse),
        ("nav_panier", "panier", render_panier),
        ("nav_backtest", "backtest", render_backtest),
        ("nav_studio", "studio", render_studio),
    ]
    for _, mn, _ in pkgutil.iter_modules(["onglets"]):
        if mn in SKIP_MODS:
            continue
        try:
            mod = importlib.import_module(f"onglets.{mn}")
            fn = next((v for k, v in inspect.getmembers(mod, inspect.isfunction) if k.startswith("render_")), None)
            if fn:
                k_nav = next((v for k, v in NAV_MAP.items() if k in mn), None)
                tabs.append((k_nav, mn, fn))
        except Exception:
            pass
    tabs.sort(key=lambda x: ORDRE_KEYS.index(x[0]) if x[0] in ORDRE_KEYS else 999)
    return tabs

def _go_tab(target_label: str, target_mod: str):
    st.session_state["active_tab"] = target_label
    st.query_params["tab"] = target_mod

def _call_render(fn, ctx: dict):
    params = inspect.signature(fn).parameters
    n = len(params)
    if n == 0:
        return fn()
    kwargs = {k: ctx[k] for k in params if k in ctx}
    if len(kwargs) == n:
        return fn(**kwargs)
    if n == 2:
        return fn(ctx["db"], ctx["user"])
    if n == 3:
        return fn(ctx["ud"], ctx["db"], ctx["cap"])
    return fn(ctx["db"], ctx["user"], ctx["is_pro"], ctx["is_android"])

def _tab_label(k: str | None, mn: str) -> str:
    if k == "nav_studio":
        return "🧪 Labo IA" if lang == "fr" else "🧪 AI Lab"
    return t(k) if k else f"📌 {mn.capitalize()}"

nav = [(_tab_label(k, mn), mn, fn) for k, mn, fn in _load_tabs()]
labels = [x[0] for x in nav]
mods = [x[1] for x in nav]

if st.session_state.get("active_tab") not in labels:
    st.session_state["active_tab"] = labels[mods.index(st_tab)] if st_tab in mods else labels[0]

ci = labels.index(st.session_state["active_tab"])
_, cm, cfn = nav[ci]

apply_theme(cm)
render_lang_selector()
st.title("⚽ SmartStake")

db = load_db()
bootstrap_calibration_from_db(db)

qp_u, qp_tok = st.query_params.get("u", ""), st.query_params.get("tok", "")
if qp_u and qp_u in db and hmac.compare_digest(qp_tok, _auth_sig(qp_u)):
    for k_auth in ("user", "auth_user", "logged_user", "username"):
        st.session_state.setdefault(k_auth, qp_u)

user = render_auth(db, lang)
if user and user in db:
    sig = _auth_sig(user)
    if st.query_params.get("u") != user:
        st.query_params["u"] = user
        st.query_params["tok"] = sig
    _persist_browser_auth(user, sig)

restore_user_workspace(user)

ud = db.get(user, {"capital_depart": 20.0, "paris": [], "is_pro": False, "essai": 0})

if user and user in db and is_android and not ud.get("is_android"):
    ud["is_android"] = True
    db[user] = ud
    save_db({user: ud})

if is_android and st.query_params.get("gp_tier") in ("pro", "oracle"):
    gp_t = st.query_params.pop("gp_tier")
    ud.update(is_pro=True, vip_tier=gp_t, is_oracle=(gp_t == "oracle"), is_android=True)
    db[user] = ud
    save_db({user: ud})
    st.session_state["active_tab"] = t("nav_vip")
    st.session_state["flash_msg"] = (
        f"✅ Abonnement **VIP {gp_t.upper()}** activé via Google Play !"
        if lang == "fr" else
        f"✅ **VIP {gp_t.upper()}** subscription activated via Google Play!"
    )

cap, is_pro = get_cap(ud), bool(ud.get("is_pro", False))
render_user_bar(user, ud, cap, is_pro, lang)
render_advisor_banner(ud, cap, labels[ci], lang == "fr")

for rs in range(0, len(labels), 3):
    cols = st.columns(3)
    for ic, idx in enumerate(range(rs, min(rs + 3, len(labels)))):
        cols[ic].button(
            labels[idx],
            key=f"nav_{idx}",
            type="primary" if ci == idx else "secondary",
            use_container_width=True,
            on_click=_go_tab,
            args=(labels[idx], mods[idx]),
        )

st.divider()
if fmsg := st.session_state.pop("flash_msg", None):
    st.success(fmsg)
    if str(fmsg).startswith(("✅", "▶️")):
        play_confirm_sound()

ctx = {
    "user": user, "db": db, "ud": ud, "user_data": ud,
    "cap": cap, "capital_actuel": cap, "is_pro": is_pro,
    "is_android": is_android, "lang": lang,
}

with st.container():
    _call_render(cfn, ctx)

st.divider()
cp, cn = st.columns(2)
if ci > 0:
    cp.button(f"◀ {labels[ci-1]}", key="nav_prev", use_container_width=True, on_click=_go_tab, args=(labels[ci - 1], mods[ci - 1]))
if ci < len(labels) - 1:
    cn.button(f"{labels[ci+1]} ▶", key="nav_next", use_container_width=True, on_click=_go_tab, args=(labels[ci + 1], mods[ci + 1]))

if str(user).lower() == "frexitony":
    from auto_check import render_autocheck_panel
    render_autocheck_panel(user)

sync_url_params()
render_footer()


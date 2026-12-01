import streamlit as st
import importlib, pkgutil, inspect, hashlib, hmac
from database import load_db, save_db, hash_pin
from moteur import get_cap
from onglets.analyse import render_analyse
from onglets.backtest import render_backtest
from onglets.donnees import render_donnees

st.set_page_config(page_title="SmartStake — Value Bet & Bankroll IA", page_icon="⚽", layout="centered")
is_android = st.query_params.get("platform", "") == "android"

def make_token(username: str, pin_hash: str) -> str:
    secret = st.secrets.get("SUPABASE_KEY", "smartstake_secret_2026").encode("utf-8")
    return hmac.new(secret, f"{username.lower()}:{pin_hash}".encode("utf-8"), hashlib.sha256).hexdigest()

def render_footer():
    st.divider()
    st.caption(
        "🔞 **Application réservée aux personnes majeures (+18 ans).** "
        "SmartStake est un outil d'aide à la décision mathématique et de gestion de bankroll : "
        "aucun gain n'est garanti. Jouer comporte des risques (endettement, isolement, dépendance). "
        "Aide et information : **09 74 75 13 13** (appel non surtaxé) ou [joueurs-info-service.fr](https://joueurs-info-service.fr) • "
        "[Règles de confidentialité](https://github.com)"
    )

_THEMES = {
    "analyse": ("radial-gradient(circle at 50% 0%, #0d3b29 0%, #091c16 42%, #0b0f14 100%)", "#10b981", "rgba(16,185,129,0.28)"),
    "backtest": ("radial-gradient(circle at 50% 0%, #13254c 0%, #0b1429 45%, #0b0f14 100%)", "#3b82f6", "rgba(59,130,246,0.30)"),
    "donnees": ("radial-gradient(circle at 50% 0%, #0e3342 0%, #091a24 45%, #0b0f14 100%)", "#06b6d4", "rgba(6,182,212,0.28)"),
    "bankroll": ("radial-gradient(circle at 50% 0%, #113038 0%, #0b1a20 45%, #0b0f14 100%)", "#14b8a6", "rgba(20,184,166,0.28)"),
    "stats": ("radial-gradient(circle at 50% 0%, #24194a 0%, #120e26 45%, #0b0f14 100%)", "#8b5cf6", "rgba(139,92,246,0.30)"),
    "vip": ("radial-gradient(circle at 50% 0%, #3d2b0b 0%, #1d1508 45%, #0b0f14 100%)", "#f59e0b", "rgba(245,158,11,0.35)"),
    "guide": ("radial-gradient(circle at 50% 0%, #1b283b 0%, #101722 45%, #0b0f14 100%)", "#60a5fa", "rgba(96,165,250,0.28)"),
}

def _apply_theme(mod_key: str):
    k = "bankroll" if ("bank" in mod_key or "hist" in mod_key) else ("stats" if "stat" in mod_key else ("vip" if ("vip" in mod_key or "abo" in mod_key) else ("guide" if ("info" in mod_key or "guide" in mod_key) else mod_key)))
    bg, acc, brd = _THEMES.get(k, _THEMES["analyse"])
    st.markdown(f"""<style>
    .stApp {{ background: {bg} !important; background-attachment: fixed !important; color: #f1f5f9 !important; }}
    .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp p, .stApp label, .stApp li, .stApp span {{ color: #f1f5f9 !important; }}
    .stApp small, .stApp [data-testid="stCaptionContainer"] p {{ color: #cbd5e1 !important; }}
    .block-container {{ padding-top: 1.2rem; padding-bottom: 2rem; }}
    div[data-testid="stMetric"] {{ background: rgba(17, 24, 39, 0.88) !important; backdrop-filter: blur(8px); padding: 8px 10px !important; border-radius: 12px; border: 1px solid {brd} !important; box-shadow: 0 4px 14px rgba(0,0,0,0.35); }}
    div[data-testid="stMetricValue"] {{ font-size: 1.2rem !important; color: #ffffff !important; }}
    div[data-testid="stMetricLabel"] p {{ font-size: 0.78rem !important; color: #cbd5e1 !important; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
    div[data-testid="stMetricDelta"] {{ font-size: 0.74rem !important; }}
    div[data-testid="stExpander"] {{ background: rgba(17, 24, 39, 0.84) !important; backdrop-filter: blur(6px); border-radius: 12px !important; border: 1px solid {brd} !important; }}
    button[kind="primary"] {{ background: linear-gradient(135deg, {acc}, #0f172a 190%) !important; color: #ffffff !important; border: 1px solid {brd} !important; box-shadow: 0 3px 12px {brd}; font-weight: 600 !important; }}
    button[kind="secondary"] {{ background: rgba(30, 41, 59, 0.88) !important; color: #f8fafc !important; border: 1px solid {brd} !important; }}
    input, textarea {{ background-color: #1e293b !important; color: #f8fafc !important; }}
    div[data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 0.35rem !important; }}
    div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{ min-width: 0 !important; flex: 1 1 0 !important; }}
    div[data-testid="stHorizontalBlock"] button {{ padding: 0.45rem 0.25rem !important; font-size: 0.84rem !important; border-radius: 10px !important; }}
    </style>""", unsafe_allow_html=True)

_apply_theme("analyse")
st.title("⚽ SmartStake")
st.caption("v13.0 • V2, V3, V4, 🦖 V5 Darwin, ⚛️ V6 Quant & 👑 V7 Apex")

db = load_db()
if "user" not in st.session_state: st.session_state["user"] = ""

if not st.session_state["user"]:
    tab_login, tab_reg = st.tabs(["🔐 Connexion", "📝 Créer un compte"])
    with tab_login:
        u_in = st.text_input("Identifiant", key="login_u").strip()
        p_in = st.text_input("Code PIN / Mot de passe", type="password", key="login_p").strip()
        stay_logged = st.checkbox("🔒 Rester connecté sur cet appareil", value=True)
        if st.button("Se connecter", type="primary", use_container_width=True):
            matched_user = next((k for k in db.keys() if k != "_v4_meta" and k.lower() == u_in.lower()), None)
            if matched_user:
                stored_pin = str(db[matched_user].get("pin_hash", ""))
                if not stored_pin or stored_pin == hash_pin(p_in):
                    st.session_state["user"] = matched_user
                    if stay_logged:
                        st.query_params["u"], st.query_params["t"] = matched_user, make_token(matched_user, stored_pin)
                    st.rerun()
                else: st.error("Code PIN incorrect.")
            else: st.error("Identifiant introuvable.")
    with tab_reg:
        new_u = st.text_input("Choisis un identifiant", key="reg_u").strip()
        new_p = st.text_input("Choisis un code PIN (4 à 8 caractères)", type="password", key="reg_p").strip()
        cap_dep = st.number_input("Capital de départ (€)", 5.0, 50000.0, 20.0, step=5.0)
        if st.button("Créer mon compte", type="primary", use_container_width=True):
            if len(new_u) < 3 or new_u == "_v4_meta": st.warning("Choisis un identifiant d'au moins 3 caractères.")
            elif any(k.lower() == new_u.lower() for k in db.keys()): st.error("Cet identifiant est déjà utilisé.")
            elif len(new_p) < 4: st.warning("Le code PIN doit contenir au moins 4 caractères.")
            else:
                p_h = hash_pin(new_p)
                db[new_u] = {"capital_depart": float(cap_dep), "paris": [], "is_pro": False, "essai": 0, "pin_hash": p_h}
                save_db(db)
                st.session_state["user"] = new_u
                st.query_params["u"], st.query_params["t"] = new_u, make_token(new_u, p_h)
                st.rerun()
    render_footer(); st.stop()

user = st.session_state["user"]
st.session_state["user_id"] = user
u_data = db.get(user, {"capital_depart": 20.0, "paris": [], "is_pro": False, "essai": 0})
cap, is_pro, essais_faits = get_cap(u_data), bool(u_data.get("is_pro", False)), int(u_data.get("essai") or 0)

c1, c2, c3 = st.columns(3)
c1.markdown(f"👤 **{user}** {'👑 `VIP PRO`' if is_pro else f'🆓 `Essai ({essais_faits}/10)`'}")
c2.markdown(f"💰 Capital : **{cap:.2f} €**")
if c3.button("🚪 Quitter", use_container_width=True):
    st.session_state["user"] = st.session_state["user_id"] = ""
    for qp in ("u", "t", "tab"):
        if qp in st.query_params: del st.query_params[qp]
    st.rerun()

extra_tabs = []
for _, mod_name, _ in pkgutil.iter_modules(["onglets"]):
    if mod_name not in ("analyse", "backtest", "donnees", "bt_core"):
        try:
            mod = importlib.import_module(f"onglets.{mod_name}")
            fn = next((v for k, v in inspect.getmembers(mod, inspect.isfunction) if k.startswith("render_")), None)
            if fn:
                lbl = "📜 Bankroll" if ("bank" in mod_name or "hist" in mod_name) else ("📈 Stats" if "stat" in mod_name else ("💎 VIP" if ("vip" in mod_name or "abo" in mod_name) else ("📘 Guide" if ("info" in mod_name or "guide" in mod_name) else f"📌 {mod_name.capitalize()}")))
                extra_tabs.append((lbl, mod_name, fn))
        except Exception: pass

nav_items = [("⚽ Analyse", "analyse", None), ("📊 Backtest", "backtest", None), ("📂 CSV", "donnees", None)] + extra_tabs
labels, mods = [x[0] for x in nav_items], [x[1] for x in nav_items]
saved_tab = st.query_params.get("tab", "")
if "active_tab" not in st.session_state or st.session_state["active_tab"] not in labels:
    st.session_state["active_tab"] = labels[mods.index(saved_tab)] if saved_tab in mods else next(iter(labels))

cur_idx = labels.index(st.session_state["active_tab"])
_, cur_mod, cur_fn = nav_items[cur_idx]
_apply_theme(cur_mod)

for row_s in range(0, len(labels), 3):
    cols = st.columns(3)
    for ic in range(min(3, len(labels) - row_s)):
        lbl, is_sel = labels[row_s + ic], (st.session_state["active_tab"] == labels[row_s + ic])
        if cols[ic].button(lbl, key=f"nav_{row_s + ic}", type="primary" if is_sel else "secondary", use_container_width=True):
            st.session_state["active_tab"], st.query_params["tab"] = lbl, mods[row_s + ic]; st.rerun()

st.divider()

if cur_mod == "analyse": render_analyse(user, db, cap, is_pro)
elif cur_mod == "backtest": render_backtest()
elif cur_mod == "donnees": render_donnees()
elif cur_fn:
    np_ = len(inspect.signature(cur_fn).parameters)
    _ = cur_fn() if np_ == 0 else (cur_fn(db, user) if np_ == 2 else (cur_fn(u_data, db, cap) if np_ == 3 else cur_fn(db, user, is_pro, is_android)))

st.divider()
cp, cn = st.columns(2)
if cur_idx > 0 and cp.button(f"◀ {labels[cur_idx - 1]}", key="nav_prev", use_container_width=True):
                

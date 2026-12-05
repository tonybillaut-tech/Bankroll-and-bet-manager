import streamlit as st
import importlib, pkgutil, inspect, hmac
from database import load_db, save_db, hash_pin
from moteur import get_cap
from onglets.analyse import render_analyse
from onglets.backtest import render_backtest
from onglets.donnees import render_donnees
from ui_shell import make_token, play_confirm_sound, apply_theme, render_footer

st.set_page_config(page_title="SmartStake — Value Bet & Bankroll IA", page_icon="⚽", layout="centered")
is_android = st.query_params.get("platform", "") == "android"
st_tab = st.query_params.get("tab", "")
apply_theme(st_tab or "analyse")
st.title("⚽ SmartStake")
st.caption("v14.0 • V2 à 👑 V7 Apex & 🌌 V8 Oracle • 37 Ligues")

db = load_db()
if "user" not in st.session_state: st.session_state["user"] = ""
if not st.session_state["user"]:
    su, st_k = st.query_params.get("u", ""), st.query_params.get("t", "")
    if su and st_k and isinstance(db, dict):
        m = next((k for k in db if k != "_v4_meta" and k.lower() == su.lower()), None)
        if m and hmac.compare_digest(st_k, make_token(m, str(db[m].get("pin_hash", "")))): st.session_state["user"] = m

if not st.session_state["user"]:
    t1, t2 = st.tabs(["🔐 Connexion", "📝 Créer un compte"])
    with t1:
        ui, pi = st.text_input("Identifiant", key="login_u").strip(), st.text_input("Code PIN", type="password", key="login_p").strip()
        stay = st.checkbox("🔒 Rester connecté", value=True)
        if st.button("Se connecter", type="primary", use_container_width=True):
            mu = next((k for k in db if k != "_v4_meta" and k.lower() == ui.lower()), None)
            if mu and (not db[mu].get("pin_hash") or db[mu].get("pin_hash") == hash_pin(pi)):
                st.session_state["user"] = mu
                if stay: st.query_params["u"], st.query_params["t"] = mu, make_token(mu, str(db[mu].get("pin_hash", "")))
                st.rerun()
            else: st.error("Identifiant ou PIN incorrect.")
    with t2:
        nu, np_i, cd = st.text_input("Identifiant", key="reg_u").strip(), st.text_input("Code PIN (4-8 car.)", type="password", key="reg_p").strip(), st.number_input("Capital (€)", 5.0, 50000.0, 20.0, step=5.0)
        if st.button("Créer mon compte", type="primary", use_container_width=True):
            if len(nu) < 3 or nu == "_v4_meta" or any(k.lower() == nu.lower() for k in db) or len(np_i) < 4: st.warning("Vérifie l'identifiant (≥3 car.) et le PIN (≥4 car.).")
            else:
                ph = hash_pin(np_i); db[nu] = {"capital_depart": float(cd), "paris": [], "is_pro": False, "essai": 0, "pin_hash": ph}; save_db(db)
                st.session_state["user"] = nu; st.query_params["u"], st.query_params["t"] = nu, make_token(nu, ph); st.rerun()
    render_footer(); st.stop()

user = st.session_state["user"]; st.session_state["user_id"] = user
ud = db.get(user, {"capital_depart": 20.0, "paris": [], "is_pro": False, "essai": 0})
if is_android and st.query_params.get("gp_tier") in ("pro", "oracle"):
    gp_t = st.query_params["gp_tier"]
    ud.update(is_pro=True, vip_tier=gp_t, is_oracle=(gp_t == "oracle"))
    db[user] = ud; save_db(db)
    del st.query_params["gp_tier"]
    st.session_state["active_tab"] = "💎 VIP"
    st.session_state["flash_msg"] = f"✅ Abonnement **VIP {gp_t.upper()}** activé via Google Play !"

cap, is_pro, ef = get_cap(ud), bool(ud.get("is_pro", False)), int(ud.get("essai") or 0)
c1, c2, c3 = st.columns(3)
c1.markdown(f"👤 **{user}** {'👑 `VIP PRO`' if is_pro else f'🆓 `Essai ({ef}/10)`'}"); c2.markdown(f"💰 Capital : **{cap:.2f} €**")
if c3.button("🚪 Quitter", use_container_width=True):
    st.session_state["user"] = st.session_state["user_id"] = ""
    for qp in ("u", "t", "tab"):
        if qp in st.query_params: del st.query_params[qp]
    st.rerun()

pan_nav, extra = [], []
for _, mn, _ in pkgutil.iter_modules(["onglets"]):
    if mn not in ("analyse", "backtest", "donnees", "bt_core"):
        try:
            mod = importlib.import_module(f"onglets.{mn}")
            fn = next((v for k, v in inspect.getmembers(mod, inspect.isfunction) if k.startswith("render_")), None)
            if fn:
                if "panier" in mn: pan_nav.append(("🛒 Panier", mn, fn))
                else: extra.append(("📜 Bankroll" if ("bank" in mn or "hist" in mn) else ("📈 Stats" if "stat" in mn else ("💎 VIP" if ("vip" in mn or "abo" in mn) else ("📘 Guide" if ("info" in mn or "guide" in mn) else ("🛡️ Charte" if "charte" in mn else f"📌 {mn.capitalize()}")))), mn, fn))
        except Exception: pass

nav = [("⚽ Analyse", "analyse", None)] + pan_nav + [("📊 Backtest", "backtest", None), ("📂 CSV", "donnees", None)] + extra
labels, mods = [item[0] for item in nav], [item[1] for item in nav]
if st.session_state.get("active_tab") not in labels: st.session_state["active_tab"] = labels[mods.index(st_tab)] if st_tab in mods else next(iter(labels))
ci = labels.index(st.session_state["active_tab"]); _, cm, cfn = nav[ci]
if cm != (st_tab or "analyse"): apply_theme(cm)

for rs in range(0, len(labels), 3):
    cols = st.columns(3)
    for ic in range(min(3, len(labels) - rs)):
        lb = labels[rs + ic]
        if cols[ic].button(lb, key=f"nav_{rs+ic}", type="primary" if st.session_state["active_tab"] == lb else "secondary", use_container_width=True):
            st.session_state["active_tab"], st.query_params["tab"] = lb, mods[rs + ic]; st.rerun()

st.divider()
if st.session_state.get("flash_msg"):
    fmsg = st.session_state.pop("flash_msg")
    st.success(fmsg)
    if str(fmsg).startswith(("✅", "▶️")): play_confirm_sound()

if cm == "analyse": render_analyse(user, db, cap, is_pro)
elif cm == "backtest": render_backtest()
elif cm == "donnees": render_donnees()
elif cfn:
    np_ = len(inspect.signature(cfn).parameters)
    if np_ == 0: cfn()
    elif np_ == 2: cfn(db, user)
    elif np_ == 3: cfn(ud, db, cap)
    else: cfn(db, user, is_pro, is_android)

st.divider()
cp, cn = st.columns(2)
if ci > 0 and cp.button(f"◀ {labels[ci-1]}", key="nav_prev", use_container_width=True): st.session_state["active_tab"], st.query_params["tab"] = labels[ci-1], mods[ci-1]; st.rerun()
if ci < len(labels) - 1 and cn.button(f"{labels[ci+1]} ▶", key="nav_next", use_container_width=True): st.session_state["active_tab"], st.query_params["tab"] = labels[ci+1], mods[ci+1]; st.rerun()
render_footer()
                    

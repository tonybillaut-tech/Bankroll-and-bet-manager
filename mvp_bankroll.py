import streamlit as st
import importlib, pkgutil, inspect, hashlib, hmac
from database import load_db, save_db, hash_pin
from moteur import get_cap
from onglets.analyse import render_analyse
from onglets.backtest import render_backtest
from onglets.donnees import render_donnees

st.set_page_config(page_title="SmartStake — Value Bet & Bankroll IA", page_icon="⚽", layout="centered")
is_android = st.query_params.get("platform", "") == "android"

def make_token(u: str, ph: str) -> str:
    sec = st.secrets.get("SUPABASE_KEY", "smartstake_secret_2026").encode("utf-8")
    return hmac.new(sec, f"{u.lower()}:{ph}".encode("utf-8"), hashlib.sha256).hexdigest()

def play_confirm_sound():
    try:
        st.components.v1.html("""<script>
        try {
          const Ctx = window.AudioContext || window.webkitAudioContext;
          const ctx = new Ctx();
          const now = ctx.currentTime;
          [[587.33, 0, 0.14], [880.00, 0.11, 0.28]].forEach(([f, d, dur]) => {
            const o = ctx.createOscillator(), g = ctx.createGain();
            o.type = 'sine'; o.frequency.setValueAtTime(f, now + d);
            g.gain.setValueAtTime(0.001, now + d);
            g.gain.exponentialRampToValueAtTime(0.18, now + d + 0.02);
            g.gain.exponentialRampToValueAtTime(0.001, now + d + dur);
            o.connect(g); g.connect(ctx.destination);
            o.start(now + d); o.stop(now + d + dur + 0.02);
          });
        } catch(e) {}
        </script>""", height=0)
    except Exception:
        pass

def render_footer():
    st.divider()
    st.caption("🔞 **Réservé aux +18 ans.** Outil d'aide à la décision mathématique : aucun gain garanti. Aide : **09 74 75 13 13** ou [joueurs-info-service.fr](https://joueurs-info-service.fr)")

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

def _apply_theme(mk: str):
    k = "panier" if "panier" in mk else ("bankroll" if ("bank" in mk or "hist" in mk) else ("stats" if "stat" in mk else ("vip" if ("vip" in mk or "abo" in mk) else ("guide" if ("info" in mk or "guide" in mk) else mk))))
    bg, acc, brd = _TH.get(k, _TH["analyse"])
    st.markdown(f"""<style>
    .stApp {{ background:{bg}!important; background-attachment:fixed!important; color:#f1f5f9!important; }}
    .stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp p,.stApp label,.stApp li,.stApp span,.stApp strong {{ color:#f1f5f9!important; }}
    .stApp small,.stApp [data-testid="stCaptionContainer"] p {{ color:#cbd5e1!important; }}
    .block-container {{ padding-top:1.2rem; padding-bottom:2rem; }}
    div[data-testid="stMetric"] {{ background:rgba(15,23,42,0.92)!important; backdrop-filter:blur(8px); padding:8px 6px!important; border-radius:12px; border:1px solid {brd}!important; }}
    div[data-testid="stMetricValue"] {{ font-size:1.15rem!important; color:#fff!important; }}
    div[data-testid="stMetricLabel"] p {{ font-size:0.74rem!important; color:#cbd5e1!important; white-space:normal!important; line-height:1.15!important; }}
    div[data-testid="stMetricDelta"] {{ font-size:0.70rem!important; }}
    div[data-testid="stMetricDelta"] > div {{ white-space:nowrap!important; overflow:visible!important; text-overflow:clip!important; }}
    div[data-testid="stExpander"],div[data-testid="stExpander"] details,div[data-testid="stExpander"] summary {{ background:rgba(15,23,42,0.92)!important; color:#f1f5f9!important; border-radius:12px!important; border-color:{brd}!important; }}
    div[data-testid="stAlert"] {{ background:rgba(15,23,42,0.94)!important; color:#f1f5f9!important; border:1px solid {brd}!important; border-radius:12px!important; }}
    button[kind="primary"] {{ background:linear-gradient(135deg,{acc},#0f172a 190%)!important; color:#fff!important; border:1px solid {brd}!important; }}
    button[kind="secondary"] {{ background:rgba(30,41,59,0.92)!important; color:#f8fafc!important; border:1px solid {brd}!important; }}
    input,textarea {{ background-color:#1e293b!important; color:#f8fafc!important; }}
    div[data-testid="stHorizontalBlock"] {{ flex-wrap:nowrap!important; gap:0.35rem!important; }}
    div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{ min-width:0!important; flex:1 1 0!important; }}
    div[data-testid="stHorizontalBlock"] button {{ padding:0.45rem 0.25rem!important; font-size:0.84rem!important; border-radius:10px!important; }}
    </style>""", unsafe_allow_html=True)

_apply_theme("analyse")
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
                else: extra.append(("📜 Bankroll" if ("bank" in mn or "hist" in mn) else ("📈 Stats" if "stat" in mn else ("💎 VIP" if ("vip" in mn or "abo" in mn) else ("📘 Guide" if ("info" in mn or "guide" in mn) else f"📌 {mn.capitalize()}"))), mn, fn))
        except Exception: pass

nav = [("⚽ Analyse", "analyse", None)] + pan_nav + [("📊 Backtest", "backtest", None), ("📂 CSV", "donnees", None)] + extra
labels, mods = [item[0] for item in nav], [item[1] for item in nav]
st_tab = st.query_params.get("tab", "")
if st.session_state.get("active_tab") not in labels: st.session_state["active_tab"] = labels[mods.index(st_tab)] if st_tab in mods else next(iter(labels))
ci = labels.index(st.session_state["active_tab"]); _, cm, cfn = nav[ci]; _apply_theme(cm)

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
    if str(fmsg).startswith(("✅", "▶️")):
        

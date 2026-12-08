import hashlib, hmac
import streamlit as st
from i18n import get_lang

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

def make_token(u: str, ph: str) -> str:
    sec = st.secrets.get("SUPABASE_KEY", "smartstake_secret_2026").encode("utf-8")
    return hmac.new(sec, f"{u.lower()}:{ph}".encode("utf-8"), hashlib.sha256).hexdigest()

def play_confirm_sound(kind="ok"):
    pass

def apply_theme(mk: str):
    if "sound_on" not in st.session_state:
        st.session_state["sound_on"] = True
    k = "panier" if "panier" in mk else ("bankroll" if ("bank" in mk or "hist" in mk) else ("stats" if "stat" in mk else ("vip" if ("vip" in mk or "abo" in mk) else ("guide" if ("info" in mk or "guide" in mk or "charte" in mk) else mk))))
    bg, acc, brd = _TH.get(k, _TH["analyse"])
    st.markdown(f"""<style>
    .stApp {{ background:{bg}!important; background-attachment:fixed!important; color:#f1f5f9!important; }}
    .stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp h5,.stApp h6,.stApp p,.stApp label,.stApp li,.stApp span,.stApp strong {{ color:#f1f5f9!important; }}
    .stApp h1 {{ font-size:1.65rem!important; line-height:1.2!important; }}
    .stApp h2 {{ font-size:1.35rem!important; line-height:1.25!important; }}
    .stApp h3 {{ font-size:1.12rem!important; line-height:1.3!important; }}
    .stApp small,.stApp [data-testid="stCaptionContainer"] p {{ color:#cbd5e1!important; }}
    .block-container {{ padding-top:1.2rem; padding-bottom:2rem; }}
    div[data-testid="stVerticalBlockBorderWrapper"] {{ background:rgba(15,23,42,0.88)!important; border:1px solid {brd}!important; border-radius:14px!important; }}
    div[data-testid="stMetric"] {{ background:rgba(15,23,42,0.92)!important; backdrop-filter:blur(8px); padding:8px 6px!important; border-radius:12px; border:1px solid {brd}!important; }}
    div[data-testid="stMetricValue"] {{ font-size:1.15rem!important; color:#fff!important; }}
    div[data-testid="stMetricLabel"] p {{ font-size:0.74rem!important; color:#cbd5e1!important; white-space:normal!important; line-height:1.15!important; }}
    div[data-testid="stMetricDelta"] {{ font-size:0.70rem!important; }}
    div[data-testid="stMetricDelta"] > div {{ white-space:nowrap!important; overflow:visible!important; text-overflow:clip!important; }}
    div[data-testid="stExpander"],div[data-testid="stExpander"] details,div[data-testid="stExpander"] summary {{ background:rgba(15,23,42,0.92)!important; color:#f1f5f9!important; border-radius:12px!important; border-color:{brd}!important; }}
    div[data-testid="stAlert"] {{ background:rgba(15,23,42,0.94)!important; color:#f1f5f9!important; border:1px solid {brd}!important; border-radius:12px!important; }}
    button[kind="primary"] {{ background:linear-gradient(135deg,{acc},#0f172a 190%)!important; color:#fff!important; border:1px solid {brd}!important; }}
    button[kind="secondary"] {{ background:rgba(30,41,59,0.92)!important; color:#f8fafc!important; border:1px solid {brd}!important; }}
    span[data-baseweb="tag"] {{ background-color:{acc}!important; color:#fff!important; border-radius:8px!important; }}
    div[data-baseweb="select"] > div {{ background-color:rgba(15,23,42,0.92)!important; border-color:{brd}!important; border-radius:10px!important; }}
    div[data-baseweb="button-group"] {{ background:rgba(15,23,42,0.92)!important; border:1px solid {brd}!important; border-radius:12px!important; }}
    div[data-baseweb="button-group"] button[aria-checked="true"] {{ background:linear-gradient(135deg,{acc},#0f172a 190%)!important; border-color:{acc}!important; color:#fff!important; }}
    input,textarea {{ background-color:#1e293b!important; color:#f8fafc!important; }}
    div[data-testid="stHorizontalBlock"] {{ flex-wrap:nowrap!important; gap:0.35rem!important; }}
    div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{ min-width:0!important; flex:1 1 0!important; }}
    div[data-testid="stHorizontalBlock"] button {{ padding:0.45rem 0.25rem!important; font-size:0.84rem!important; border-radius:10px!important; }}
    </style>""", unsafe_allow_html=True)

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
        st.caption("🔞 **Réservé aux +18 ans.** SmartStake est un outil statistique d'aide à la décision : aucune prise de pari n'est effectuée et aucun gain n'est garanti. Jouer comporte des risques : endettement, isolement, dépendance. Aide : **09 74 75 13 13** (appel non surtaxé) ou [joueurs-info-service.fr](https://joueurs-info-service.fr)")
    else:
        st.caption("🔞 **18+ Only.** SmartStake is a statistical decision-support tool: no real-money bets are placed and no profits are guaranteed. Gambling involves risks: debt, isolation, addiction. Need help? Visit [begambleaware.org](https://begambleaware.org) or call **1-800-GAMBLER**.")

    with st.expander("⚖️ Mentions légales, CGU & Confidentialité (RGPD)" if fr else "⚖️ Legal Notice, Terms & Privacy Policy (GDPR)", expanded=False):
        if fr:
            st.markdown("""
* **Éditeur :** SmartStake • Contact : `tonybillaut.tech@gmail.com` • Hébergement sécurisé (Streamlit Cloud & Supabase EU).
* **Nature du service :** Logiciel d'analyse mathématique et de simulation de gestion de bankroll. SmartStake n'est pas un opérateur de jeux d'argent (ANJ) et n'encaisse aucune mise.
* **Données personnelles (RGPD) :** Seuls votre identifiant, votre code PIN chiffré (SHA-256) et votre historique de simulation sont conservés. Suppression intégrale sur simple demande par e-mail.
* **Propriété intellectuelle :** Algorithmes, architecture et interface protégés © 2026 SmartStake.
            """)
        else:
            st.markdown("""
* **Publisher:** SmartStake • Contact: `tonybillaut.tech@gmail.com` • Secure hosting (Streamlit Cloud & Supabase EU).
* **Nature of Service:** Mathematical sports analytics and bankroll simulation software. SmartStake is not a licensed gambling operator and does not accept real-money wagers.
* **Personal Data (GDPR):** Only your username, encrypted PIN (SHA-256), and simulation history are stored. Full account deletion available anytime upon email request.
* **Intellectual Property:** Algorithms, architecture, and interface protected © 2026 SmartStake.
            """)

    st.components.v1.html("""<script>
    try {
      const win = window.parent, doc = win.document;
      if (!doc._ssSoundV7) {
        doc._ssSoundV7 = true;
        win._ssLastBeep = 0;
        const beep = (notes) => {
          if (win.localStorage && win.localStorage.getItem('ss_muted') === '1') return;
          const nowMs = Date.now();
          if (nowMs - win._ssLastBeep < 280) return;
          win._ssLastBeep = nowMs;
          const C = win.AudioContext || win.webkitAudioContext;
          if (!C) return;
          if (!win._ssCtx) win._ssCtx = new C();
          if (win._ssCtx.state === 'suspended') win._ssCtx.resume();
          const c = win._ssCtx, n = c.currentTime;
          notes.forEach(([f, d, u]) => {
            const o = c.createOscillator(), g = c.createGain();
            o.type = 'triangle'; o.frequency.setValueAtTime(f, n + d);
            g.gain.setValueAtTime(0.001, n + d);
            g.gain.exponentialRampToValueAtTime(0.22, n + d + 0.015);
            g.gain.exponentialRampToValueAtTime(0.001, n + d + u);
            o.connect(g); g.connect(c.destination);
            o.start(n + d); o.stop(n + d + u + 0.02);
          });
        };
        doc.addEventListener('click', (e) => {
          const el = e.target && e.target.closest ? e.target.closest('button, [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-secondary"], [data-testid="stFormSubmitButton"] button') : null;
          if (!el) return;
          const t = (el.innerText || el.textContent || '').replace(/\\uFE0F/g, '').trim();
          if (t.includes('Effets sonores') || t.includes('Sound effects')) {
            const muteNow = t.includes('Activés') || t.includes('On (mute)');
            if (win.localStorage) win.localStorage.setItem('ss_muted', muteNow ? '1' : '0');
            if (!muteNow) beep([[587.33, 0, 0.12], [880, 0.09, 0.22]]);
            return;
          }
          if (t.includes('\\u{1F5D1}') || /suppr|retirer|effacer|delete|remove|del\./i.test(t)) beep([[340, 0, 0.13], [210, 0.10, 0.24]]);
          else if (/lancer|analyse|analysis|duel|tournoi|tournament|affiner|run|start/i.test(t) && !t.startsWith('\\u26BD')) beep([[440, 0, 0.09], [660, 0.08, 0.16]]);
          else if (/valider|place bet|settle|submit|\\u25B6|\\u{1F4E5}|\\u2705|\\u274C/iu.test(t)) beep([[587.33, 0, 0.13], [880, 0.10, 0.26]]);
              else if (/ajouter|add to/i.test(t)) beep([[523.25, 0, 0.09], [659.25, 0.07, 0.14]]);
        }, true);
      }
    } catch(e) {}
    </script>""", height=0)
    

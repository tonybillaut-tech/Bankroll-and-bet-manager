import hashlib, hmac
import streamlit as st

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
    seqs = {"ok": "[[587.33,0,.14],[880,.11,.28]]", "del": "[[330,0,.12],[220,.09,.22]]", "scan": "[[440,0,.09],[660,.08,.16]]"}
    s = seqs.get(kind, seqs["ok"])
    try:
        st.components.v1.html(f"<script>try{{const C=window.AudioContext||window.webkitAudioContext,c=new C(),n=c.currentTime;{s}.forEach(([f,d,u])=>{{const o=c.createOscillator(),g=c.createGain();o.type='sine';o.frequency.setValueAtTime(f,n+d);g.gain.setValueAtTime(.001,n+d);g.gain.exponentialRampToValueAtTime(.16,n+d+.02);g.gain.exponentialRampToValueAtTime(.001,n+d+u);o.connect(g);g.connect(c.destination);o.start(n+d);o.stop(n+d+u+.02)}})}}catch(e){{}}</script>", height=0)
    except Exception:
        pass

def apply_theme(mk: str):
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
    st.components.v1.html("""<script>
    try {
      const doc = window.parent.document;
      if (!doc._ssSoundHooked) {
        doc._ssSoundHooked = true;
        const beep = (notes) => {
          const C = window.parent.AudioContext || window.parent.webkitAudioContext;
          if (!C) return;
          const c = new C(), n = c.currentTime;
          notes.forEach(([f, d, u]) => {
            const o = c.createOscillator(), g = c.createGain();
            o.type = 'sine'; o.frequency.setValueAtTime(f, n + d);
            g.gain.setValueAtTime(0.001, n + d);
            g.gain.exponentialRampToValueAtTime(0.15, n + d + 0.02);
            g.gain.exponentialRampToValueAtTime(0.001, n + d + u);
            o.connect(g); g.connect(c.destination);
            o.start(n + d); o.stop(n + d + u + 0.02);
          });
        };
        doc.addEventListener('click', (e) => {
          const btn = e.target.closest('button');
          if (!btn) return;
          const t = (btn.innerText || '').trim();
          if (t.includes('🗑️')) beep([[330, 0, 0.12], [220, 0.09, 0.22]]);
          else if (t.includes('Lancer') || t.includes('Duel') || t.includes('Tournoi') || t.includes('Affiner')) beep([[440, 0, 0.09], [660, 0.08, 0.16]]);
          else if (t.includes('Valider') || t.includes('▶️') || t.includes('📥') || t.includes('✅') || t.includes('❌')) beep([[587.33, 0, 0.14], [880, 0.11, 0.28]]);
          else if (t.includes('🛒 Ajouter')) beep([[523.25, 0, 0.09], [659.25, 0.07, 0.14]]);
        }, true);
      }
    } catch(e) {}
    </script>""", height=0)

def render_footer():
    st.divider()
    st.caption("🔞 **Réservé aux +18 ans.** SmartStake est un outil statistique d'aide à la décision : aucune prise de pari n'est effectuée et aucun gain n'est garanti. Jouer comporte des risques : endettement, isolement, dépendance. Aide : **09 74 75 13 13** (appel non surtaxé) ou [joueurs-info-service.fr](https://joueurs-info-service.fr)")
    with st.expander("⚖️ Mentions légales, CGU & Confidentialité (RGPD)", expanded=False):
        st.markdown("""
* **Éditeur :** SmartStake • Contact : `tonybillaut.tech@gmail.com` • Hébergement sécurisé (Streamlit Cloud & Supabase EU).
* **Nature du service :** Logiciel d'analyse mathématique et de simulation de gestion de bankroll. SmartStake n'est pas un opérateur de jeux d'argent (ANJ) et n'encaisse aucune mise.
* **Données personnelles (RGPD) :** Seuls votre identifiant, votre code PIN chiffré (SHA-256) et votre historique de simulation sont conservés. Suppression intégrale sur simple demande par e-mail.
* **Propriété intellectuelle :** Algorithmes, architecture et interface protégés © 2026 SmartStake.
        """)
        

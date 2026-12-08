import time
import streamlit as st
import pandas as pd
from database import load_db
from moteur import CHAMPIONNATS, get_v4_params
from bt_tournoi import render_tournoi
from bt_duel import launch_duel_job
from bt_chart import render_duel_svg
from i18n import get_lang
from theme import apply_theme, page_header

try:
    from onglets.bt_core import LIGUES_EU, entrainer_csv
except ImportError:
    from bt_core import LIGUES_EU, entrainer_csv

_FLAGS = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}

@st.cache_resource
def _bg_jobs(): return {}

def _pick(t, opts, k):
    if k not in st.session_state or st.session_state[k] not in opts:
        st.session_state[k] = next(iter(opts))
    with st.expander(f"{t} : {st.session_state[k]}", expanded=False):
        for i, op in enumerate(opts):
            if st.button(op, key=f"b_{k}_{i}", type="primary" if st.session_state[k] == op else "secondary", use_container_width=True):
                st.session_state[k] = op
                st.rerun()
    return st.session_state[k]

def _fmt_flag(s):
    txt = str(s or "—")
    for c, f in _FLAGS.items():
        if txt.startswith(f"{c} "): return f"{f}{txt[len(c):]}"
    return txt

def _dt_cols(x):
    pts = str(x.get("date", "—")).split(" ", 1)
    return next(iter(pts)), str(x.get("heure") or (pts[1] if len(pts) > 1 else "04:30 UTC"))

def render_backtest():
    # 1. Application du thème global (polices + fenêtres) avec l'accent bleu de cet onglet
    apply_theme(accent_color="#2563EB")

    fr, db, jobs = (get_lang() == "fr"), load_db(), _bg_jobs()
    page_header(
        "📊",
        "Backtest & Arène IA" if fr else "Backtest & AI Arena",
        "Comparez les performances historiques et simulez des duels entre moteurs." if fr else "Compare historical performance and simulate AI duels."
    )

    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65
    algos = {
        "🧬 V9 Genesis": "V9", "🌌 V8 Oracle": "V8", "👑 V7 Apex": "V7",
        "⚛️ V6 Quant": "V6", "🦖 V5 Darwin": "V5",
        "🤖 V4 Méta-IA" if fr else "🤖 V4 Meta-AI": "V4",
        "🧬 V3 Dixon": "V3", "⚡ V2 Poisson": "V2"
    }

    m_duel = "⚔️ Duel IA" if fr else "⚔️ AI Duel"
    m_tour = "🏟️ Tournoi" if fr else "🏟️ Tournament"
    m_top, m_csv = "🏆 Top 10", "🧠 CSV"
    bt_modes = [m_duel, m_tour, m_top] + ([m_csv] if has_c else [])

    # 2. Sélecteur de mode moderne (remplace les 4 boutons empilés)
    mode = st.segmented_control(
        "Mode",
        bt_modes,
        default=st.session_state.get("bt_mode", m_duel) if st.session_state.get("bt_mode") in bt_modes else m_duel,
        label_visibility="collapsed",
        selection_mode="single",
        key="bt_mode_seg"
    ) or m_duel
    st.session_state["bt_mode"] = mode

    # --- MODE TOP 10 ---
    if mode == m_top:
        rows, col_lig = [], ("Ligue" if fr else "League")
        for n, c in CHAMPIONNATS.items():
            p = get_v4_params(db, c)
            v4 = round(float(p.get("roi_bt", 0)), 1)
            v5, v6, v7, v8, v9 = p.get("darwin_roi"), p.get("quant_roi"), p.get("apex_roi"), p.get("oracle_roi"), p.get("genesis_roi")
            _, lead = max([(v4, "🤖 V4")] + [(float(x), lb) for x, lb in ((v5, "🦖 V5"), (v6, "⚛️ V6"), (v7, "👑 V7"), (v8, "🌌 V8"), (v9, "🧬 V9")) if x is not None])
            rows.append({col_lig: n, "Leader": lead, "🤖 V4": v4, "🦖 V5": v5, "⚛️ V6": v6, "👑 V7": v7, "🌌 V8": v8, "🧬 V9": v9})
        df_top = pd.DataFrame(rows).sort_values("🧬 V9", ascending=False, na_position="last")
        podium = sorted([(round(float(df_top[k].dropna().mean()), 1) if df_top[k].notna().any() else 0.0, k) for k in ("🤖 V4", "🦖 V5", "⚛️ V6", "👑 V7", "🌌 V8", "🧬 V9")], reverse=True)[:3]

        with st.container(border=True):
            st.markdown(f'<div class="card-title">{"🏅 Podium Moyen Global" if fr else "🏅 Global Average Podium"}</div>', unsafe_allow_html=True)
            for col, med, (val, nom) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium):
                col.metric(f"{med} {nom}", f"{val:+.1f}%")

        with st.container(border=True):
            st.dataframe(df_top, use_container_width=True, hide_index=True)

        t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
        with st.expander("🧬 Journal Auto-Trains (04h30)" if fr else "🧬 Nightly Auto-Train Logs", expanded=False):
            if isinstance(t_logs, list) and t_logs:
                st.dataframe(pd.DataFrame([{"Date": _dt_cols(x)[0], ("Heure" if fr else "Time"): _dt_cols(x)[1], ("Durée" if fr else "Duration"): str(x.get("duree", "—"))} for x in t_logs]), use_container_width=True, hide_index=True)
                if st.button("📋 Rapport dernier cycle" if fr else "📋 Last cycle report", key="btn_rep_at", use_container_width=True):
                    st.session_state["show_at_rep"] = not st.session_state.get("show_at_rep", False)
                if st.session_state.get("show_at_rep", False):
                    cur = next(iter(t_logs)); dc, hc = _dt_cols(cur)
                    v9_s = f" • 🧬 **{float(cur['v9']):+.1f}%**" if cur.get("v9") is not None else ""
                    st.info(f"**📋 {dc} • {hc}** — {cur.get('ligues', '19/19')} • 🦖 **{float(cur.get('v5', 0)):+.1f}%** • ⚛️ **{float(cur.get('v6', 0)):+.1f}%** • 👑 **{float(cur.get('v7', 0)):+.1f}%** • 🌌 **{float(cur.get('v8', 0)):+.1f}%**{v9_s} • Top : {_fmt_flag(cur.get('top', '—'))}")
        return

    # --- MODE TOURNOI ---
    if mode == m_tour:
        render_tournoi(db, jobs)
        return

    # --- MODE DUEL & CSV (Fenêtre de configuration unifiée) ---
    with st.container(border=True):
        st.markdown(f'<div class="card-title">{"⚙️ Configuration de la simulation" if fr else "⚙️ Simulation Setup"}</div>', unsafe_allow_html=True)
        c_opt = "📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)"
        eu_opt = "🌍 Portefeuille EU (Top 8 ligues)" if fr else "🌍 EU Portfolio (Top 8 leagues)"
        lig = _pick("🏟️ Cible" if fr else "🏟️ Target", ([c_opt] if has_c else []) + [eu_opt] + list(CHAMPIONNATS.keys()), "bt_lig")
        is_all, is_c = lig.startswith("🌍"), lig.startswith("📂")

        with st.expander("🎛️ Paramètres avancés (100€ • Marge 10% • 1N2)" if fr else "🎛️ Advanced settings (€100 • 10% Edge • 1X2)", expanded=False):
            c1, c2 = st.columns(2)
            cap_i = c1.number_input("💰 Capital (€)" if fr else "💰 Bankroll (€)", 10.0, 10000.0, 100.0, step=10.0)
            marge = c2.slider("🛡️ Marge (%)" if fr else "🛡️ Min Edge (%)", 0, 25, 10, step=2)
            dnb = st.toggle("🔄 Remboursé si Nul (DNB)" if fr else "🔄 Draw No Bet (DNB)", False)

        if mode == m_csv and is_c:
            if st.button("🧠 Calibrer mes IA sur ce CSV" if fr else "🧠 Calibrate AI on this CSV", type="primary", use_container_width=True):
                with st.spinner("Calibrage..." if fr else "Calibrating..."):
                    entrainer_csv(db, cdf.copy(), cap_i, marge, dnb)
                st.success("✅ Ligue CSV calibrée !" if fr else "✅ CSV league calibrated!")
                st.rerun()
            return

        noms_ia = list(algos.keys())
        fc1, fc2 = st.columns(2)
        lbl_a = fc1.selectbox("🥊 IA 1" if fr else "🥊 AI 1", noms_ia, index=4, key="du_ia_1")
        lbl_b = fc2.selectbox("🥊 IA 2" if fr else "🥊 AI 2", noms_ia, index=0, key="du_ia_2")
        code_a, code_b = algos.get(lbl_a, "V5"), algos.get(lbl_b, "V9")

        cur_j = jobs.get("active_duel")
        if isinstance(cur_j, dict) and cur_j.get("run"):
            pct = max(5, int(cur_j.get("pct", 5)))
            st.progress(pct, text=f"⏳ {'Calcul en cours' if fr else 'Running'} • {pct}% • {cur_j.get('msg', '')}")
            if st.button("⏹️ Arrêter" if fr else "⏹️ Stop", use_container_width=True):
                cur_j["stop"] = True; cur_j["run"] = False; st.rerun()
            time.sleep(1.5); st.rerun()

        if st.button(f"⚔️ {'Lancer le Duel' if fr else 'Start Duel'} ({lbl_a} vs {lbl_b})", type="primary", use_container_width=True):
            if code_a == code_b:
                st.warning("Choisis deux IA différentes." if fr else "Pick two different AI models.")
                return
            launch_duel_job(db, jobs, cdf, lig, is_all, is_c, cap_i, marge, dnb, code_a, code_b, lbl_a, lbl_b, fr)

    # --- RÉSULTATS DU DUEL (Fenêtre dédiée) ---
    if isinstance(cur_j, dict) and cur_j.get("err"):
        st.error(f"⚠️ {'Erreur Duel' if fr else 'Duel Error'} : {cur_j['err']}")
    if isinstance(cur_j, dict) and isinstance(cur_j.get("res"), dict):
        st.session_state["last_duel_res"] = cur_j["res"]

    du = st.session_state.get("last_duel_res")
    if isinstance(du, dict):
        with st.container(border=True):
            diff_e = round(du["cb"] - du["ca"], 2)
            win_txt = (f"{du['lb']} gagne ({diff_e:+.2f} €)" if diff_e > 0 else (f"{du['la']} gagne ({-diff_e:+.2f} €)" if diff_e < 0 else "🤝 Égalité")) if fr else (f"{du['lb']} wins ({diff_e:+.2f} €)" if diff_e > 0 else (f"{du['la']} wins ({-diff_e:+.2f} €)" if diff_e < 0 else "🤝 Exact tie"))
            st.markdown(f'<div class="card-title">🥊 Verdict ({du["lig"]}) — {win_txt}</div>', unsafe_allow_html=True)
            st.markdown(f"• **{du['la']} :** **{du['ca']:.2f} €** (`{du['ra']:+.1f}%` • {du['pa']}p)\n• **{du['lb']} :** **{du['cb']:.2f} €** (`{du['rb']:+.1f}%` • {du['pb']}p)")
            if isinstance(du.get("chart"), dict) and du["chart"]:
                render_duel_svg(du["chart"])

def selftest(db: dict, user: str, fr: bool):
    return ("📊 SelfTest Backtest" if fr else "📊 Backtest SelfTest", isinstance(db.get("_v4_meta", {}), dict) and len(LIGUES_EU) >= 8, f"{len(LIGUES_EU)} ligues EU")
    

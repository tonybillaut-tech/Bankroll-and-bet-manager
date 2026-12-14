import streamlit as st
from moteur import CHAMPIONNATS
from bt_duel import launch_duel_job
from bt_chart import render_duel_svg
from bt_core import entrainer_csv

def _pick(t, opts, k):
    if k not in st.session_state or st.session_state[k] not in opts:
        st.session_state[k] = next(iter(opts))
    with st.expander(f"{t} : {st.session_state[k]}", expanded=False):
        for i, op in enumerate(opts):
            if st.button(op, key=f"b_{k}_{i}", type="primary" if st.session_state[k] == op else "secondary", use_container_width=True):
                st.session_state[k] = op
                st.rerun()
    return st.session_state[k]

@st.fragment(run_every=1.5)
def _poll_duel_progress(jobs: dict, fr: bool):
    cur_j = jobs.get("active_duel")
    if isinstance(cur_j, dict) and cur_j.get("run"):
        st.session_state["_duel_was_running"] = True
        pct = max(5, int(cur_j.get("pct", 5)))
        st.progress(pct, text=f"⏳ {'Calcul en cours' if fr else 'Running'} • {pct}% • {cur_j.get('msg', '')}")
        if st.button("⏹️ Arrêter" if fr else "⏹️ Stop", key="btn_stop_duel_frag", use_container_width=True):
            cur_j["stop"] = True
            cur_j["run"] = False
            st.session_state["_duel_was_running"] = False
            st.rerun()
    elif st.session_state.pop("_duel_was_running", False):
        st.rerun()

def render_arena(db: dict, jobs: dict, cdf, has_c: bool, mode: str, m_csv: str, fr: bool):
    algos = {
        "🧬 V9 Genesis": "V9",
        "🌌 V8 Oracle": "V8",
        "👑 V7 Apex": "V7",
        "⚛️ V6 Quant": "V6",
        "🦖 V5 Darwin": "V5",
        "🤖 V4 Méta-IA" if fr else "🤖 V4 Meta-AI": "V4",
        "🧬 V3 Dixon": "V3",
        "⚡ V2 Poisson": "V2",
        "🧬 Tony (v2)": "TONY2",
        "📐 Tony (v1)": "TONY",
    }
    with st.container(border=True):
        st.markdown(f"**{'⚙️ Configuration de la simulation' if fr else '⚙️ Simulation Setup'}**")
        c_opt, eu_opt = ("📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)"), ("🌍 Portefeuille EU (Top 8 ligues)" if fr else "🌍 EU Portfolio (Top 8 leagues)")
        lig = _pick("🏟️ Cible" if fr else "🏟️ Target", ([c_opt] if has_c else []) + [eu_opt] + list(CHAMPIONNATS.keys()), "bt_lig")
        is_all, is_c = lig.startswith("🌍"), lig.startswith("📂")

        with st.expander("🎛️ Paramètres avancés (100€ • Marge 10% • 1N2)" if fr else "🎛️ Advanced settings (€100 • 10% Edge • 1X2)", expanded=False):
            c1, c2 = st.columns(2)
            cap_i = c1.number_input("💰 Capital (€)" if fr else "💰 Bankroll (€)", 10.0, 10000.0, 100.0, step=10.0)
            marge = c2.slider("🛡️ Marge min (%)" if fr else "🛡️ Min Edge (%)", 0, 25, 10, step=2)
            dnb = st.toggle("🔄 Remboursé si Nul" if fr else "🔄 Draw No Bet (DNB)", False)

        if mode == m_csv and is_c:
            if st.button("🧠 Calibrer mes IA sur ces données" if fr else "🧠 Calibrate AI on this CSV", type="primary", use_container_width=True):
                with st.spinner("Calibrage..." if fr else "Calibrating..."): entrainer_csv(db, cdf.copy(), cap_i, marge, dnb)
                st.success("✅ Ligue personnalisée calibrée !" if fr else "✅ CSV league calibrated!"); st.rerun()
            return

        noms_ia = list(algos.keys())
        fc1, fc2 = st.columns(2)
        lbl_a = fc1.selectbox("🥊 IA 1" if fr else "🥊 AI 1", noms_ia, index=8, key="du_ia_1")
        lbl_b = fc2.selectbox("🥊 IA 2" if fr else "🥊 AI 2", noms_ia, index=9, key="du_ia_2")
        code_a, code_b = algos.get(lbl_a, "TONY2"), algos.get(lbl_b, "TONY")

        cur_j = jobs.get("active_duel")
        if isinstance(cur_j, dict) and cur_j.get("run"):
            _poll_duel_progress(jobs, fr)
        else:
            if st.button(f"⚔️ {'Lancer le Duel' if fr else 'Start Duel'} ({lbl_a} vs {lbl_b})", type="primary", use_container_width=True):
                if code_a == code_b:
                    st.warning("Choisis deux IA différentes." if fr else "Pick two different AI models.")
                    return
                st.session_state["_duel_was_running"] = True
                launch_duel_job(db, jobs, cdf, lig, is_all, is_c, cap_i, marge, dnb, code_a, code_b, lbl_a, lbl_b, fr)
                st.rerun()

    if isinstance(cur_j, dict) and cur_j.get("err"): st.error(f"⚠️ {'Erreur Duel' if fr else 'Duel Error'} : {cur_j['err']}")
    if isinstance(cur_j, dict) and isinstance(cur_j.get("res"), dict): st.session_state["last_duel_res"] = cur_j["res"]

    du = st.session_state.get("last_duel_res")
    if isinstance(du, dict):
        with st.container(border=True):
            diff_e = round(du["cb"] - du["ca"], 2)
            win_txt = (f"{du['lb']} gagne ({diff_e:+.2f} €)" if diff_e > 0 else (f"{du['la']} gagne ({-diff_e:+.2f} €)" if diff_e < 0 else "🤝 Égalité")) if fr else (f"{du['lb']} wins ({diff_e:+.2f} €)" if diff_e > 0 else (f"{du['la']} wins ({-diff_e:+.2f} €)" if diff_e < 0 else "🤝 Exact tie"))
            unit_p = "paris" if fr else "bets"
            st.markdown(f"**🥊 Verdict ({du['lig']}) — {win_txt}**")
            st.markdown(f"• **{du['la']} :** **{du['ca']:.2f} €** (`{du['ra']:+.1f}%` • {du['pa']} {unit_p})\n• **{du['lb']} :** **{du['cb']:.2f} €** (`{du['rb']:+.1f}%` • {du['pb']} {unit_p})")
            if isinstance(du.get("chart"), dict) and du["chart"]: render_duel_svg(du["chart"])
                

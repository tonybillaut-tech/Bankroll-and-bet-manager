import time
import streamlit as st
import pandas as pd
from database import load_db
from moteur import CHAMPIONNATS, get_v4_params
from bt_tournoi import render_tournoi
from bt_duel import launch_duel_job
from i18n import get_lang
try:
    from onglets.bt_core import LIGUES_EU, entrainer_csv
except ImportError:
    from bt_core import LIGUES_EU, entrainer_csv

_FLAGS = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}

@st.cache_resource
def _bg_jobs(): return {}

def _pick(t, opts, k):
    if k not in st.session_state or st.session_state[k] not in opts: st.session_state[k] = next(iter(opts))
    with st.expander(f"{t} : {st.session_state[k]}", expanded=False):
        for i, op in enumerate(opts):
            if st.button(op, key=f"b_{k}_{i}", type="primary" if st.session_state[k] == op else "secondary", use_container_width=True):
                st.session_state[k] = op; st.rerun()
    return st.session_state[k]

def _fmt_flag(s):
    txt = str(s or "—")
    for c, f in _FLAGS.items():
        if txt.startswith(f"{c} "): return f"{f}{txt[len(c):]}"
    return txt

def _dt_cols(x):
    pts = str(x.get("date", "—")).split(" ", 1)
    return next(iter(pts)), str(x.get("heure") or (pts[1] if len(pts) > 1 else "04:30 UTC"))

def _render_duel_svg(chart: dict):
    series = [(k, [float(v) for v in vals]) for k, vals in chart.items() if vals]
    if not series or len(series[0][1]) < 2: return
    all_v = [v for _, vals in series for v in vals]
    vmin, vmax = min(all_v), max(all_v)
    if vmax - vmin < 1.0: vmin -= 1.0; vmax += 1.0
    w, h, px, py = 640, 220, 44, 20
    colors = ("#38bdf8", "#fbbf24")
    lines, legs = [], []
    for idx, (lbl, vals) in enumerate(series[:2]):
        c = colors[idx]
        n = len(vals) - 1
        pts = " ".join(f"{px + (i / n) * (w - 2 * px):.1f},{py + (1.0 - (v - vmin) / (vmax - vmin)) * (h - 2 * py):.1f}" for i, v in enumerate(vals))
        lines.append(f'<polyline fill="none" stroke="{c}" stroke-width="2.6" stroke-linejoin="round" points="{pts}"/>')
        legs.append(f'<span style="color:{c};font-weight:700;margin-right:14px;">━━ {lbl} ({vals[-1]:.2f} €)</span>')
    y_mid = (vmin + vmax) / 2.0
    svg = (
        f'<div style="background:#0f172a;border:1px solid #1e293b;border-radius:10px;padding:10px;margin-top:6px;">'
        f'<div style="font-size:13px;margin-bottom:6px;">{"".join(legs)}</div>'
        f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;display:block;">'
        f'<line x1="{px}" y1="{py}" x2="{w-px}" y2="{py}" stroke="#334155" stroke-dasharray="3,3"/>'
        f'<line x1="{px}" y1="{h/2:.0f}" x2="{w-px}" y2="{h/2:.0f}" stroke="#334155" stroke-dasharray="3,3"/>'
        f'<line x1="{px}" y1="{h-py}" x2="{w-px}" y2="{h-py}" stroke="#334155" stroke-dasharray="3,3"/>'
        f'<text x="4" y="{py+4}" fill="#94a3b8" font-size="11">{vmax:.0f}€</text>'
        f'<text x="4" y="{h/2+4:.0f}" fill="#94a3b8" font-size="11">{y_mid:.0f}€</text>'
        f'<text x="4" y="{h-py}" fill="#94a3b8" font-size="11">{vmin:.0f}€</text>'
        f'{"".join(lines)}'
        f'</svg></div>'
    )
    st.markdown(svg, unsafe_allow_html=True)

def render_backtest():
    fr = (get_lang() == "fr")
    st.subheader("📊 Backtest & Arène IA" if fr else "📊 Backtest & AI Arena")
    db, jobs = load_db(), _bg_jobs()
    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65
    algos = {"🌌 V8 Oracle": "V8", "👑 V7 Apex": "V7", "⚛️ V6 Quant": "V6", "🦖 V5 Darwin": "V5", "🤖 V4 Méta-IA" if fr else "🤖 V4 Meta-AI": "V4", "🧬 V3 Dixon": "V3", "⚡ V2 Poisson": "V2"}
    m_duel, m_tour, m_top, m_csv = ("⚔️ Duel IA" if fr else "⚔️ AI Duel"), ("🏟️ Tournoi" if fr else "🏟️ Tournament"), "🏆 Top 10", "🧠 CSV"
    bt_modes = [m_duel, m_tour, m_top] + ([m_csv] if has_c else [])
    if st.session_state.get("bt_mode") not in bt_modes: st.session_state["bt_mode"] = m_duel
    mode = st.session_state["bt_mode"]
    mcols = st.columns(len(bt_modes))
    for mi, m_lbl in enumerate(bt_modes):
        if mcols[mi].button(m_lbl, key=f"btm_{mi}", type="primary" if mode == m_lbl else "secondary", use_container_width=True):
            st.session_state["bt_mode"] = m_lbl; st.rerun()

    if mode == m_top:
        rows, col_lig = [], ("Ligue" if fr else "League")
        for n, c in CHAMPIONNATS.items():
            p = get_v4_params(db, c)
            v4, v5, v6, v7, v8 = round(float(p.get("roi_bt", 0)), 1), p.get("darwin_roi"), p.get("quant_roi"), p.get("apex_roi"), p.get("oracle_roi")
            _, lead = max([(v4, "🤖 V4")] + [(float(x), lb) for x, lb in ((v5, "🦖 V5"), (v6, "⚛️ V6"), (v7, "👑 V7"), (v8, "🌌 V8")) if x is not None])
            rows.append({col_lig: n, "Leader": lead, "🤖 V4": v4, "🦖 V5": v5, "⚛️ V6": v6, "👑 V7": v7, "🌌 V8": v8})
        df_top = pd.DataFrame(rows).sort_values("🌌 V8", ascending=False, na_position="last")
        podium = sorted([(round(float(df_top[k].dropna().mean()), 1) if df_top[k].notna().any() else 0.0, k) for k in ("🤖 V4", "🦖 V5", "⚛️ V6", "👑 V7", "🌌 V8")], reverse=True)[:3]
        for col, med, (val, nom) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium): col.metric(f"{med} {nom}", f"{val:+.1f}%")
        st.dataframe(df_top, use_container_width=True, hide_index=True)
        t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
        with st.expander("🧬 Journal Auto-Trains (04h30)" if fr else "🧬 Nightly Auto-Train Logs", expanded=False):
            if isinstance(t_logs, list) and t_logs:
                st.dataframe(pd.DataFrame([{"Date": _dt_cols(x)[0], ("Heure" if fr else "Time"): _dt_cols(x)[1], ("Durée" if fr else "Duration"): str(x.get("duree", "—"))} for x in t_logs]), use_container_width=True, hide_index=True)
                if st.button("📋 Rapport dernier cycle" if fr else "📋 Last cycle report", key="btn_rep_at", use_container_width=True):
                    st.session_state["show_at_rep"] = not st.session_state.get("show_at_rep", False)
                if st.session_state.get("show_at_rep", False):
                    cur = next(iter(t_logs)); dc, hc = _dt_cols(cur)
                    st.info(f"**📋 {dc} • {hc}** — {cur.get('ligues', '19/19')} • 🦖 **{float(cur.get('v5', 0)):+.1f}%** • ⚛️ **{float(cur.get('v6', 0)):+.1f}%** • 👑 **{float(cur.get('v7', 0)):+.1f}%** • 🌌 **{float(cur.get('v8', 0)):+.1f}%** • Top : {_fmt_flag(cur.get('top', '—'))}")
        return

    if mode == m_tour:
        render_tournoi(db, jobs); return

    c_opt = "📂 Ligue Perso (CSV)" if fr else "📂 Custom League (CSV)"
    eu_opt = "🌍 Portefeuille EU (Top 8 ligues)" if fr else "🌍 EU Portfolio (Top 8 leagues)"
    lig = _pick("🏟️ Cible" if fr else "🏟️ Target", ([c_opt] if has_c else []) + [eu_opt] + list(CHAMPIONNATS.keys()), "bt_lig")
    is_all, is_c = lig.startswith("🌍"), lig.startswith("📂")
    with st.expander("⚙️ Paramètres (100€ • Marge 10% • 1N2)" if fr else "⚙️ Parameters (€100 • 10% Edge • 1X2)", expanded=False):
        c1, c2 = st.columns(2)
        cap_i = c1.number_input("💰 Capital (€)" if fr else "💰 Bankroll (€)", 10.0, 10000.0, 100.0, step=10.0)
        marge = c2.slider("🛡️ Marge (%)" if fr else "🛡️ Min Edge (%)", 0, 25, 10, step=2)
        dnb = st.toggle("🔄 Remboursé si Nul (DNB)" if fr else "🔄 Draw No Bet (DNB)", False)

    if mode == m_csv and is_c:
        if st.button("🧠 Calibrer mes IA sur ce CSV" if fr else "🧠 Calibrate AI on this CSV", type="primary", use_container_width=True):
            with st.spinner("Calibrage..." if fr else "Calibrating..."): entrainer_csv(db, cdf.copy(), cap_i, marge, dnb)
            st.success("✅ Ligue CSV calibrée !" if fr else "✅ CSV league calibrated!"); st.rerun()
        return

    noms_ia = list(algos.keys())
    fc1, fc2 = st.columns(2)
    lbl_a = fc1.selectbox("🥊 IA 1" if fr else "🥊 AI 1", noms_ia, index=3, key="du_ia_1")
    lbl_b = fc2.selectbox("🥊 IA 2" if fr else "🥊 AI 2", noms_ia, index=0, key="du_ia_2")
    if lbl_a not in algos: lbl_a = noms_ia[3]
    if lbl_b not in algos: lbl_b = noms_ia[0]
    code_a, code_b = algos[lbl_a], algos[lbl_b]

    cur_j = jobs.get("active_duel")
    if isinstance(cur_j, dict) and cur_j.get("run"):
        pct = max(5, int(cur_j.get("pct", 5)))
        st.progress(pct, text=f"⏳ {'Calcul en cours' if fr else 'Running'} • {pct}% • {cur_j.get('msg', '')}")
        if st.button("⏹️ Arrêter" if fr else "⏹️ Stop", use_container_width=True): cur_j["stop"] = True; cur_j["run"] = False; st.rerun()
        time.sleep(1.5); st.rerun()

    if st.button(f"⚔️ {'Lancer le Duel' if fr else 'Start Duel'} ({lbl_a} vs {lbl_b})", type="primary", use_container_width=True):
        if code_a == code_b: st.warning("Choisis deux IA différentes." if fr else "Pick two different AI models."); return
        launch_duel_job(db, jobs, cdf, lig, is_all, is_c, cap_i, marge, dnb, code_a, code_b, lbl_a, lbl_b, fr)

    if isinstance(cur_j, dict) and cur_j.get("err"): st.error(f"⚠️ {'Erreur Duel' if fr else 'Duel Error'} : {cur_j['err']}")
    if isinstance(cur_j, dict) and isinstance(cur_j.get("res"), dict):
        st.session_state["last_duel_res"] = cur_j["res"]
    du = st.session_state.get("last_duel_res")
    if isinstance(du, dict):
        diff_e = round(du["cb"] - du["ca"], 2)
        win_txt = (f"{du['lb']} gagne ({diff_e:+.2f} €)" if diff_e > 0 else (f"{du['la']} gagne ({-diff_e:+.2f} €)" if diff_e < 0 else "🤝 Égalité")) if fr else (f"{du['lb']} wins ({diff_e:+.2f} €)" if diff_e > 0 else (f"{du['la']} wins ({-diff_e:+.2f} €)" if diff_e < 0 else "🤝 Exact tie"))
        st.info(f"**🥊 Verdict ({du['lig']}) — {win_txt}**\n\n• **{du['la']} :** **{du['ca']:.2f} €** (`{du['ra']:+.1f}%` • {du['pa']}p)\n• **{du['lb']} :** **{du['cb']:.2f} €** (`{du['rb']:+.1f}%` • {du['pb']}p)")
        if isinstance(du.get("chart"), dict) and du["chart"]:
            _render_duel_svg(du["chart"])

def selftest(db: dict, user: str, fr: bool):
            

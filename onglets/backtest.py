import threading, time
import streamlit as st
import pandas as pd
import altair as alt
from database import load_db
from moteur import CHAMPIONNATS, get_v4_params
from bt_tournoi import render_tournoi
from i18n import get_lang
try:
    from onglets.bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide, entrainer_csv
except ImportError:
    from bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide, entrainer_csv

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

def render_backtest():
    fr = (get_lang() == "fr")
    st.subheader("📊 Backtest & Arène IA" if fr else "📊 Backtest & AI Arena")
    db, jobs = load_db(), _bg_jobs()
    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65

    algos = (
        {"🌌 V8 Oracle": "V8", "👑 V7 Apex": "V7", "⚛️ V6 Quant": "V6", "🦖 V5 Darwin": "V5", "🤖 V4 Méta-IA": "V4", "🧬 V3 Dixon": "V3", "⚡ V2 Poisson": "V2"}
        if fr else
        {"🌌 V8 Oracle": "V8", "👑 V7 Apex": "V7", "⚛️ V6 Quant": "V6", "🦖 V5 Darwin": "V5", "🤖 V4 Meta-AI": "V4", "🧬 V3 Dixon": "V3", "⚡ V2 Poisson": "V2"}
    )

    m_duel = "⚔️ Duel IA" if fr else "⚔️ AI Duel"
    m_tour = "🏟️ Tournoi" if fr else "🏟️ Tournament"
    m_top = "🏆 Top 10"
    m_csv = "🧠 CSV"
    bt_modes = [m_duel, m_tour, m_top] + ([m_csv] if has_c else [])
    if st.session_state.get("bt_mode") not in bt_modes: st.session_state["bt_mode"] = m_duel
    mode = st.session_state["bt_mode"]
    mcols = st.columns(len(bt_modes))
    for mi, m_lbl in enumerate(bt_modes):
        if mcols[mi].button(m_lbl, key=f"btm_{mi}", type="primary" if mode == m_lbl else "secondary", use_container_width=True):
            st.session_state["bt_mode"] = m_lbl; st.rerun()

    if mode == m_top:
        rows = []
        col_lig = "Ligue" if fr else "League"
        for n, c in CHAMPIONNATS.items():
            p = get_v4_params(db, c)
            v4, v5, v6, v7, v8 = round(float(p.get("roi_bt", 0)), 1), p.get("darwin_roi"), p.get("quant_roi"), p.get("apex_roi"), p.get("oracle_roi")
            _, lead = max([(v4, "🤖 V4")] + [(float(x), lb) for x, lb in ((v5, "🦖 V5"), (v6, "⚛️ V6"), (v7, "👑 V7"), (v8, "🌌 V8")) if x is not None])
            rows.append({col_lig: n, "Leader": lead, "🤖 V4": v4, "🦖 V5": v5, "⚛️ V6": v6, "👑 V7": v7, "🌌 V8": v8})
        df_top = pd.DataFrame(rows).sort_values("🌌 V8", ascending=False, na_position="last")
        podium = sorted([(round(float(df_top[k].dropna().mean()), 1) if df_top[k].notna().any() else 0.0, k) for k in ("🤖 V4", "🦖 V5", "⚛️ V6", "👑 V7", "🌌 V8")], reverse=True)[:3]
        st.write("")
        for col, med, (val, nom) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium): col.metric(f"{med} {nom}", f"{val:+.1f}%")
        st.dataframe(df_top, use_container_width=True, hide_index=True)

        t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
        with st.expander("🧬 Journal des Auto-Trains Nocturnes (04h30)" if fr else "🧬 Nightly Auto-Train Logs (04:30 UTC)", expanded=False):
            if isinstance(t_logs, list) and t_logs:
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Date": _dt_cols(x)[0],
                            ("Heure" if fr else "Time"): _dt_cols(x)[1],
                            ("Durée" if fr else "Duration"): str(x.get("duree", "—")),
                        }
                        for x in t_logs
                    ]),
                    use_container_width=True,
                    hide_index=True
                )
                if st.button("📋 Rapport complet du dernier cycle" if fr else "📋 Full report of last cycle", key="btn_rep_at", use_container_width=True):
                    st.session_state["show_at_rep"] = not st.session_state.get("show_at_rep", False)
                if st.session_state.get("show_at_rep", False):
                    cur = next(iter(t_logs))
                    dc, hc = _dt_cols(cur)
                    v5_v, v6_v, v7_v, v8_v = float(cur.get("v5", 0)), float(cur.get("v6", 0)), float(cur.get("v7", 0)), float(cur.get("v8", 0))
                    if fr:
                        st.info(f"**📋 Rapport — {dc} à {hc}**\n\n• **Ligues :** {cur.get('ligues', '19/19')} • **Records :** {int(cur.get('records', 0))}\n• **Moyennes :** 🦖 V5 **{v5_v:+.1f}%** • ⚛️ V6 **{v6_v:+.1f}%** • 👑 V7 **{v7_v:+.1f}%** • 🌌 V8 **{v8_v:+.1f}%**\n• **Top Ligue :** {_fmt_flag(cur.get('top', '—'))}")
                    else:
                        st.info(f"**📋 Report — {dc} at {hc}**\n\n• **Leagues:** {cur.get('ligues', '19/19')} • **Records:** {int(cur.get('records', 0))}\n• **Averages:** 🦖 V5 **{v5_v:+.1f}%** • ⚛️ V6 **{v6_v:+.1f}%** • 👑 V7 **{v7_v:+.1f}%** • 🌌 V8 **{v8_v:+.1f}%**\n• **Top League:** {_fmt_flag(cur.get('top', '—'))}")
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
        if st.button("🧠 Calibrer mes IA sur ce CSV" if fr else "🧠 Calibrate AI models on this CSV", type="primary", use_container_width=True):
            with st.spinner("Calibrage en cours (~5 sec)..." if fr else "Calibrating (~5 sec)..."): entrainer_csv(db, cdf.copy(), cap_i, marge, dnb)
            st.success("✅ Ligue CSV calibrée !" if fr else "✅ CSV league calibrated!"); st.rerun()
        return

    noms_ia = list(algos.keys())
    fc1, fc2 = st.columns(2)
    lbl_a = fc1.selectbox("🥊 IA 1" if fr else "🥊 AI 1", noms_ia, index=3, key="du_ia_1")
    lbl_b = fc2.selectbox("🥊 IA 2" if fr else "🥊 AI 2", noms_ia, index=0, key="du_ia_2")
    code_a, code_b = algos[lbl_a], algos[lbl_b]

    cur_j = jobs.get("active_duel")
    if isinstance(cur_j, dict) and cur_j.get("run"):
        pct = max(5, int(cur_j.get("pct", 5)))
        st.progress(pct, text=f"⏳ {'Arrière-plan actif (navigation libre)' if fr else 'Running in background (free navigation)'} • {pct}% • {cur_j.get('msg', '')}")
        if st.button("⏹️ Arrêter le calcul" if fr else "⏹️ Stop simulation", use_container_width=True): cur_j["stop"] = True; cur_j["run"] = False; st.rerun()
        time.sleep(1.5); st.rerun()

    if st.button(f"⚔️ {'Lancer le Duel' if fr else 'Start Duel'} ({lbl_a} vs {lbl_b})", type="primary", use_container_width=True):
        if code_a == code_b: st.warning("Choisis deux IA différentes." if fr else "Please pick two different AI models."); return
        cibles = LIGUES_EU[:8] if is_all else [lig]
        with st.spinner("Chargement..." if fr else "Loading..."):
            pack_d = [(nl, cdf.copy() if is_c else fetch_odds_df(CHAMPIONNATS.get(nl)), get_v4_params(db, "CUSTOM_CSV" if is_c else CHAMPIONNATS.get(nl))) for nl in cibles]
        j = {"run": True, "stop": False, "pct": 5, "msg": "Démarrage..." if fr else "Starting...", "res": None, "err": None}
        jobs["active_duel"] = j
        def _bg_worker():
            try:
                cl_cap = cap_i / len(pack_d)
                tot_c, tot_p, h_all = {code_a: 0.0, code_b: 0.0}, {code_a: 0, code_b: 0}, {code_a: [], code_b: []}
                for idx_l, (nl, dfw, cfg) in enumerate(pack_d):
                    if j.get("stop"): return
                    if len(dfw) >= 65:
                        def _upd(frac, i_b=idx_l, nom_l=nl):
                            if not j.get("stop"): j.update(pct=min(99, max(5, int(((i_b + frac) / len(pack_d)) * 95) + 5)), msg=nom_l)
                        out = simuler_duel_rapide(dfw, cl_cap, marge, dnb, (code_a, code_b), cfg, on_step=_upd)
                        for k in (code_a, code_b): tot_c[k] += out[k][0]; tot_p[k] += out[k][2]; h_all[k].append(out[k][3])
                if not j.get("stop"):
                    ml = min((len(x) for l in h_all.values() for x in l if len(x) > 0), default=0)
                    j["res"] = {"lig": lig, "la": lbl_a, "lb": lbl_b, "ca": round(tot_c[code_a], 2), "ra": round(((tot_c[code_a] - cap_i) / cap_i) * 100, 1), "pa": tot_p[code_a], "cb": round(tot_c[code_b], 2), "rb": round(((tot_c[code_b] - cap_i) / cap_i) * 100, 1), "pb": tot_p[code_b], "chart": {lbl_a: [round(sum(z), 2) for z in zip(*[x[-ml:] for x in h_all[code_a] if len(x) >= ml])], lbl_b: [round(sum(z), 2) for z in zip(*[x[-ml:] for x in h_all[code_b] if len(x) >= ml])]} if ml > 0 else None}
                    

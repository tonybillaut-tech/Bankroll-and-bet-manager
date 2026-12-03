import threading, time
import streamlit as st
import pandas as pd
import altair as alt
from database import load_db
from moteur import CHAMPIONNATS, get_v4_params
from bt_tournoi import render_tournoi
try:
    from onglets.bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide, entrainer_csv
except ImportError:
    from bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide, entrainer_csv

_FLAGS = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}
_ALGOS = {"🌌 V8 Oracle": "V8", "👑 V7 Apex": "V7", "⚛️ V6 Quant": "V6", "🦖 V5 Darwin": "V5", "🤖 V4 Méta-IA": "V4", "🧬 V3 Dixon": "V3", "⚡ V2 Poisson": "V2"}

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
    st.subheader("📊 Backtest & Arène IA")
    db, jobs = load_db(), _bg_jobs()
    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65

    bt_modes = ["⚔️ Duel IA", "🏟️ Tournoi", "🏆 Top 10"] + (["🧠 CSV"] if has_c else [])
    if st.session_state.get("bt_mode") not in bt_modes: st.session_state["bt_mode"] = "⚔️ Duel IA"
    mode = st.session_state["bt_mode"]
    mcols = st.columns(len(bt_modes))
    for mi, m_lbl in enumerate(bt_modes):
        if mcols[mi].button(m_lbl, key=f"btm_{mi}", type="primary" if mode == m_lbl else "secondary", use_container_width=True):
            st.session_state["bt_mode"] = m_lbl; st.rerun()

    if mode == "🏆 Top 10":
        rows = []
        for n, c in CHAMPIONNATS.items():
            p = get_v4_params(db, c)
            v4, v5, v6, v7, v8 = round(float(p.get("roi_bt", 0)), 1), p.get("darwin_roi"), p.get("quant_roi"), p.get("apex_roi"), p.get("oracle_roi")
            _, lead = max([(v4, "🤖 V4")] + [(float(x), lb) for x, lb in ((v5, "🦖 V5"), (v6, "⚛️ V6"), (v7, "👑 V7"), (v8, "🌌 V8")) if x is not None])
            rows.append({"Ligue": n, "Leader": lead, "🤖 V4": v4, "🦖 V5": v5, "⚛️ V6": v6, "👑 V7": v7, "🌌 V8": v8})
        df_top = pd.DataFrame(rows).sort_values("🌌 V8", ascending=False, na_position="last")
        podium = sorted([(round(float(df_top[k].dropna().mean()), 1) if df_top[k].notna().any() else 0.0, k) for k in ("🤖 V4", "🦖 V5", "⚛️ V6", "👑 V7", "🌌 V8")], reverse=True)[:3]
        st.write("")
        for col, med, (val, nom) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium): col.metric(f"{med} {nom}", f"{val:+.1f}%")
        st.dataframe(df_top, use_container_width=True, hide_index=True)

        t_logs = db.get("_v4_meta", {}).get("_train_logs") if isinstance(db, dict) else None
        with st.expander("🧬 Journal des Auto-Trains Nocturnes (04h30)", expanded=False):
            if isinstance(t_logs, list) and t_logs:
                st.dataframe(pd.DataFrame([{"Date": _dt_cols(x)[0], "Heure": _dt_cols(x)[1], "Durée": str(x.get("duree", "—"))} for x in t_logs]), use_container_width=True, hide_index=True)
                if st.button("📋 Rapport complet du dernier cycle", key="btn_rep_at", use_container_width=True):
                    st.session_state["show_at_rep"] = not st.session_state.get("show_at_rep", False)
                if st.session_state.get("show_at_rep", False):
                    cur = next(iter(t_logs))
                    dc, hc = _dt_cols(cur)
                    v5_v, v6_v, v7_v, v8_v = float(cur.get("v5", 0)), float(cur.get("v6", 0)), float(cur.get("v7", 0)), float(cur.get("v8", 0))
                    st.info(f"**📋 Rapport — {dc} à {hc}**\n\n• **Ligues :** {cur.get('ligues', '19/19')} • **Records :** {int(cur.get('records', 0))}\n• **Moyennes :** 🦖 V5 **{v5_v:+.1f}%** • ⚛️ V6 **{v6_v:+.1f}%** • 👑 V7 **{v7_v:+.1f}%** • 🌌 V8 **{v8_v:+.1f}%**\n• **Top Ligue :** {_fmt_flag(cur.get('top', '—'))}")
        return

    if mode == "🏟️ Tournoi":
        render_tournoi(db, jobs); return

    lig = _pick("🏟️ Cible", (["📂 Ligue Perso (CSV)"] if has_c else []) + ["🌍 Portefeuille EU (Top 8 ligues)"] + list(CHAMPIONNATS.keys()), "bt_lig")
    is_all, is_c = lig.startswith("🌍"), lig.startswith("📂")
    with st.expander("⚙️ Paramètres (100€ • Marge 10% • 1N2)", expanded=False):
        c1, c2 = st.columns(2)
        cap_i, marge, dnb = c1.number_input("💰 Capital (€)", 10.0, 10000.0, 100.0, step=10.0), c2.slider("🛡️ Marge (%)", 0, 25, 10, step=2), st.toggle("🔄 Remboursé si Nul (DNB)", False)

    if mode == "🧠 CSV" and is_c:
        if st.button("🧠 Calibrer mes IA sur ce CSV", type="primary", use_container_width=True):
            with st.spinner("Calibrage en cours (~5 sec)..."): entrainer_csv(db, cdf.copy(), cap_i, marge, dnb)
            st.success("✅ Ligue CSV calibrée !"); st.rerun()
        return

    noms_ia = list(_ALGOS.keys())
    fc1, fc2 = st.columns(2)
    lbl_a = fc1.selectbox("🥊 IA 1", noms_ia, index=3, key="du_ia_1")
    lbl_b = fc2.selectbox("🥊 IA 2", noms_ia, index=0, key="du_ia_2")
    code_a, code_b = _ALGOS[lbl_a], _ALGOS[lbl_b]

    cur_j = jobs.get("active_duel")
    if isinstance(cur_j, dict) and cur_j.get("run"):
        pct = max(5, int(cur_j.get("pct", 5)))
        st.progress(pct, text=f"⏳ Arrière-plan actif (navigation libre) • {pct}% • {cur_j.get('msg', '')}")
        if st.button("⏹️ Arrêter le calcul", use_container_width=True): cur_j["stop"] = True; cur_j["run"] = False; st.rerun()
        time.sleep(1.5); st.rerun()

    if st.button(f"⚔️ Lancer le Duel ({lbl_a} vs {lbl_b})", type="primary", use_container_width=True):
        if code_a == code_b: st.warning("Choisis deux IA différentes."); return
        cibles = LIGUES_EU[:8] if is_all else [lig]
        with st.spinner("Chargement..."):
            pack_d = [(nl, cdf.copy() if is_c else fetch_odds_df(CHAMPIONNATS.get(nl)), get_v4_params(db, "CUSTOM_CSV" if is_c else CHAMPIONNATS.get(nl))) for nl in cibles]
        j = {"run": True, "stop": False, "pct": 5, "msg": "Démarrage...", "res": None, "err": None}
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
            except Exception as ex: j["err"] = str(ex)
            finally: j.update(run=False, pct=100, msg="✅ Terminé !")
        threading.Thread(target=_bg_worker, daemon=True).start(); st.rerun()

    if isinstance(cur_j, dict) and cur_j.get("err"): st.error(f"⚠️ Erreur Duel : {cur_j['err']}")
    du = cur_j.get("res") if isinstance(cur_j, dict) else None
    if isinstance(du, dict):
        diff_e = round(du["cb"] - du["ca"], 2)
        win_txt = f"{du['lb']} gagne ({diff_e:+.2f} €)" if diff_e > 0 else (f"{du['la']} gagne ({-diff_e:+.2f} €)" if diff_e < 0 else "🤝 Égalité parfaite")
        st.info(f"**🥊 Verdict ({du['lig']}) — {win_txt}**\n\n• **{du['la']} :** **{du['ca']:.2f} €** (`{du['ra']:+.1f}%` sur {du['pa']} paris)\n• **{du['lb']} :** **{du['cb']:.2f} €** (`{du['rb']:+.1f}%` sur {du['pb']} paris)")
        c1, c2 = st.columns(2)
        c1.metric(du["la"], f"{du['ca']:.2f} €", delta=f"{du['ra']:+.1f}% ({du['pa']}p)")
        c2.metric(du["lb"], f"{du['cb']:.2f} €", delta=f"{du['rb']:+.1f}% ({du['pb']}p)")
        if du.get("chart"):
            df_c = pd.DataFrame(du["chart"]).reset_index().melt("index", var_name="IA", value_name="Capital (€)")
            ch = alt.Chart(df_c).mark_line(strokeWidth=2.5).encode(
                x=alt.X("index:Q", title="Matchs simulés"),
                y=alt.Y("Capital (€):Q", scale=alt.Scale(zero=False)),
                color=alt.Color("IA:N", scale=alt.Scale(range=["#FF9100", "#00E5FF"]), legend=alt.Legend(orient="bottom", title=None))
            ).properties(height=260).configure_view(strokeWidth=0)
            st.altair_chart(ch, use_container_width=True)
                    

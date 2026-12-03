import threading, time
import streamlit as st
import pandas as pd
import altair as alt
from database import load_db
from moteur import CHAMPIONNATS, get_v4_params
try:
    from onglets.bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide, entrainer_csv
except ImportError:
    from bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide, entrainer_csv

_FLAGS = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}
_ALGOS = {"🌌 V8 Oracle": "V8", "👑 V7 Apex": "V7", "⚛️ V6 Quant": "V6", "🦖 V5 Darwin": "V5", "🤖 V4 Méta-IA": "V4", "🧬 V3 Dixon": "V3", "⚡ V2 Poisson": "V2"}
_TOUR_IA = (("🌌 V8 Oracle", "V8"), ("👑 V7 Apex", "V7"), ("⚛️ V6 Quant", "V6"), ("🦖 V5 Darwin", "V5"))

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
        st.caption("🏆 Championnat sur **8 grandes ligues EU** (100 €/ligue) : **3 pts** 1er, **2 pts** 2e, **1 pt** 3e *(si rentable > 100 €)*.")
        tj = jobs.get("tournoi_ia")
        if isinstance(tj, dict) and tj.get("run"):
            pct = max(5, int(tj.get("pct", 5)))
            st.progress(pct, text=f"🏟️ Tournoi en arrière-plan • {pct}% • {tj.get('msg', '')}")
            if st.button("⏹️ Arrêter le Tournoi", use_container_width=True): tj["stop"] = True; tj["run"] = False; st.rerun()
            time.sleep(1.5); st.rerun()
        if st.button("🚀 Lancer le Grand Tournoi des 4 Champions", type="primary", use_container_width=True):
            j = {"run": True, "stop": False, "pct": 5, "msg": "Démarrage...", "res": None}
            jobs["tournoi_ia"] = j
            sdb = dict(db)
            def _t_work():
                try:
                    cibles = LIGUES_EU[:8]
                    pts, wins, cap_t, det = {c: 0 for _, c in _TOUR_IA}, {c: 0 for _, c in _TOUR_IA}, {c: 0.0 for _, c in _TOUR_IA}, []
                    for idx_l, nl in enumerate(cibles):
                        if j.get("stop"): return
                        cl = CHAMPIONNATS.get(nl)
                        dfw, cfg = fetch_odds_df(cl), get_v4_params(sdb, cl)
                        if len(dfw) >= 65:
                            def _upd(frac, ib=idx_l, nom_l=nl):
                                if not j.get("stop"): j.update(pct=min(99, max(5, int(((ib + frac) / len(cibles)) * 95) + 5)), msg=f"J{ib+1}/8 • {nom_l}")
                            out = simuler_duel_rapide(dfw, 100.0, 10, False, tuple(c for _, c in _TOUR_IA), cfg, on_step=_upd)
                            rk = sorted([(out[c][0], c) for _, c in _TOUR_IA], reverse=True)
                            for pos, (cf_v, cd) in enumerate(rk):
                                cap_t[cd] += cf_v
                                if cf_v > 100.0 and pos < 3:
                                    pts[cd] += (3 - pos)
                                    if pos == 0: wins[cd] += 1
                            top_lbl = next(lb for lb, cd in _TOUR_IA if cd == rk[0][1])
                            det.append({"Journée": nl, "Vainqueur": f"{top_lbl} ({rk[0][0]:.1f} €)"})
                    if not j.get("stop"):
                        tbl = sorted([{"IA": lb, "Pts": pts[cd], "🏆": wins[cd], "Capital (€)": round(cap_t[cd], 2), "ROI (%)": round(((cap_t[cd] - 800.0) / 800.0) * 100, 1)} for lb, cd in _TOUR_IA], key=lambda x: (x["Pts"], x["Capital (€)"]), reverse=True)
                        for r_i, row_t in enumerate(tbl): row_t["Rang"] = ("🥇", "🥈", "🥉", "4e")[r_i]
                        j["res"] = {"tbl": tbl, "det": det}
                finally: j.update(run=False, pct=100, msg="✅ Tournoi terminé !")
            threading.Thread(target=_t_work, daemon=True).start(); st.rerun()
        tr = tj.get("res") if isinstance(tj, dict) else None
        if isinstance(tr, dict):
            st.success(f"🏆 **Champion du Tournoi : {tr['tbl'][0]['IA']}** ({tr['tbl'][0]['Pts']} pts • {tr['tbl'][0]['Capital (€)']:.2f} €)")
            df_tr = pd.DataFrame(tr["tbl"])[["Rang", "IA", "Pts", "🏆", "Capital (€)", "ROI (%)"]]
            st.dataframe(df_tr, use_container_width=True, hide_index=True)
            with st.expander("📋 Détail des 8 journées (ligues)", expanded=False):
                st.dataframe(pd.DataFrame(tr["det"]), use_container_width=True, hide_index=True)
        return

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
        j = {"run": True, "stop": False, "pct": 5, "msg": "Démarrage...", "res": None}
        

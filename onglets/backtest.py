import threading, time
import streamlit as st
import pandas as pd
import requests
from database import load_db, SUPABASE_URL, _sb_headers
from moteur import CHAMPIONNATS, get_v4_params
try:
    from onglets.bt_core import LIGUES_EU, fetch_odds_df, simuler_df, entrainer_ligue
except ImportError:
    from bt_core import LIGUES_EU, fetch_odds_df, simuler_df, entrainer_ligue

_FLAGS = {next(iter(v)): next(iter(k.split())) for k, v in CHAMPIONNATS.items()}

@st.cache_resource
def _bg(): return {}

class _JobBar:
    def __init__(self, j, b=0, s=100): self.j, self.b, self.s = j, b, s
    def progress(self, p, text=""): self.j.update(pct=self.b + int((p / 100) * self.s), msg=text or self.j.get("msg", ""))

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
    db, tasks = load_db(), _bg()
    bt_modes = ["⚔️ Duel IA", "🧠 Entraîner", "🏆 Top 10"]
    if st.session_state.get("bt_mode") not in bt_modes: st.session_state["bt_mode"] = "⚔️ Duel IA"
    mode = st.session_state["bt_mode"]
    mcols = st.columns(3)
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

    cdf = st.session_state.get("custom_df")
    has_c = isinstance(cdf, pd.DataFrame) and len(cdf) >= 65
    lig = _pick("🏟️ Cible", (["📂 Ligue Perso (CSV)"] if has_c else []) + ["🌍 Toutes les ligues (Portefeuille EU)"] + list(CHAMPIONNATS.keys()), "bt_lig")
    is_all, is_c = lig.startswith("🌍"), lig.startswith("📂")
    with st.expander("⚙️ Paramètres (100€ • Marge 10% • 1N2)", expanded=False):
        c1, c2 = st.columns(2)
        cap_i, marge, dnb = c1.number_input("💰 Capital (€)", 10.0, 10000.0, 100.0, step=10.0), c2.slider("🛡️ Marge (%)", 0, 25, 10, step=2), st.toggle("🔄 Remboursé si Nul (DNB)", False)

    fd = None if (is_all or is_c) else CHAMPIONNATS.get(lig)
    cfg = get_v4_params(db, "CUSTOM_CSV" if is_c else fd) if not is_all else {}
    kind = "tr" if mode == "🧠 Entraîner" else "du"
    tk = f"{kind}:{lig}:{cap_i}:{marge}:{dnb}"
    job = tasks.get(tk)
    if job and job.get("run"):
        pct = max(10, int(job.get("pct", 10)))
        st.progress(pct, text=f"⏳ Tâche de fond • {pct}% • {job.get('msg', '')}")
        if st.button("⏹️ Arrêter le calcul", use_container_width=True): job["stop"] = True; job["run"] = False; st.rerun()
        time.sleep(1.5); st.rerun()

    if st.button(f"{'🧠 Lancer entraînement' if kind == 'tr' else '⚔️ Lancer le Duel'} ({lig})", type="primary", use_container_width=True):
        j = {"run": True, "stop": False, "pct": 11, "msg": "Démarrage...", "res": None, "c": None}
        tasks[tk], sdb, scdf = j, dict(db), (cdf.copy() if is_c else None)
        def _w():
            try:
                cibles = LIGUES_EU if is_all else [lig]
                if kind == "tr":
                    for i, nl in enumerate(cibles):
                        if j.get("stop"): return
                        cl = CHAMPIONNATS.get(nl) if is_all else fd
                        dfw = scdf if is_c else fetch_odds_df(cl)
                        if len(dfw) >= 65 and not j.get("stop"): b = entrainer_ligue(sdb, "CUSTOM_CSV" if is_c else next(iter(cl)), dfw, cap_i, marge, dnb, bar=_JobBar(j, int((i / len(cibles)) * 95), int(95 / len(cibles))))
                    if not j.get("stop"):
                        if not is_c: requests.post(f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id", headers=_sb_headers(), json={"user_id": "_v4_meta", "v4_meta": sdb["_v4_meta"]}, timeout=10)
                        j["res"] = {"ok": True} if is_all else b
                else:
                    km, lb = ("V2", "V3", "V4", "V5", "V6", "V7", "V8"), {"V2": "⚡ V2", "V3": "🧬 V3", "V4": "🤖 V4", "V5": "🦖 V5", "V6": "⚛️ V6", "V7": "👑 V7", "V8": "🌌 V8"}
                    tp, tg, hs, cl_cap = {k: 0 for k in km}, {k: 0.0 for k in km}, {k: [] for k in km}, cap_i / len(cibles)
                    for i, nl in enumerate(cibles):
                        if j.get("stop"): return
                        cl = CHAMPIONNATS.get(nl) if is_all else fd
                        cf_l, dfw = (get_v4_params(sdb, cl) if is_all else cfg), (scdf if is_c else fetch_odds_df(cl))
                        if len(dfw) >= 65:
                            for mi, (mn, cv, av, gv, qv, axv, orv) in enumerate([("V2", 0.5, 0.8, None, None, None, None), ("V3", 0.5, 0.8, None, None, None, None), ("V4", cf_l.get("C", 0.5), cf_l.get("alpha", 0.8), None, None, None, None), ("V5", 0.5, 0.8, cf_l.get("darwin_genes"), None, None, None), ("V6", 0.5, 0.8, None, cf_l.get("quant_params"), None, None), ("V7", 0.5, 0.8, cf_l.get("darwin_genes"), cf_l.get("quant_params"), cf_l.get("apex_params"), None), ("V8", cf_l.get("C", 0.5), cf_l.get("alpha", 0.8), cf_l.get("darwin_genes"), cf_l.get("quant_params"), cf_l.get("apex_params"), cf_l.get("oracle_params"))]):
                                if j.get("stop"): return
                                j.update(pct=int(((i * 7 + mi) / (len(cibles) * 7)) * 85) + 11, msg=f"{nl} • {lb[mn]}")
                                pm, _, cf, _, hm = simuler_df(dfw, cl_cap, marge, dnb, mn, cv, av, gv, 45, qv, axv, orv)
                                tp[mn], tg[mn] = tp[mn] + pm, tg[mn] + (cf - cl_cap); hs[mn].append(hm)
                    if not j.get("stop"):
                        ml = min((len(x) for l in hs.values() for x in l if len(x) > 0), default=0)
                        j.update(res={k: (lb[k], round(cap_i + tg[k], 2), round((tg[k] / cap_i) * 100, 1), tp[k]) for k in km}, c={lb[k]: [round(sum(z), 2) for z in zip(*[x[-ml:] for x in hs[k] if len(x) >= ml])] for k in km if ml > 0})
            finally: j.update(run=False, pct=100, msg="✅ Terminé !")
        threading.Thread(target=_w, daemon=True).start(); st.rerun()

    if isinstance(job, dict) and job.get("res"):
        if kind == "tr": st.success(f"✅ **{lig}** : entraînement terminé et enregistré !")
        else:
            all_k = ("V8", "V7", "V5", "V6", "V4", "V3", "V2")
            lbl_m = {k: job["res"][k][0] for k in all_k}
            inv_m = {v: k for k, v in lbl_m.items()}
            fc1, fc2 = st.columns(2)
            ia_a = inv_m[fc1.selectbox("🥊 Adversaire 1", list(lbl_m.values()), index=2, key="du_ia_a")]
            ia_b = inv_m[fc2.selectbox("🥊 Adversaire 2", list(lbl_m.values()), index=0, key="du_ia_b")]
            ta, ca, ra, pa = job["res"][ia_a]
            tb, cb_v, rb, pb = job["res"][ia_b]
            diff_e = round(cb_v - ca, 2)
            win_txt = f"{tb} gagne ({diff_e:+.2f} €)" if diff_e > 0 else (f"{ta} gagne ({-diff_e:+.2f} €)" if diff_e < 0 else "🤝 Égalité parfaite")
                                            

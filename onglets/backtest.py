import operator, threading, time
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import requests
from database import load_db, SUPABASE_URL, _sb_headers
from moteur import CHAMPIONNATS, get_v4_params
try:
    from onglets.bt_core import LIGUES_EU, fetch_odds_df, simuler_df, entrainer_ligue
except ImportError:
    from bt_core import LIGUES_EU, fetch_odds_df, simuler_df, entrainer_ligue

@st.cache_resource
def _bg(): return {}

def _notify_js(msg="Calcul terminé !"):
    components.html(f"""<script>
    try {{
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      [880, 1318.5].forEach((f, i) => {{
        const o = ctx.createOscillator(), g = ctx.createGain();
        o.frequency.value = f; o.type = 'sine';
        g.gain.setValueAtTime(0.15, ctx.currentTime + i * 0.16);
        g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + i * 0.16 + 0.35);
        o.connect(g); g.connect(ctx.destination);
        o.start(ctx.currentTime + i * 0.16); o.stop(ctx.currentTime + i * 0.16 + 0.36);
      }});
      if ('Notification' in window && Notification.permission === 'granted') {{
        new Notification('⚽ SmartStake', {{ body: {msg!r} }});
      }}
    }} catch(e) {{}}
    </script>""", height=0)

def _pick(t, opts, k):
    if k not in st.session_state or st.session_state[k] not in opts: st.session_state[k] = next(iter(opts))
    st.caption(t)
    with st.popover(f"{st.session_state[k]} ▾", use_container_width=True):
        c = st.radio(t, opts, index=opts.index(st.session_state[k]), key=f"r_{k}", label_visibility="collapsed")
        if c != st.session_state[k]: st.session_state[k] = c; st.rerun()
    return st.session_state[k]

def render_backtest():
    st.subheader("📊 Backtest & Arène IA")
    db, tasks = load_db(), _bg()
    mode = st.radio("Mode", ["⚔️ Duel IA", "🧠 Entraîner", "🏆 Top 10"], horizontal=True, label_visibility="collapsed")
    if mode == "🏆 Top 10":
        rows = [{"Ligue": n, "🤖 V4": round(float(get_v4_params(db, c).get("roi_bt", 0)), 1), "🦖 V5": get_v4_params(db, c).get("darwin_roi"), "⚛️ V6": get_v4_params(db, c).get("quant_roi"), "👑 V7": get_v4_params(db, c).get("apex_roi")} for n, c in CHAMPIONNATS.items()]
        df_top = pd.DataFrame(rows).sort_values("👑 V7", ascending=False)
        podium = sorted([(round(float(df_top[k].dropna().mean()), 1) if df_top[k].notna().any() else 0.0, k) for k in ("🤖 V4", "🦖 V5", "⚛️ V6", "👑 V7")], reverse=True)[:3]
        for col, med, (val, nom) in zip(st.columns(3), ("🥇", "🥈", "🥉"), podium): col.metric(f"{med} {nom}", f"{val:+.1f}%")
        st.dataframe(df_top, use_container_width=True, hide_index=True)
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
        components.html("<script>if('Notification' in window && Notification.permission==='default') Notification.requestPermission();</script>", height=0)
        pct, el = max(10, int(job.get("pct", 10))), max(1.0, time.time() - job.get("t0", time.time()))
        eta = f" (~{max(1, int(el * (100 - pct) / pct))}s restantes)" if pct > 12 else " (estimation...)"
        st.progress(pct, text=f"⏳ {job.get('msg', '')}{eta}")
        if st.button("⏹️ Arrêter le calcul", use_container_width=True):
            job["stop"] = True; job["run"] = False; st.rerun()
        time.sleep(1.5); st.rerun()

    if st.button(f"{'🧠 Lancer entraînement' if kind == 'tr' else '⚔️ Lancer le Duel'} ({lig})", type="primary", use_container_width=True):
        j = {"run": True, "stop": False, "notified": False, "t0": time.time(), "pct": 10, "msg": "Démarrage...", "res": None, "c": None}
        tasks[tk], sdb, scdf = j, dict(db), (cdf.copy() if is_c else None)
        def _w():
            try:
                cibles = LIGUES_EU if is_all else [lig]
                if kind == "tr":
                    for i, nl in enumerate(cibles):
                        if j.get("stop"): return
                        j.update(pct=int((i / len(cibles)) * 85) + 10, msg=nl)
                        cl = CHAMPIONNATS.get(nl) if is_all else fd
                        dfw = scdf if is_c else fetch_odds_df(cl)
                        if len(dfw) >= 65 and not j.get("stop"): b = entrainer_ligue(sdb, "CUSTOM_CSV" if is_c else next(iter(cl)), dfw, cap_i, marge, dnb)
                    if not j.get("stop"):
                        if not is_c: requests.patch(f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq._v4_meta", headers=_sb_headers(), json={"v4_meta": sdb["_v4_meta"]}, timeout=10)
                        j["res"] = {"ok": True} if is_all else b
                else:
                    km, lb = ("V2", "V3", "V4", "V5", "V6", "V7"), {"V2": "⚡ V2", "V3": "🧬 V3", "V4": "🤖 V4", "V5": "🦖 V5", "V6": "⚛️ V6", "V7": "👑 V7"}
                    tp, tg, hs, cl_cap = {k: 0 for k in km}, {k: 0.0 for k in km}, {k: [] for k in km}, cap_i / len(cibles)
                    for i, nl in enumerate(cibles):
                        if j.get("stop"): return
                        cl = CHAMPIONNATS.get(nl) if is_all else fd
                        cf_l, dfw = (get_v4_params(sdb, cl) if is_all else cfg), (scdf if is_c else fetch_odds_df(cl))
                        if len(dfw) >= 65:
                            for mi, (mn, cv, av, gv, qv, axv) in enumerate([("V2", 0.5, 0.8, None, None, None), ("V3", 0.5, 0.8, None, None, None), ("V4", cf_l.get("C", 0.5), cf_l.get("alpha", 0.8), None, None, None), ("V5", 0.5, 0.8, cf_l.get("darwin_genes"), None, None), ("V6", 0.5, 0.8, None, cf_l.get("quant_params"), None), ("V7", 0.5, 0.8, cf_l.get("darwin_genes"), cf_l.get("quant_params"), cf_l.get("apex_params"))]):
                                if j.get("stop"): return
                                j.update(pct=int(((i * 6 + mi) / (len(cibles) * 6)) * 85) + 10, msg=f"{nl} • {lb[mn]}")
                                pm, _, cf, _, hm = simuler_df(dfw, cl_cap, marge, dnb, mn, cv, av, gv, 45, qv, axv)
                                tp[mn], tg[mn] = tp[mn] + pm, tg[mn] + (cf - cl_cap); hs[mn].append(hm)
                    if not j.get("stop"):
                        ml = min((len(x) for l in hs.values() for x in l if len(x) > 0), default=0)
                        j.update(res={k: (lb[k], round(cap_i + tg[k], 2), round((tg[k] / cap_i) * 100, 1), tp[k]) for k in km}, c={lb[k]: [round(sum(z), 2) for z in zip(*[x[-ml:] for x in hs[k] if len(x) >= ml])] for k in km if ml > 0})
            finally: j.update(run=False, pct=100, msg="✅ Terminé !")
        threading.Thread(target=_w, daemon=True).start(); st.rerun()

    if isinstance(job, dict) and job.get("res"):
        if not job.get("notified"):
            job["notified"] = True
            _notify_js(f"✅ {'Entraînement' if kind == 'tr' else 'Duel IA'} terminé sur {lig} !")
        if kind == "tr": st.success(f"✅ **{lig}** : entraînement terminé et enregistré !")
        else:
            for grp in (("V7", "V5", "V6"), ("V2", "V3", "V4")):
                for col, k in zip(st.columns(3), grp): t, cf, rf, np_ = job["res"][k]; col.metric(t, f"{cf:.2f} €", delta=f"{rf:+.1f}% ({np_}p)")
            if job.get("c"): st.line_chart(pd.DataFrame(job["c"]))
    

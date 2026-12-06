import threading, time
import streamlit as st
from moteur import CHAMPIONNATS, get_v4_params
try:
    from onglets.bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide
except ImportError:
    from bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide

def launch_duel_job(db, jobs, cdf, lig, is_all, is_c, cap_i, marge, dnb, code_a, code_b, lbl_a, lbl_b, fr):
    cibles = LIGUES_EU[:8] if is_all else [lig]
    with st.spinner("Chargement..." if fr else "Loading..."):
        pack_d = [(nl, cdf.copy() if is_c else fetch_odds_df(CHAMPIONNATS.get(nl)), get_v4_params(db, "CUSTOM_CSV" if is_c else CHAMPIONNATS.get(nl))) for nl in cibles]
    j = {"run": True, "stop": False, "pct": 5, "msg": "Démarrage..." if fr else "Starting...", "res": None, "err": None}
    jobs["active_duel"] = j
    def _bg():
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
        finally: j.update(run=False, pct=100, msg="✅ Terminé !" if fr else "✅ Done!")
    threading.Thread(target=_bg, daemon=True).start()
    st.rerun()
                  

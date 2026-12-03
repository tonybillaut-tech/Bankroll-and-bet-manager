import threading, time, requests
import streamlit as st
import pandas as pd
from database import SUPABASE_URL, _sb_headers
from moteur import CHAMPIONNATS, get_v4_params
try:
    from onglets.bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide
except ImportError:
    from bt_core import LIGUES_EU, fetch_odds_df, simuler_duel_rapide

_TOUR_IA = (("🌌 V8 Oracle", "V8"), ("👑 V7 Apex", "V7"), ("⚛️ V6 Quant", "V6"), ("🦖 V5 Darwin", "V5"))

def render_tournoi(db, jobs):
    st.caption("🏆 **8 ligues EU** (base **100 €/ligue**) : **3 pts** 1er, **2 pts** 2e, **1 pt** 3e *(si bénéfice > 0 €)*.")
    tj = jobs.get("tournoi_ia")
    if isinstance(tj, dict) and tj.get("run"):
        pct = max(5, int(tj.get("pct", 5)))
        st.progress(pct, text=f"🏟️ Tournoi en cours • {pct}% • {tj.get('msg', '')}")
        if st.button("⏹️ Arrêter le Tournoi", use_container_width=True): tj["stop"] = True; tj["run"] = False; st.rerun()
        time.sleep(1.2); st.rerun()

    if st.button("🚀 Lancer le Grand Tournoi des 4 Champions", type="primary", use_container_width=True):
        with st.spinner("Chargement des 8 championnats..."):
            pack = [(nl, fetch_odds_df(CHAMPIONNATS.get(nl)).tail(115).reset_index(drop=True), get_v4_params(db, CHAMPIONNATS.get(nl))) for nl in LIGUES_EU[:8]]
        j = {"run": True, "stop": False, "pct": 5, "msg": "Démarrage...", "res": None, "err": None}
        jobs["tournoi_ia"] = j
        meta_snap = dict(db.get("_v4_meta", {})) if isinstance(db, dict) else {}
        def _t_work():
            try:
                pts, wins, cap_t, det = {c: 0 for _, c in _TOUR_IA}, {c: 0 for _, c in _TOUR_IA}, {c: 0.0 for _, c in _TOUR_IA}, []
                for idx_l, (nl, dfw, cfg) in enumerate(pack):
                    if j.get("stop"): return
                    if len(dfw) >= 65:
                        def _upd(frac, ib=idx_l, nom_l=nl):
                            if not j.get("stop"): j.update(pct=min(99, max(5, int(((ib + frac) / len(pack)) * 95) + 5)), msg=f"J{ib+1}/8 • {nom_l}")
                        out = simuler_duel_rapide(dfw, 100.0, 10, False, tuple(c for _, c in _TOUR_IA), cfg, on_step=_upd)
                        rk = sorted([(out[c][0], c) for _, c in _TOUR_IA], reverse=True)
                        for pos, (cf_v, cd) in enumerate(rk):
                            cap_t[cd] += cf_v
                            if cf_v > 100.0 and pos < 3:
                                pts[cd] += (3 - pos)
                                if pos == 0: wins[cd] += 1
                        top_lbl = next(lb for lb, cd in _TOUR_IA if cd == rk[0][1])
                        det.append({"Journée": nl, "Vainqueur": f"{top_lbl} ({round(rk[0][0] - 100.0, 1):+.1f} €)"})
                if not j.get("stop"):
                    tbl = sorted([{"IA": lb, "Pts": pts[cd], "🏆": wins[cd], "Bilan (€)": round(cap_t[cd] - 800.0, 2), "ROI (%)": round(((cap_t[cd] - 800.0) / 800.0) * 100, 1)} for lb, cd in _TOUR_IA], key=lambda x: (x["Pts"], x["Bilan (€)"]), reverse=True)
                    for r_i, row_t in enumerate(tbl): row_t["Rang"] = ("🥇", "🥈", "🥉", "4e")[r_i]
                    res_obj = {"tbl": tbl, "det": det}
                    j["res"] = res_obj
                    meta_snap["_last_tournoi"] = res_obj
                    requests.post(f"{SUPABASE_URL}/rest/v1/smartstake_users?on_conflict=user_id", headers=_sb_headers(), json={"user_id": "_v4_meta", "v4_meta": meta_snap}, timeout=8)
            except Exception as ex: j["err"] = str(ex)
            finally: j.update(run=False, pct=100, msg="✅ Terminé !")
        threading.Thread(target=_t_work, daemon=True).start(); st.rerun()

    if isinstance(tj, dict) and tj.get("err"): st.error(f"⚠️ Erreur Tournoi : {tj['err']}")
    tr = (tj.get("res") if isinstance(tj, dict) and tj.get("res") else (db.get("_v4_meta", {}).get("_last_tournoi") if isinstance(db, dict) else None))
    if isinstance(tr, dict) and tr.get("tbl"):
        top_r = tr["tbl"][0]
        g_val = float(top_r.get("Bilan (€)", top_r.get("Gain Net (€)", round(float(top_r.get("Capital (€)", 800.0)) - 800.0, 2))))
        st.success(f"🏆 **Champion : {top_r['IA']}** • **{top_r['Pts']} pts** • Bilan : **{g_val:+.2f} €**")
        df_s = pd.DataFrame(tr["tbl"])
        if "Bilan (€)" not in df_s.columns:
            src_c = "Gain Net (€)" if "Gain Net (€)" in df_s.columns else "Capital (€)"
            df_s["Bilan (€)"] = df_s[src_c] if src_c == "Gain Net (€)" else (df_s[src_c] - 800.0).round(2)
        st.dataframe(df_s[["Rang", "IA", "Pts", "🏆", "Bilan (€)", "ROI (%)"]], use_container_width=True, hide_index=True)
        with st.expander("📋 Détail des 8 journées", expanded=False):
            st.dataframe(pd.DataFrame(tr["det"]), use_container_width=True, hide_index=True)
            

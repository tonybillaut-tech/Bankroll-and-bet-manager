import re
import threading
from datetime import datetime
import streamlit as st
import pandas as pd
from database import save_db
from moteur import CHAMPIONNATS, fetch_matches, calc_v2, calc_v3_dixon_coles, calc_v4_meta, calc_v5_darwin
from quant import predict_v6_quant
from apex import predict_v7_apex
from oracle import predict_v8_oracle
from genesis import predict_v9_genesis
from tony_v1 import calc_tony_v1
from tony_v2 import calc_tony_v2, _DEF_TONY_V2
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX, EDGE_MIN_PCT

_CODE_TO_FD = {str(next(iter(v))): v for v in CHAMPIONNATS.values() if v}

def _parse_match_teams(match_str: str) -> tuple[str, str]:
    clean = re.sub(r"\s*\([^)]*\)\s*$", "", str(match_str or "")).strip()
    if " vs " in clean:
        parts = clean.split(" vs ", 1)
        return parts[0].strip(), parts[1].strip()
    return "", ""

def _deduce_actual_outcome(p: dict, eq1: str, eq2: str, df_league: pd.DataFrame) -> str:
    if isinstance(df_league, pd.DataFrame) and not df_league.empty:
        sub = df_league[(df_league["HomeTeam"] == eq1) & (df_league["AwayTeam"] == eq2)]
        if not sub.empty:
            ftr = str(sub.iloc[-1].get("FTR", "")).strip()
            if ftr in ("H", "D", "A"):
                return ftr

    st_p = str(p.get("Statut", ""))
    won = ("✅" in st_p or "Gagné" in st_p)
    prono = str(p.get("Pronostic", ""))
    if won:
        if "(1)" in prono or f"Victoire {eq1}" in prono:
            return "H"
        if "(2)" in prono or f"Victoire {eq2}" in prono:
            return "A"
        if "(N)" in prono or "Nul" in prono or "Draw" in prono:
            return "D"
    return ""

def _run_bankroll_bg_worker(job: dict, settled: list, meta: dict, cap_sim: float, use_sizing: bool, fr: bool, pre_leagues: dict, ukey: str, u_snapshot: dict):
    try:
        algos = [
            ("🧬 V9 Genesis", "V9"),
            ("🌌 V8 Oracle", "V8"),
            ("👑 V7 Apex", "V7"),
            ("⚛️ V6 Quant", "V6"),
            ("🦖 V5 Darwin", "V5"),
            ("🤖 V4 Méta-IA", "V4"),
            ("🧬 V3 Dixon", "V3"),
            ("⚡ V2 Poisson", "V2"),
            ("🧬 Tony (v2)", "TONY2"),
            ("📐 Tony (v1)", "TONY"),
        ]
        stats = {lbl: {"caps": float(cap_sim), "mise": 0.0, "paris": 0, "gagnes": 0} for lbl, _ in algos}
        user_st = {"caps": float(cap_sim), "mise": 0.0, "paris": 0, "gagnes": 0}
        league_cache = dict(pre_leagues or {})
        tony_params_cache = {}
        migrants = meta.get("_v9_migrants", []) if isinstance(meta, dict) else []
        valid_count = 0
        tot_n = max(1, len(settled))

        for idx, p in enumerate(settled):
            if job.get("stop"):
                job["status"] = "stopped"
                return
            job["pct"] = max(5, int(((idx + 1) / tot_n) * 95))
            job["txt"] = f"⚡ Match {idx + 1}/{tot_n} : {p.get('Match', '')}"

            eq1, eq2 = _parse_match_teams(p.get("Match", ""))
            code = str(p.get("Code", ""))
            if not eq1 or not eq2 or code not in league_cache:
                continue

            df_l = league_cache[code]
            if df_l is None or len(df_l) < 15:
                continue

            actual = _deduce_actual_outcome(p, eq1, eq2, df_l)
            if actual not in ("H", "D", "A"):
                continue

            cut_idx = len(df_l)
            m_hist = df_l[(df_l["HomeTeam"] == eq1) & (df_l["AwayTeam"] == eq2)]
            if not m_hist.empty:
                cut_idx = int(m_hist.index[-1])
            df_before = df_l.iloc[:max(15, cut_idx)].reset_index(drop=True)
            df_s = df_before.tail(120).reset_index(drop=True)
            df_fast = df_s.tail(50).reset_index(drop=True)

            c1_o, cn_o, c2_o = float(p["Cotes3"][0]), float(p["Cotes3"][1]), float(p["Cotes3"][2])
            valid_count += 1

            st_p = str(p.get("Statut", ""))
            m_u = float(p.get("Mise (€)", p.get("Mise", 0.0)) or 0.0)
            c_u = float(p.get("Cote", 1.0) or 1.0)
            user_st["paris"] += 1
            user_st["mise"] += m_u
            if "✅" in st_p or "Gagné" in st_p:
                user_st["gagnes"] += 1
                user_st["caps"] += m_u * (c_u - 1.0)
            else:
                user_st["caps"] -= m_u

            v4c = dict(meta.get(code, {})) if isinstance(meta, dict) else {}
            v4c["_v9_migrants"] = migrants
            dg, qc, ac = v4c.get("darwin_genes"), v4c.get("quant_params"), v4c.get("apex_params")

            if code not in tony_params_cache:
                saved_tp = v4c.get("tony_v2_params")
                tony_params_cache[code] = saved_tp if (isinstance(saved_tp, (list, tuple)) and len(saved_tp) >= 4) else _DEF_TONY_V2

            p2_r = calc_v2(df_s, eq1, eq2)[:3]
            p3_r = calc_v3_dixon_coles(df_s, eq1, eq2)[:3]
            p4_full = calc_v4_meta(df_s, eq1, eq2, C_val=v4c.get("C", 0.5), alpha=v4c.get("alpha", 0.8))
            p5_full = calc_v5_darwin(df_s, eq1, eq2, cloud_genome=dg)
            p4_r, p5_r = p4_full[:3], p5_full[:3]

            q6_r = predict_v6_quant(df_fast, eq1, eq2, c1=c1_o, cn=cn_o, c2=c2_o, cloud_params=qc)
            p6_r = (q6_r["p1"] * 100.0, q6_r["pn"] * 100.0, q6_r["p2"] * 100.0) if q6_r else p5_r

            ax7_r = predict_v7_apex(df_fast, eq1, eq2, darwin_genes=dg, quant_params=qc, apex_params=ac, pre_v5=p5_full, pre_v6=q6_r)
            p7_r = (ax7_r["p1"] * 100.0, ax7_r["pn"] * 100.0, ax7_r["p2"] * 100.0) if ax7_r else p5_r

            s4, s5 = max(1.0, sum(p4_r)), max(1.0, sum(p5_r))
            v4_t = (p4_r[0]/s4, p4_r[1]/s4, p4_r[2]/s4, float(p4_full[3]) if len(p4_full) > 3 else 1.3, float(p4_full[4]) if len(p4_full) > 4 else 1.1)
            v5_t = (p5_r[0]/s5, p5_r[1]/s5, p5_r[2]/s5, float(p5_full[3]) if len(p5_full) > 3 else 1.3, float(p5_full[4]) if len(p5_full) > 4 else 1.1)
            v6_t = (q6_r["p1"], q6_r["pn"], q6_r["p2"], q6_r["lam_h"], q6_r["lam_a"]) if q6_r else v5_t
            v7_t = (ax7_r["p1"], ax7_r["pn"], ax7_r["p2"], ax7_r["lam_h"], ax7_r["lam_a"]) if ax7_r else v5_t
            oc8_r = predict_v8_oracle(df_fast, eq1, eq2, c1=c1_o, cn=cn_o, c2=c2_o, v4c=v4c, pre=(v4_t, v5_t, v6_t, v7_t))
            p8_r = (oc8_r["p1"] * 100.0, oc8_r["pn"] * 100.0, oc8_r["p2"] * 100.0) if oc8_r else p5_r

            gn9_r = predict_v9_genesis(df_fast, eq1, eq2, c1=c1_o, cn=cn_o, c2=c2_o, genesis_genes=v4c.get("genesis_genes"), migrant_pool=migrants)
            p9_r = (gn9_r["p1"] * 100.0, gn9_r["pn"] * 100.0, gn9_r["p2"] * 100.0) if gn9_r else p5_r

            tv2_r = calc_tony_v2(df_before, eq1, eq2, c1=c1_o, cn=cn_o, c2=c2_o, capital=stats["🧬 Tony (v2)"]["caps"], tony_params=tony_params_cache[code])
            tv1_r = calc_tony_v1(df_before, eq1, eq2, c1=c1_o, cn=cn_o, c2=c2_o, capital=stats["📐 Tony (v1)"]["caps"])

            preds_map = {
                "V2": p2_r, "V3": p3_r, "V4": p4_r, "V5": p5_r,
                "V6": p6_r, "V7": p7_r, "V8": p8_r, "V9": p9_r,
                "TONY2": (tv2_r["p1"] * 100.0, tv2_r["pn"] * 100.0, tv2_r["p2"] * 100.0),
                "TONY": (tv1_r["p1"] * 100.0, tv1_r["pn"] * 100.0, tv1_r["p2"] * 100.0),
            }

            for lbl, code_a in algos:
                t1, tn, t2 = preds_map[code_a]
                tot = max(1.0, t1 + tn + t2)
                cands = [
                    ("H", t1, tot / max(1.0, t1), c1_o),
                    ("D", tn, tot / max(1.0, tn), cn_o),
                    ("A", t2, tot / max(1.0, t2), c2_o),
                ]
                top_side, top_p, c_th, c_re = max(cands, key=lambda x: x[1])
                edge = ((c_re / c_th) - 1.0) * 100.0

                p_req = PROB_MIN_PCT if use_sizing else 0.0
                c_min_req = COTE_MIN if use_sizing else 1.01
                c_max_req = COTE_MAX if use_sizing else 50.0

                if top_p >= p_req and edge >= EDGE_MIN_PCT and c_min_req <= c_re <= c_max_req and stats[lbl]["caps"] > 1.0:
                    cr_safe = max(1.01, c_re)
                    mkt_ratio = float(c_th) / cr_safe
                    mise = min(stats[lbl]["caps"], ((stats[lbl]["caps"] / 20.0) / (cr_safe - 1.0)) * mkt_ratio)
                    stats[lbl]["paris"] += 1
                    stats[lbl]["mise"] += mise
                    if actual == top_side:
                        stats[lbl]["gagnes"] += 1
                        stats[lbl]["caps"] += mise * (cr_safe - 1.0)
                    else:
                        stats[lbl]["caps"] -= mise

        if valid_count == 0:
            job["status"] = "error"
            job["error"] = "Aucun match de l'historique n'a pu être rapproché avec un score final." if fr else "No historical match could be matched with a final score."
            return

        rows = []
        u_roi = ((user_st["caps"] - cap_sim) / max(1.0, user_st["mise"])) * 100.0 if user_st["mise"] > 0 else 0.0
        rows.append({
            "Moteur" if fr else "Engine": "👤 Ton Bilan Réel" if fr else "👤 Your Actual Bets",
            "Paris" if fr else "Bets": user_st["paris"],
            "%": f"{(user_st['gagnes'] / max(1, user_st['paris']) * 100.0):.0f}%" if user_st["paris"] > 0 else "—",
            "ROI (%)": round(u_roi, 1),
            "Gain (€)" if fr else "Profit (€)": round(user_st["caps"] - cap_sim, 2),
        })

        for lbl, _ in algos:
            s = stats[lbl]
            roi_v = ((s["caps"] - cap_sim) / max(1.0, s["mise"])) * 100.0 if s["mise"] > 0 else 0.0
            rows.append({
                "Moteur" if fr else "Engine": lbl,
                "Paris" if fr else "Bets": s["paris"],
                "%": f"{(s['gagnes'] / max(1, s['paris']) * 100.0):.0f}%" if s["paris"] > 0 else "—",
                "ROI (%)": round(roi_v, 1),
                "Gain (€)" if fr else "Profit (€)": round(s["caps"] - cap_sim, 2),
            })

        res_payload = {
            "valid_count": valid_count,
            "rows": rows,
            "use_sizing": use_sizing,
            "ts": datetime.now().strftime("%d/%m/%Y %H:%M"),
        }

        if ukey and isinstance(u_snapshot, dict):
            u_to_save = dict(u_snapshot)
            u_to_save["last_bankroll_replay"] = res_payload
            save_db({ukey: u_to_save})

        job["pct"] = 100
        job["status"] = "done"
        job["result"] = res_payload
    except Exception as exc:
        job["status"] = "error"
        job["error"] = str(exc)

@st.fragment(run_every=1.5)
def _poll_bankroll_progress(jobs: dict):
    job = jobs.get("bankroll_replay_job")
    if isinstance(job, dict) and job.get("status") == "running":
        st.progress(int(job.get("pct", 5)), text=job.get("txt", "⏳ En cours..."))
    else:
        st.rerun()

def render_bankroll_replay(db: dict, user: str, fr: bool, jobs: dict = None):
    if jobs is None:
        jobs = st.session_state.setdefault("_fallback_bk_jobs", {})

    job = jobs.get("bankroll_replay_job")
    is_running = isinstance(job, dict) and job.get("status") == "running"

    vu = {k.lower(): k for k in db if k != "_v4_meta"} if isinstance(db, dict) else {}
    ukey = vu.get(str(user or "").strip().lower())
    if not ukey:
        for v in [st.session_state.get(k) for k in ("user_id", "user", "username", "pseudo", "login")]:
            if isinstance(v, str) and v.strip().lower() in vu:
                ukey = vu[v.strip().lower()]
                break

    u_data = db.get(ukey, {}) if ukey else {}

    with st.container(border=True):
        st.markdown(f"**{'📋 Banc d\'essai sur ton Historique Bankroll' if fr else '📋 Bankroll History Replay'}**")
        st.caption(
            "Soumet tous tes moteurs (V2 à V9 + Tony v1/v2) aux matchs déjà joués de ton compte et sauvegarde le résultat dans Supabase."
            if fr else
            "Tests all engines (V2 to V9 + Tony v1/v2) on your settled matches and saves the result to Supabase."
        )

        paris_raw = u_data.get("paris") or []
        settled = [
            p for p in paris_raw
            if isinstance(p, dict)
            and any(k in str(p.get("Statut", "")) for k in ("✅", "Gagné", "❌", "Perdu"))
            and str(p.get("Code", "")) not in ("CUP", "MIX", "")
            and isinstance(p.get("Cotes3"), (list, tuple))
            and len(p["Cotes3"]) >= 3
        ]

        if not settled:
            st.info("Aucun pari simple terminé avec ses 3 cotes enregistré dans ta bankroll pour le moment." if fr else "No settled single bets with 3 odds found in your bankroll yet.")
            return

        c1, c2 = st.columns(2)
        use_sizing = c1.toggle(f"🛡️ Règles sizing.py (>{PROB_MIN_PCT:.0f}%)" if fr else f"🛡️ sizing.py rules (>{PROB_MIN_PCT:.0f}%)", value=True, key="bk_rep_rules")
        cap_sim = c2.number_input("💰 Capital départ (€)" if fr else "💰 Starting Bankroll (€)", 10.0, 10000.0, float(u_data.get("capital_depart") or 20.0), step=10.0, key="bk_rep_cap")

        if not is_running:
            btn_lbl = f"🚀 {'Lancer & sauvegarder sur mes' if fr else 'Run & save on my'} {len(settled)} {'matchs' if fr else 'matches'}"
            if st.button(btn_lbl, type="primary", use_container_width=True):
                with st.spinner("Chargement des championnats..." if fr else "Loading leagues..."):
                    pre_leagues = {}
                    for p_it in settled:
                        cd_it = str(p_it.get("Code", ""))
                        if cd_it in _CODE_TO_FD and cd_it not in pre_leagues:
                            df_tmp, _ = fetch_matches(_CODE_TO_FD[cd_it])
                            pre_leagues[cd_it] = df_tmp

                new_job = {"status": "running", "stop": False, "pct": 5, "txt": "⏳ Initialisation..." if fr else "⏳ Initializing..."}
                jobs["bankroll_replay_job"] = new_job
                meta_copy = dict(db.get("_v4_meta", {})) if isinstance(db, dict) else {}
                t_bg = threading.Thread(target=_run_bankroll_bg_worker, args=(new_job, list(settled), meta_copy, float(cap_sim), bool(use_sizing), fr, pre_leagues, ukey, dict(u_data)), daemon=True)
                t_bg.start()
                st.rerun()
        else:
            b1, b2 = st.columns([2, 1])
            b1.button("⏳ Calcul en arrière-plan..." if fr else "⏳ Running in background...", disabled=True, use_container_width=True)
            if b2.button("🛑 Arrêter" if fr else "🛑 Stop", type="secondary", use_container_width=True):
                job["stop"] = True
                job["status"] = "stopped"
                st.rerun()
            _poll_bankroll_progress(jobs)

    saved_res = None
    if isinstance(job, dict) and not is_running:
        st_j = job.get("status")
        if st_j == "stopped":
            st.warning("🛑 Simulation arrêtée." if fr else "🛑 Simulation stopped.")
        elif st_j == "error":
            st.error(f"⚠️ {job.get('error', 'Erreur')}")
        elif st_j == "done" and isinstance(job.get("result"), dict):
            saved_res = job["result"]

    if saved_res is None and isinstance(u_data.get("last_bankroll_replay"), dict):
        saved_res = u_data["last_bankroll_replay"]

    if isinstance(saved_res, dict) and saved_res.get("rows"):
        col_gain = "Gain (€)" if fr else "Profit (€)"
        df_res = pd.DataFrame(saved_res["rows"]).sort_values(by=col_gain, ascending=False)
        tag_rules = "avec règles sizing.py" if saved_res.get("use_sizing") else "sans filtre >50%"
        ts_str = f" • 🕒 {saved_res['ts']}" if saved_res.get("ts") else ""
        st.success(f"✅ **Analyse sur {saved_res['valid_count']} matchs réels** ({tag_rules}){ts_str} • ☁️ Supabase" if fr else f"✅ **Completed on {saved_res['valid_count']} real matches**{ts_str}")
        st.dataframe(df_res, use_container_width=True, hide_index=True)
                

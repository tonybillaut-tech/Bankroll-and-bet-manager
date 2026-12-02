import streamlit as st
import pandas as pd
import requests, io
from moteur import fetch_matches, calc_v2, calc_v3_dixon_coles, calc_v4_meta, calc_v5_darwin
from algo_v5 import run_evolution
from quant import prepare_quant_df, predict_v6_quant, evolve_quant
from apex import predict_v7_apex, evolve_apex
from oracle import predict_v8_oracle, evolve_oracle

LIGUES_EU = (
    "🇫🇷 Ligue 1", "🇫🇷 Ligue 2", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League One",
    "🇪🇸 La Liga", "🇪🇸 Segunda División", "🇮🇹 Serie A", "🇮🇹 Serie B", "🇩🇪 Bundesliga",
    "🇩🇪 2. Bundesliga", "🇵🇹 Primeira Liga", "🇳🇱 Eredivisie", "🇧🇪 Jupiler Pro League",
    "🇹🇷 Süper Lig", "🏴󠁧󠁢󠁳󠁣󠁴󠁿 Scottish Premiership", "🇬🇷 Super League"
)

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_odds_df(codes):
    fd_code, csv_code = codes
    if csv_code not in ("CL", "BSA"):
        for s in ("2526", "2425"):
            try:
                r = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/mmz4281/", s, "/", csv_code, ".csv"]), headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
                if r.status_code == 200:
                    df = pd.read_csv(io.StringIO(r.text)).dropna(subset=['HomeTeam', 'AwayTeam', 'FTR', 'B365H', 'B365D', 'B365A'])
                    if len(df) >= 60: return df.reset_index(drop=True)
            except Exception: pass
    df, _ = fetch_matches(codes)
    return df.reset_index(drop=True)

def simuler_df(df, cap_init, marge_pct, dnb, algo="V3", C_val=0.5, alpha=0.80, darwin_genes=None, step_v4=30, quant_params=None, apex_params=None, oracle_params=None):
    cap, mise_tot, paris, gagnes, hist = cap_init, 0.0, 0, 0, []
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df.columns)
    mult, start_idx = 1.0 + (marge_pct / 100.0), 60 if algo in ("V4", "V5", "V6", "V7", "V8") else (25 if algo == "V3" else 15)
    df_work = prepare_quant_df(df) if algo in ("V6", "V7", "V8") else df
    meta_v8 = {"C": C_val, "alpha": alpha, "darwin_genes": darwin_genes, "quant_params": quant_params, "apex_params": apex_params, "oracle_params": oracle_params}
    for i in range(start_idx, len(df_work)):
        row = df_work.iloc[i]
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        if algo == "V8":
            oc = predict_v8_oracle(df_work.iloc[max(0, i - 85):i], row["HomeTeam"], row["AwayTeam"], c1=c1_o, cn=cn_o, c2=c2_o, v4c=meta_v8)
            t3v, t3n, t3d = (max(0.01, oc["p1"]*100), max(0.01, oc["pn"]*100), max(0.01, oc["p2"]*100)) if oc else calc_v5_darwin(df_work.iloc[:max(60, (i//50)*50)], row["HomeTeam"], row["AwayTeam"], cloud_genome=darwin_genes)[:3]
        elif algo == "V7":
            ax = predict_v7_apex(df_work.iloc[max(0, i - 85):i], row["HomeTeam"], row["AwayTeam"], darwin_genes=darwin_genes, quant_params=quant_params, apex_params=apex_params)
            t3v, t3n, t3d = (max(0.01, ax["p1"]*100), max(0.01, ax["pn"]*100), max(0.01, ax["p2"]*100)) if ax else calc_v5_darwin(df_work.iloc[:max(60, (i//50)*50)], row["HomeTeam"], row["AwayTeam"], cloud_genome=darwin_genes)[:3]
        elif algo == "V6":
            qr = predict_v6_quant(df_work.iloc[max(0, i - 85):i], row["HomeTeam"], row["AwayTeam"], cloud_params=quant_params)
            t3v, t3n, t3d = (max(0.01, qr["p1"]*100), max(0.01, qr["pn"]*100), max(0.01, qr["p2"]*100)) if qr else calc_v3_dixon_coles(df_work.iloc[:i], row["HomeTeam"], row["AwayTeam"])[:3]
        elif algo == "V5": t3v, t3n, t3d = calc_v5_darwin(df_work.iloc[:max(60, (i // 50) * 50)], row["HomeTeam"], row["AwayTeam"], cloud_genome=darwin_genes)[:3]
        elif algo == "V4": t3v, t3n, t3d = calc_v4_meta(df_work.iloc[:max(60, (i // step_v4) * step_v4)], row["HomeTeam"], row["AwayTeam"], C_val=C_val, alpha=alpha)[:3]
        elif algo == "V3": t3v, t3n, t3d = calc_v3_dixon_coles(df_work.iloc[:max(25, (i // 15) * 15)], row["HomeTeam"], row["AwayTeam"])[:3]
        else: t3v, t3n, t3d = calc_v2(df_work.iloc[:i], row["HomeTeam"], row["AwayTeam"])[:3]
        tot = max(1.0, t3v + t3n + t3d)
        cands = [("H", (1 + t3d / t3v) if dnb else tot / t3v, (c1_o * (cn_o - 1) / cn_o) if dnb else c1_o), ("A", (1 + t3v / t3d) if dnb else tot / t3d, (c2_o * (cn_o - 1) / cn_o) if dnb else c2_o)]
        cmin, cmax = (1.90, 3.50) if dnb else (2.00, 5.00)
        for side, ct, cr in cands:
            if cr > (ct * mult) and cmin <= cr <= cmax and cap > 1.0:
                mise = min(cap, ((cap * 0.05) * (cr / 2.0)) / (cr - 1.0))
                paris, mise_tot = paris + 1, mise_tot + mise
                cap += mise * (cr - 1.0) if row["FTR"] == side else (0.0 if (dnb and row["FTR"] == "D") else -mise)
                gagnes += 1 if (row["FTR"] == side or (dnb and row["FTR"] == "D")) else 0
                break
        hist.append(round(cap, 2))
    return paris, round(gagnes * 100 / max(1, paris), 1), round(cap, 2), round(((cap - cap_init) / max(1.0, mise_tot)) * 100, 1), hist

def entrainer_ligue(db, key, df, cap_init, marge_pct, dnb, bar=None):
    old_cfg, best_score, best_res = db.setdefault("_v4_meta", {}).get(key, {}), -9999.0, None
    for idx, (c_try, a_try) in enumerate(((0.3, 0.78), (0.8, 0.85), (1.5, 0.90))):
        if bar: bar.progress(10 + idx * 7, text=f"🤖 Calibrage V4 ({idx + 1}/3)...")
        p_t, _, _, roi_t, _ = simuler_df(df, cap_init, marge_pct, dnb, "V4", c_try, a_try, step_v4=65)
        sc = roi_t if p_t >= 8 else (roi_t - 50.0)
        if sc > best_score: best_score, best_res = sc, (c_try, a_try, p_t, roi_t)
    if bar: bar.progress(35, text="🦖 Évolution V5 Darwin...")
    best_genome, _ = run_evolution(df.tail(180).reset_index(drop=True), n_pop=24, n_gen=10, seed_genome=old_cfg.get("darwin_genes"))
    p_v5, _, cap_v5, roi_v5, hist_v5 = simuler_df(df, cap_init, marge_pct, dnb, "V5", darwin_genes=best_genome)
    if bar: bar.progress(52, text="⚛️ Évolution V6 Quant...")
    q_cfg, _, _ = evolve_quant(df, seed_params=old_cfg.get("quant_params"), n_iter=20)
    pq, _, _, roiq, _ = simuler_df(df, cap_init, marge_pct, dnb, "V6", quant_params=q_cfg)
    if not best_res: return None
    bc, ba, bp, broi = best_res
    if old_cfg.get("roi_bt") is not None and float(old_cfg["roi_bt"]) > float(broi) and old_cfg.get("trained"):
        bc, ba, bp, broi = old_cfg.get("C", bc), old_cfg.get("alpha", ba), old_cfg.get("paris_bt", bp), float(old_cfg["roi_bt"])
    kept_old = bool(old_cfg.get("darwin_roi") is not None and float(old_cfg["darwin_roi"]) > float(roi_v5) and old_cfg.get("darwin_genes"))
    genes_s = old_cfg["darwin_genes"] if kept_old else [round(float(g), 4) for g in best_genome]
    roi5_s, p5_s = (float(old_cfg["darwin_roi"]), old_cfg.get("darwin_paris", p_v5)) if kept_old else (round(float(roi_v5), 1), int(p_v5))
    kept_q = bool(old_cfg.get("quant_roi") is not None and float(old_cfg["quant_roi"]) > float(roiq) and old_cfg.get("quant_params"))
    q_s, roiq_s, pq_s = (old_cfg["quant_params"], float(old_cfg["quant_roi"]), old_cfg.get("quant_paris", pq)) if kept_q else (q_cfg, round(float(roiq), 1), int(pq))
    if bar: bar.progress(68, text="👑 Évolution V7 Apex...")
    ax_cfg, _, _ = evolve_apex(df, darwin_genes=genes_s, quant_params=q_s, seed_apex=old_cfg.get("apex_params"), n_iter=18)
    pax, _, _, roiax, _ = simuler_df(df, cap_init, marge_pct, dnb, "V7", darwin_genes=genes_s, quant_params=q_s, apex_params=ax_cfg)
    kept_ax = bool(old_cfg.get("apex_roi") is not None and float(old_cfg["apex_roi"]) > float(roiax) and old_cfg.get("apex_params"))
    ax_s, roiax_s, pax_s = (old_cfg["apex_params"], float(old_cfg["apex_roi"]), old_cfg.get("apex_paris", pax)) if kept_ax else (ax_cfg, round(float(roiax), 1), int(pax))
    if bar: bar.progress(84, text="🌌 Évolution V8 Oracle...")
    meta_t = {"C": float(bc), "alpha": round(float(ba), 2), "darwin_genes": genes_s, "quant_params": q_s, "apex_params": ax_s}
    or_cfg, _, _ = evolve_oracle(df, v4c=meta_t, seed_oracle=old_cfg.get("oracle_params"), n_iter=18)
    por, _, _, roior, _ = simuler_df(df, cap_init, marge_pct, dnb, "V8", C_val=float(bc), alpha=round(float(ba), 2), darwin_genes=genes_s, quant_params=q_s, apex_params=ax_s, oracle_params=or_cfg)
    kept_or = bool(old_cfg.get("oracle_roi") is not None and float(old_cfg["oracle_roi"]) > float(roior) and old_cfg.get("oracle_params"))
    or_s, roior_s, por_s = (old_cfg["oracle_params"], float(old_cfg["oracle_roi"]), old_cfg.get("oracle_paris", por)) if kept_or else (or_cfg, round(float(roior), 1), int(por))
    db["_v4_meta"][key] = {"C": float(bc), "alpha": round(float(ba), 2), "trained": True, "roi_bt": round(float(broi), 1), "paris_bt": int(bp), "darwin_genes": genes_s, "darwin_roi": roi5_s, "darwin_paris": p5_s, "quant_params": q_s, "quant_roi": roiq_s, "quant_paris": pq_s, "apex_params": ax_s, "apex_roi": roiax_s, "apex_paris": pax_s, "oracle_params": or_s, "oracle_roi": roior_s, "oracle_paris": por_s}
    return {"roi_v4": broi, "p_v4": bp, "roi_v5": roi5_s, "p_v5": p5_s, "cap_v5": cap_v5, "hist_v5": hist_v5, "kept_old": kept_old, "try_v5": roi_v5, "roi_v6": roiq_s, "p_v6": pq_s, "roi_v7": roiax_s, "p_v7": pax_s, "roi_v8": roior_s, "p_v8": por_s}
            

import pandas as pd
import requests, io
from moteur import fetch_matches, calc_v2, calc_v3_dixon_coles, calc_v4_meta, calc_v5_darwin
from algo_v5 import run_evolution
from quant import predict_v6_quant

LIGUES_EU = ("🇫🇷 Ligue 1", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship", "🇪🇸 La Liga", "🇮🇹 Serie A", "🇩🇪 Bundesliga", "🇵🇹 Primeira Liga", "🇳🇱 Eredivisie")

def fetch_odds_df(codes):
    fd_code, csv_code = codes
    if csv_code not in ("CL", "BSA"):
        for s in ("2526", "2425"):
            try:
                r = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/mmz4281/", s, "/", csv_code, ".csv"]), headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
                if r.status_code == 200:
                    df = pd.read_csv(io.StringIO(r.text)).dropna(subset=['HomeTeam', 'AwayTeam', 'FTR', 'B365H', 'B365D', 'B365A'])
                    if len(df) >= 60:
                        return df.reset_index(drop=True)
            except Exception:
                pass
    df, _ = fetch_matches(codes)
    return df.reset_index(drop=True)

def simuler_df(df, cap_init, marge_pct, dnb, algo="V3", C_val=0.5, alpha=0.80, darwin_genes=None, step_v4=30, quant_params=None):
    cap, mise_tot, paris, gagnes, hist = cap_init, 0.0, 0, 0, []
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df.columns)
    mult = 1.0 + (marge_pct / 100.0)
    start_idx = 60 if algo in ("V4", "V5", "V6") else (25 if algo == "V3" else 15)

    for i in range(start_idx, len(df)):
        row = df.iloc[i]
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        if algo == "V6":
            q_res = predict_v6_quant(df.iloc[max(0, i - 80):i], row["HomeTeam"], row["AwayTeam"], c1=c1_o, cn=cn_o, c2=c2_o, cloud_params=quant_params)
            if q_res:
                t3v, t3n, t3d = max(0.01, q_res["p1"] * 100.0), max(0.01, q_res["pn"] * 100.0), max(0.01, q_res["p2"] * 100.0)
            else:
                t3v, t3n, t3d, _, _ = calc_v3_dixon_coles(df.iloc[:i], row["HomeTeam"], row["AwayTeam"])
        elif algo == "V5":
            t3v, t3n, t3d, _, _ = calc_v5_darwin(df.iloc[:max(60, (i // 50) * 50)], row["HomeTeam"], row["AwayTeam"], cloud_genome=darwin_genes)
        elif algo == "V4":
            t3v, t3n, t3d, _, _ = calc_v4_meta(df.iloc[:max(60, (i // step_v4) * step_v4)], row["HomeTeam"], row["AwayTeam"], C_val=C_val, alpha=alpha)
        elif algo == "V3":
            t3v, t3n, t3d, _, _ = calc_v3_dixon_coles(df.iloc[:max(25, (i // 5) * 5)], row["HomeTeam"], row["AwayTeam"])
        else:
            t3v, t3n, t3d, _, _ = calc_v2(df.iloc[:i], row["HomeTeam"], row["AwayTeam"])

        tot = max(1.0, t3v + t3n + t3d)
        cands = [("H", (1 + t3d / t3v) if dnb else tot / t3v, (c1_o * (cn_o - 1) / cn_o) if dnb else c1_o), ("A", (1 + t3v / t3d) if dnb else tot / t3d, (c2_o * (cn_o - 1) / cn_o) if dnb else c2_o)]
        cmin, cmax = (1.90, 3.50) if dnb else (2.00, 5.00)
        for side, ct, cr in cands:
            if cr > (ct * mult) and cmin <= cr <= cmax and cap > 1.0:
                mise = min(cap, ((cap * 0.05) * (cr / 2.0)) / (cr - 1.0))
                paris += 1
                mise_tot += mise
                cap += mise * (cr - 1.0) if row["FTR"] == side else (0.0 if (dnb and row["FTR"] == "D") else -mise)
                gagnes += 1 if (row["FTR"] == side or (dnb and row["FTR"] == "D")) else 0
                break
        hist.append(round(cap, 2))
    return paris, round(gagnes * 100 / max(1, paris), 1), round(cap, 2), round(((cap - cap_init) / max(1.0, mise_tot)) * 100, 1), hist

def entrainer_ligue(db, key, df, cap_init, marge_pct, dnb, bar=None):
    old_cfg = db.setdefault("_v4_meta", {}).get(key, {})
    best_score, best_res = -9999.0, None
    for idx, (c_try, a_try) in enumerate(((0.2, 0.75), (0.5, 0.80), (1.0, 0.85), (2.0, 0.90))):
        if bar is not None:
            bar.progress(15 + idx * 10, text=f"🤖 Calibrage V4 ({idx + 1}/4)...")
        p_t, _, _, roi_t, _ = simuler_df(df, cap_init, marge_pct, dnb, "V4", c_try, a_try, step_v4=55)
        score = roi_t if p_t >= 8 else (roi_t - 50.0)
        if score > best_score:
            best_score, best_res = score, (c_try, a_try, p_t, roi_t)
    if bar is not None:
        bar.progress(60, text="🦖 Évolution V5 Darwin (Warm Start)...")
    seed_g = old_cfg.get("darwin_genes")
    best_genome, _ = run_evolution(df.tail(200).reset_index(drop=True), n_pop=45, n_gen=22, seed_genome=seed_g)
    p_v5, _, cap_v5, roi_v5, hist_v5 = simuler_df(df, cap_init, marge_pct, dnb, "V5", darwin_genes=best_genome)

    if bar is not None:
        bar.progress(82, text="⚛️ Calibrage V6 Quant...")
    best_q_sc, best_q = -9999.0, None
    for q_try in ({"decay": 0.008, "w_xg": 0.65, "w_mkt": 0.15}, {"decay": 0.012, "w_xg": 0.55, "w_mkt": 0.18}, {"decay": 0.016, "w_xg": 0.70, "w_mkt": 0.12}):
        pq, _, cap_q, roiq, hist_q = simuler_df(df, cap_init, marge_pct, dnb, "V6", quant_params=q_try)
        scq = roiq if pq >= 8 else (roiq - 50.0)
        if scq > best_q_sc:
            best_q_sc, best_q = scq, (q_try, pq, cap_q, roiq, hist_q)

    if best_res:
        bc, ba, bp, broi = best_res
        old_v4 = old_cfg.get("roi_bt")
        if old_v4 is not None and float(old_v4) > float(broi) and old_cfg.get("trained"):
            bc, ba, bp, broi = old_cfg.get("C", bc), old_cfg.get("alpha", ba), old_cfg.get("paris_bt", bp), float(old_v4)
        old_v5 = old_cfg.get("darwin_roi")
        kept_old = bool(old_v5 is not None and float(old_v5) > float(roi_v5) and old_cfg.get("darwin_genes"))
        genes_save = old_cfg.get("darwin_genes") if kept_old else [round(float(g), 4) for g in best_genome]
        roi5_save = float(old_v5) if kept_old else round(float(roi_v5), 1)
        p5_save = old_cfg.get("darwin_paris", p_v5) if kept_old else int(p_v5)

        q_cfg, pq, cap_q, roiq, hist_q = best_q if best_q else ({"decay": 0.012, "w_xg": 0.55, "w_mkt": 0.18}, 0, cap_init, -999.0, [])
        old_q = old_cfg.get("quant_roi")
        kept_q = bool(old_q is not None and float(old_q) > float(roiq) and old_cfg.get("quant_params"))
        q_save = old_cfg.get("quant_params") if kept_q else q_cfg
        roiq_save = float(old_q) if kept_q else round(float(roiq), 1)
        pq_save = old_cfg.get("quant_paris", pq) if kept_q else int(pq)

        db["_v4_meta"][key] = {"C": float(bc), "alpha": round(float(ba), 2), "trained": True, "roi_bt": round(float(broi), 1), "paris_bt": int(bp), "darwin_genes": genes_save, "darwin_roi": roi5_save, "darwin_paris": p5_save, "quant_params": q_save, "quant_roi": roiq_save, "quant_paris": pq_save}
        return {"roi_v4": broi, "p_v4": bp, "roi_v5": roi5_save, "p_v5": p5_save, "cap_v5": cap_v5, "hist_v5": hist_v5, "kept_old": kept_old, "try_v5": roi_v5, "roi_v6": roiq_save, "p_v6": pq_save}
    return None
        

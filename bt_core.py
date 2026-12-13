from datetime import datetime
import streamlit as st
import pandas as pd
import requests, io
from moteur import fetch_matches, calc_v2, calc_v3_dixon_coles, calc_v4_meta, calc_v5_darwin
from algo_v5 import run_evolution
from quant import prepare_quant_df, predict_v6_quant, evolve_quant
from apex import predict_v7_apex, evolve_apex
from oracle import predict_v8_oracle, evolve_oracle
from genesis import predict_v9_genesis, evolve_genesis
from tony_v1 import calc_tony_v1
from tony_v2 import calc_tony_v2, evolve_tony_v2
from sizing import PROB_MIN_PCT, COTE_MIN, COTE_MAX

LIGUES_EU = (
    "🇫🇷 Ligue 1", "🇫🇷 Ligue 2", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Premier League", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 Championship", "🏴󠁧󠁢󠁥󠁮󠁧󠁿 League One",
    "🇪🇸 La Liga", "🇪🇸 Segunda División", "🇮🇹 Serie A", "🇮🇹 Serie B", "🇩🇪 Bundesliga",
    "🇩🇪 2. Bundesliga", "🇵🇹 Primeira Liga", "🇳🇱 Eredivisie", "🇧🇪 Jupiler Pro League",
    "🇹🇷 Süper Lig", "🏴󠁧󠁢󠁳󠁣󠁴󠁿 Scottish Premiership", "🇬🇷 Super League"
)
_HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36", "Accept": "text/csv,text/plain,*/*", "Referer": "https://football-data.co.uk"}

def _saisons_auto():
    now = datetime.now()
    y = now.year % 100 if now.month >= 8 else (now.year - 1) % 100
    return (f"{y:02d}{y+1:02d}", f"{y-1:02d}{y:02d}")

def _prep_odds_df(txt: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(txt))
    ren = {"Home": "HomeTeam", "Away": "AwayTeam", "HG": "FTHG", "AG": "FTAG", "Res": "FTR", "PSCH": "B365H", "PSCD": "B365D", "PSCA": "B365A", "AvgH": "B365H", "AvgD": "B365D", "AvgA": "B365A", "MaxH": "B365H", "MaxD": "B365D", "MaxA": "B365A"}
    df = df.rename(columns={k: v for k, v in ren.items() if k in df.columns and v not in df.columns})
    req = [c for c in ("HomeTeam", "AwayTeam", "FTR", "B365H", "B365D", "B365A") if c in df.columns]
    return df.dropna(subset=req).tail(380).reset_index(drop=True) if {"HomeTeam", "AwayTeam", "FTR"}.issubset(df.columns) else pd.DataFrame()

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_odds_df(codes):
    fd_code, csv_code = codes
    if str(csv_code).startswith("NEW:"):
        cc = csv_code.split(":", 1)[1]
        try:
            r = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/new/", cc, ".csv"]), headers=_HDRS, timeout=10)
            if r.status_code == 200:
                df = _prep_odds_df(r.content.decode("utf-8", errors="replace"))
                if len(df) >= 30: return df
        except Exception: pass
    elif csv_code not in ("CL", "WC"):
        dfs = []
        for s in _saisons_auto():
            try:
                r = requests.get("".join(["ht", "tps:", "//", "www.football-data.co.uk/mmz4281/", s, "/", csv_code, ".csv"]), headers=_HDRS, timeout=10)
                if r.status_code == 200:
                    d_s = _prep_odds_df(r.content.decode("cp1252", errors="replace"))
                    if not d_s.empty: dfs.append(d_s)
            except Exception: pass
        if dfs:
            df_all = pd.concat(dfs[::-1], ignore_index=True).tail(380).reset_index(drop=True)
            if len(df_all) >= 30: return df_all
    df, _ = fetch_matches(codes)
    return df.reset_index(drop=True)

def simuler_duel_rapide(df, cap_init, marge_pct, dnb, algos, cfg, on_step=None):
    df_w = prepare_quant_df(df.tail(180).reset_index(drop=True))
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df_w.columns)
    cmin, cmax = COTE_MIN, COTE_MAX
    caps, mises, paris, hists = {a: float(cap_init) for a in algos}, {a: 0.0 for a in algos}, {a: 0 for a in algos}, {a: [] for a in algos}
    need_v4, need_v5 = any(a in algos for a in ("V4", "V8")), any(a in algos for a in ("V5", "V7", "V8", "V9"))
    need_v6, need_v7 = any(a in algos for a in ("V6", "V7", "V8")), any(a in algos for a in ("V7", "V8"))
    n_tot = max(1, len(df_w) - 60)

    t2_params = cfg.get("tony_v2_params")
    if "TONY2" in algos and not (isinstance(t2_params, (list, tuple)) and len(t2_params) == 4):
        t2_params, _, _ = evolve_tony_v2(df_w.iloc[:60], n_iter=20)

    for idx_m, i in enumerate(range(60, len(df_w))):
        if on_step and (idx_m % 5 == 0 or idx_m == n_tot - 1): on_step((idx_m + 1) / n_tot)
        row = df_w.iloc[i]
        h, aw, ftr = row["HomeTeam"], row["AwayTeam"], row["FTR"]
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        sub_l, sub_s = df_w.iloc[:max(60, (i // 45) * 45)], df_w.iloc[max(0, i - 75):i]
        p4 = calc_v4_meta(sub_l, h, aw, C_val=cfg.get("C", 0.5), alpha=cfg.get("alpha", 0.8)) if need_v4 else None
        p5 = calc_v5_darwin(sub_l, h, aw, cloud_genome=cfg.get("darwin_genes")) if need_v5 else None
        q6 = predict_v6_quant(sub_s, h, aw, c1=c1_o, cn=cn_o, c2=c2_o, cloud_params=cfg.get("quant_params")) if need_v6 else None
        ax7 = predict_v7_apex(sub_s, h, aw, darwin_genes=cfg.get("darwin_genes"), quant_params=cfg.get("quant_params"), apex_params=cfg.get("apex_params"), pre_v5=p5, pre_v6=q6) if need_v7 else None

        for a in algos:
            p_min_a = PROB_MIN_PCT
            if a == "TONY2":
                tv2 = calc_tony_v2(df_w.iloc[:i], h, aw, c1=c1_o, cn=cn_o, c2=c2_o, capital=caps[a], tony_params=t2_params)
                t3v, t3n, t3d = max(0.01, tv2["p1"] * 100.0), max(0.01, tv2["pn"] * 100.0), max(0.01, tv2["p2"] * 100.0)
            elif a == "TONY":
                tv = calc_tony_v1(df_w.iloc[:i], h, aw, c1=c1_o, cn=cn_o, c2=c2_o, capital=caps[a])
                t3v, t3n, t3d = max(0.01, tv["p1"] * 100.0), max(0.01, tv["pn"] * 100.0), max(0.01, tv["p2"] * 100.0)
            elif a == "V9":
                gn = predict_v9_genesis(sub_s, h, aw, c1=c1_o, cn=cn_o, c2=c2_o, genesis_genes=cfg.get("genesis_genes"), migrant_pool=cfg.get("_v9_migrants"))
                t3v, t3n, t3d = (max(0.01, gn["p1"]*100), max(0.01, gn["pn"]*100), max(0.01, gn["p2"]*100)) if gn else p5[:3]
            elif a == "V8":
                s4, s5 = max(1.0, sum(p4[:3])), max(1.0, sum(p5[:3]))
                v4_t, v5_t = (p4[0]/s4, p4[1]/s4, p4[2]/s4, float(p4[3]), float(p4[4])), (p5[0]/s5, p5[1]/s5, p5[2]/s5, float(p5[3]), float(p5[4]))
                v6_t = (q6["p1"], q6["pn"], q6["p2"], q6["lam_h"], q6["lam_a"]) if q6 else v5_t
                v7_t = (ax7["p1"], ax7["pn"], ax7["p2"], ax7["lam_h"], ax7["lam_a"]) if ax7 else v5_t
                oc = predict_v8_oracle(sub_s, h, aw, c1=c1_o, cn=cn_o, c2=c2_o, v4c=cfg, pre=(v4_t, v5_t, v6_t, v7_t))
                t3v, t3n, t3d = (max(0.01, oc["p1"]*100), max(0.01, oc["pn"]*100), max(0.01, oc["p2"]*100)) if oc else p5[:3]
            elif a == "V7": t3v, t3n, t3d = (max(0.01, ax7["p1"]*100), max(0.01, ax7["pn"]*100), max(0.01, ax7["p2"]*100)) if ax7 else p5[:3]
            elif a == "V6": t3v, t3n, t3d = (max(0.01, q6["p1"]*100), max(0.01, q6["pn"]*100), max(0.01, q6["p2"]*100)) if q6 else p5[:3]
            elif a == "V5": t3v, t3n, t3d = p5[:3]
            elif a == "V4": t3v, t3n, t3d = p4[:3]
            elif a == "V3": t3v, t3n, t3d = calc_v3_dixon_coles(df_w.iloc[:max(25, (i // 20) * 20)], h, aw)[:3]
            else: t3v, t3n, t3d = calc_v2(df_w.iloc[:i], h, aw)[:3]

            tot = max(1.0, t3v + t3n + t3d)
            top_p = max(t3v, t3d) if dnb else max(t3v, t3n, t3d)
            cands = [("H", (1 + t3d / t3v) if dnb else tot / t3v, (c1_o * (cn_o - 1) / cn_o) if dnb else c1_o), ("A", (1 + t3v / t3d) if dnb else tot / t3d, (c2_o * (cn_o - 1) / cn_o) if dnb else c2_o)]
            for side, ct, cr in cands:
                p_side = t3v if side == "H" else t3d
                if p_side == top_p and p_side >= p_min_a and cmin <= cr <= cmax and caps[a] > 1.0:
                    cr_safe = max(1.01, float(cr))
                    mkt_ratio = float(ct) / cr_safe
                    m = min(caps[a], ((caps[a] / 20.0) / (cr_safe - 1.0)) * mkt_ratio)
                    paris[a] += 1; mises[a] += m
                    caps[a] += m * (cr - 1.0) if ftr == side else (0.0 if (dnb and ftr == "D") else -m)
                    break
            hists[a].append(round(caps[a], 2))

    return {a: (round(caps[a], 2), round(((caps[a] - cap_init) / max(1.0, mises[a])) * 100.0, 1), paris[a], hists[a]) for a in algos}

def entrainer_csv(db, df, cap_init, marge_pct, dnb):
    old_cfg = db.setdefault("_v4_meta", {}).get("CUSTOM_CSV", {})
    migrants = db.get("_v4_meta", {}).get("_v9_migrants", [])
    best_genome, _ = run_evolution(df.tail(160).reset_index(drop=True), n_pop=20, n_gen=8, seed_genome=old_cfg.get("darwin_genes"))
    genes_s = [round(float(g), 4) for g in best_genome]
    q_cfg, _, _ = evolve_quant(df, seed_params=old_cfg.get("quant_params"), n_iter=15)
    ax_cfg, _, _ = evolve_apex(df, darwin_genes=genes_s, quant_params=q_cfg, seed_apex=old_cfg.get("apex_params"), n_iter=12)
    meta_t = {"C": 0.5, "alpha": 0.8, "darwin_genes": genes_s, "quant_params": q_cfg, "apex_params": ax_cfg}
    or_cfg, _, _ = evolve_oracle(df, v4c=meta_t, seed_oracle=old_cfg.get("oracle_params"), n_iter=12)
    gn_g, _, _ = evolve_genesis(df, seed_genes=old_cfg.get("genesis_genes"), migrant_pool=migrants, n_pop=24, n_gen=12)
    gn_list = [round(float(x), 4) for x in gn_g]
    tv2_p, _, _ = evolve_tony_v2(df, seed_params=old_cfg.get("tony_v2_params"), n_iter=24)
    res = simuler_duel_rapide(df, cap_init, marge_pct, dnb, ("V4", "V5", "V6", "V7", "V8", "V9", "TONY2"), {**meta_t, "oracle_params": or_cfg, "genesis_genes": gn_list, "tony_v2_params": list(tv2_p), "_v9_migrants": migrants})
    db["_v4_meta"]["CUSTOM_CSV"] = {**meta_t, "oracle_params": or_cfg, "genesis_genes": gn_list, "tony_v2_params": list(tv2_p), "trained": True, "roi_bt": res["V4"][1], "darwin_roi": res["V5"][1], "quant_roi": res["V6"][1], "apex_roi": res["V7"][1], "oracle_roi": res["V8"][1], "genesis_roi": res["V9"][1], "tony_v2_roi": res["TONY2"][1]}
    

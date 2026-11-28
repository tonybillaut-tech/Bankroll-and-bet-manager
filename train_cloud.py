import os, io, time, requests
import pandas as pd
from algo_v4 import calc_v4_meta
from algo_v5 import run_evolution, predict_with_genome, extract_features_row
from quant import predict_v6_quant
from database import load_db, SUPABASE_URL, _sb_headers

FD_TOKEN = os.environ.get("FD_TOKEN", "d2193c7f2b1e47458dbed1b4e8c10732")

LIGUES = {
    "FL1": "F1", "PL": "E0", "ELC": "E1", "PD": "SP1", "SA": "I1",
    "BL1": "D1", "PPL": "P1", "DED": "N1", "BSA": "BSA", "CL": "CL"
}

def fetch_data(fd_code, csv_code):
    if csv_code not in ("CL", "BSA"):
        for s in ("2526", "2425"):
            try:
                url = "".join(["ht", "tps:", "//", "www.football-data.co.uk/mmz4281/", s, "/", csv_code, ".csv"])
                r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
                if r.status_code == 200:
                    df = pd.read_csv(io.StringIO(r.text)).dropna(subset=['HomeTeam', 'AwayTeam', 'FTR', 'B365H', 'B365D', 'B365A'])
                    if len(df) >= 65:
                        return df.reset_index(drop=True), True
            except Exception:
                pass
    url_api = "".join(["ht", "tps:", "//", "api.football-data.org/v4/competitions/", fd_code, "/matches?status=FINISHED"])
    r = requests.get(url_api, headers={"X-Auth-Token": FD_TOKEN}, timeout=25)
    rows = []
    if r.status_code == 200:
        for m in r.json().get("matches", []):
            ft = m.get("score", {}).get("fullTime", {})
            hg, ag = ft.get("home"), ft.get("away")
            if hg is not None and ag is not None:
                rows.append({
                    "HomeTeam": m["homeTeam"].get("shortName") or m["homeTeam"]["name"],
                    "AwayTeam": m["awayTeam"].get("shortName") or m["awayTeam"]["name"],
                    "FTHG": int(hg), "FTAG": int(ag),
                    "FTR": "H" if hg > ag else ("A" if ag > hg else "D")
                })
    return pd.DataFrame(rows), False

def simuler_v4(df, C_val, alpha):
    cap, mise_tot, paris = 100.0, 0.0, 0
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df.columns)
    for i in range(60, len(df)):
        row = df.iloc[i]
        t3v, t3n, t3d, _, _ = calc_v4_meta(df.iloc[:max(60, (i // 30) * 30)], row["HomeTeam"], row["AwayTeam"], C_val=C_val, alpha=alpha)
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        for side, ct, cr in [("H", 1 + t3d / t3v, c1_o * (cn_o - 1) / cn_o), ("A", 1 + t3v / t3d, c2_o * (cn_o - 1) / cn_o)]:
            if cr > ct * 1.10 and 1.90 <= cr <= 3.50 and cap > 1.0:
                mise = min(cap, ((cap * 0.05) * (cr / 2.0)) / (cr - 1.0))
                paris += 1
                mise_tot += mise
                if row["FTR"] == side:
                    cap += mise * (cr - 1.0)
                elif row["FTR"] != "D":
                    cap -= mise
                break
    return paris, round(((cap - 100.0) / max(1.0, mise_tot)) * 100, 1)

def eval_darwin(df, genome, elo_dict):
    cap, mise_tot, paris = 100.0, 0.0, 0
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df.columns)
    for i in range(60, len(df)):
        row = df.iloc[i]
        feat = extract_features_row(df.iloc[max(0, i - 40):i], row["HomeTeam"], row["AwayTeam"], elo_dict)
        t3v, t3n, t3d, _, _ = predict_with_genome(genome, feat)
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        for side, ct, cr in [("H", 1 + t3d / t3v, c1_o * (cn_o - 1) / cn_o), ("A", 1 + t3v / t3d, c2_o * (cn_o - 1) / cn_o)]:
            if cr > ct * 1.10 and 1.90 <= cr <= 3.50 and cap > 1.0:
                mise = min(cap, ((cap * 0.05) * (cr / 2.0)) / (cr - 1.0))
                paris += 1
                mise_tot += mise
                if row["FTR"] == side:
                    cap += mise * (cr - 1.0)
                elif row["FTR"] != "D":
                    cap -= mise
                break
    return paris, round(((cap - 100.0) / max(1.0, mise_tot)) * 100, 1)

def simuler_quant(df, q_cfg):
    cap, mise_tot, paris = 100.0, 0.0, 0
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df.columns)
    for i in range(60, len(df)):
        row = df.iloc[i]
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        q_res = predict_v6_quant(df.iloc[max(0, i - 80):i], row["HomeTeam"], row["AwayTeam"], c1=c1_o, cn=cn_o, c2=c2_o, cloud_params=q_cfg)
        if not q_res:
            continue
        t3v, t3d = max(0.01, q_res["p1"]), max(0.01, q_res["p2"])
        for side, ct, cr in [("H", 1 + t3d / t3v, c1_o * (cn_o - 1) / cn_o), ("A", 1 + t3v / t3d, c2_o * (cn_o - 1) / cn_o)]:
            if cr > ct * 1.08 and 1.75 <= cr <= 3.60 and cap > 1.0:
                mise = min(cap, ((cap * 0.05) * (cr / 2.0)) / (cr - 1.0))
                paris += 1
                mise_tot += mise
                if row["FTR"] == side:
                    cap += mise * (cr - 1.0)
                elif row["FTR"] != "D":
                    cap -= mise
                break
    return paris, round(((cap - 100.0) / max(1.0, mise_tot)) * 100, 1)

if __name__ == "__main__":
    db = load_db()
    if "_v4_meta" not in db or not isinstance(db["_v4_meta"], dict):
        db["_v4_meta"] = {}

    grille = [(0.2, 0.70), (0.5, 0.50), (0.5, 0.80), (1.0, 0.70), (1.0, 0.90), (2.0, 0.85)]
    grille_q = [
        {"decay": 0.008, "w_xg": 0.65, "w_mkt": 0.15},
        {"decay": 0.012, "w_xg": 0.55, "w_mkt": 0.18},
        {"decay": 0.016, "w_xg": 0.70, "w_mkt": 0.12},
        {"decay": 0.010, "w_xg": 0.45, "w_mkt": 0.22},
    ]

    for fd, csv in LIGUES.items():
        df, real = fetch_data(fd, csv)
        if len(df) >= 65:
            old_cfg = db["_v4_meta"].get(fd, {})
            best_score, best_res = -9999.0, None
            for c_try, a_try in grille:
                p_t, roi_t = simuler_v4(df, c_try, a_try)
                score = roi_t if p_t >= 8 else (roi_t - 50.0)
                if score > best_score:
                    best_score = score
                    best_res = (c_try, a_try, p_t, roi_t)

            seed_g = old_cfg.get("darwin_genes")
            best_genome, elo_dict = run_evolution(df.tail(220).reset_index(drop=True), n_pop=60, n_gen=35, seed_genome=seed_g)
            p_v5, roi_v5 = eval_darwin(df, best_genome, elo_dict)

            best_q_score, best_q_res = -9999.0, None
            for q_try in grille_q:
                pq, roiq = simuler_quant(df, q_try)
                sc_q = roiq if pq >= 8 else (roiq - 50.0)
                if sc_q > best_q_score:
                    best_q_score = sc_q
                    best_q_res = (q_try, pq, roiq)

            if best_res:
                bc, ba, bp, broi = best_res
                old_v4_roi = old_cfg.get("roi_bt")
                if old_v4_roi is not None and float(old_v4_roi) > float(broi) and old_cfg.get("trained"):
                    bc = old_cfg.get("C", bc)
                    ba = old_cfg.get("alpha", ba)
                    bp = old_cfg.get("paris_bt", bp)
                    broi = float(old_v4_roi)

                old_v5_roi = old_cfg.get("darwin_roi")
                if old_v5_roi is not None and float(old_v5_roi) > float(roi_v5) and old_cfg.get("darwin_genes"):
                    final_genes = old_cfg.get("darwin_genes")
                    final_v5_roi = float(old_v5_roi)
                    final_v5_p = old_cfg.get("darwin_paris", p_v5)
                    tag = "Champion conserve"
                else:
                    final_genes = [round(float(g), 4) for g in best_genome]
                    final_v5_roi = round(float(roi_v5), 1)
                    final_v5_p = int(p_v5)
                    tag = "Nouveau record"

                bq_cfg, bpq, broiq = best_q_res if best_q_res else ({"decay": 0.012, "w_xg": 0.55, "w_mkt": 0.18}, 0, -999.0)
                old_q_roi = old_cfg.get("quant_roi")
                if old_q_roi is not None and float(old_q_roi) > float(broiq) and old_cfg.get("quant_params"):
                    final_q_cfg = old_cfg.get("quant_params")
                    final_q_roi = float(old_q_roi)
                    final_q_p = old_cfg.get("quant_paris", bpq)
                else:
                    final_q_cfg = bq_cfg
                    final_q_roi = round(float(broiq), 1)
                    final_q_p = int(bpq)

                db["_v4_meta"][fd] = {
                    "C": float(bc),
                    "alpha": round(float(ba), 2),
                    "trained": True,
                    "roi_bt": round(float(broi), 1),
                    "paris_bt": int(bp),
                    "darwin_genes": final_genes,
                    "darwin_roi": final_v5_roi,
                    "darwin_paris": final_v5_p,
                    "quant_params": final_q_cfg,
                    "quant_roi": final_q_roi,
                    "quant_paris": final_q_p
                }
                print(f"{fd}: V4={broi}% | V5={final_v5_roi}% ({tag}) | V6_Quant={final_q_roi}%")
        if not real:
            time.sleep(6.1)

    r = requests.patch(f"{SUPABASE_URL}/rest/v1/smartstake_users?user_id=eq._v4_meta", headers=_sb_headers(), json={"v4_meta": db["_v4_meta"]}, timeout=15)
    print("Sauvegarde Supabase:", r.status_code)
    

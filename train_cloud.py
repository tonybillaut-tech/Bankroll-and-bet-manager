import os, io, time, requests
from datetime import datetime
import pandas as pd
from algo_v4 import calc_v4_meta
from algo_v5 import run_evolution, predict_with_genome, extract_features_row
from quant import evolve_quant
from apex import evolve_apex
from oracle import evolve_oracle
from database import load_db, SUPABASE_URL, _sb_headers

FD_TOKEN = os.environ.get("FD_TOKEN", "d2193c7f2b1e47458dbed1b4e8c10732")

LIGUES = {
    "FL1": "F1", "FL2": "F2", "PL": "E0", "ELC": "E1", "EL1": "E2",
    "PD": "SP1", "SD": "SP2", "SA": "I1", "SB": "I2", "BL1": "D1",
    "BL2": "D2", "PPL": "P1", "DED": "N1", "BJL": "B1", "TSL": "T1",
    "SPL": "SC0", "GSL": "G1", "BSA": "BSA", "CL": "CL"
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
                paris += 1; mise_tot += mise
                cap += mise * (cr - 1.0) if row["FTR"] == side else (0.0 if row["FTR"] == "D" else -mise)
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
                paris += 1; mise_tot += mise
                cap += mise * (cr - 1.0) if row["FTR"] == side else (0.0 if row["FTR"] == "D" else -mise)
                break
    return paris, round(((cap - 100.0) / max(1.0, mise_tot)) * 100, 1)

if __name__ == "__main__":
    t0 = time.time()
    db = load_db()
    if "_v4_meta" not in db or not isinstance(db["_v4_meta"], dict):
        db["_v4_meta"] = {}

    grille = [(0.2, 0.70), (0.5, 0.50), (0.5, 0.80), (1.0, 0.70), (1.0, 0.90), (2.0, 0.85)]
    records = ligues_ok = 0
    v5_list, v6_list, v7_list, v8_list = [], [], [], []
    best_league_txt, best_league_roi = "—", -999.0
    details_ligues = []

    for fd, csv in LIGUES.items():
        df, real = fetch_data(fd, csv)
        if len(df) >= 65:
            ligues_ok += 1
            old_cfg = db["_v4_meta"].get(fd, {})
            best_score, best_res = -9999.0, None
            for c_try, a_try in grille:
                p_t, roi_t = simuler_v4(df, c_try, a_try)
                score = roi_t if p_t >= 8 else (roi_t - 50.0)
                if score > best_score:
                    best_score, best_res = score, (c_try, a_try, p_t, roi_t)

            best_genome, elo_dict = run_evolution(df.tail(220).reset_index(drop=True), n_pop=60, n_gen=35, seed_genome=old_cfg.get("darwin_genes"))
            p_v5, roi_v5 = eval_darwin(df, best_genome, elo_dict)
            bq_cfg, broiq, bpq = evolve_quant(df, seed_params=old_cfg.get("quant_params"), n_iter=75)

            if best_res:
                bc, ba, bp, broi = best_res
                if old_cfg.get("roi_bt") is not None and float(old_cfg["roi_bt"]) > float(broi) and old_cfg.get("trained"):
                    bc, ba, bp, broi = old_cfg.get("C", bc), old_cfg.get("alpha", ba), old_cfg.get("paris_bt", bp), float(old_cfg["roi_bt"])

                if old_cfg.get("darwin_roi") is not None and float(old_cfg["darwin_roi"]) > float(roi_v5) and old_cfg.get("darwin_genes"):
                    final_genes, final_v5_roi, final_v5_p, tag = old_cfg["darwin_genes"], float(old_cfg["darwin_roi"]), old_cfg.get("darwin_paris", p_v5), "Champion conserve"
                else:
                    final_genes, final_v5_roi, final_v5_p, tag = [round(float(g), 4) for g in best_genome], round(float(roi_v5), 1), int(p_v5), "Nouveau record"
                    records += 1

                if old_cfg.get("quant_roi") is not None and float(old_cfg["quant_roi"]) > float(broiq) and old_cfg.get("quant_params"):
                    final_q_cfg, final_q_roi, final_q_p = old_cfg["quant_params"], float(old_cfg["quant_roi"]), old_cfg.get("quant_paris", bpq)
                else:
                    final_q_cfg, final_q_roi, final_q_p = bq_cfg, round(float(broiq), 1), int(bpq)
                    records += 1

                bax_cfg, broiax, bpax = evolve_apex(df, darwin_genes=final_genes, quant_params=final_q_cfg, seed_apex=old_cfg.get("apex_params"), n_iter=65)
                if old_cfg.get("apex_roi") is not None and float(old_cfg["apex_roi"]) > float(broiax) and old_cfg.get("apex_params"):
                    final_ax_cfg, final_ax_roi, final_ax_p = old_cfg["apex_params"], float(old_cfg["apex_roi"]), old_cfg.get("apex_paris", bpax)
                else:
                    final_ax_cfg, final_ax_roi, final_ax_p = bax_cfg, round(float(broiax), 1), int(bpax)
                    records += 1

                meta_tmp = {"C": float(bc), "alpha": round(float(ba), 2), "darwin_genes": final_genes, "quant_params": final_q_cfg, "apex_params": final_ax_cfg}
                bor_cfg, broior, bpor = evolve_oracle(df, v4c=meta_tmp, seed_oracle=old_cfg.get("oracle_params"), n_iter=55)
                if old_cfg.get("oracle_roi") is not None and float(old_cfg["oracle_roi"]) > float(broior) and old_cfg.get("oracle_params"):
                    final_or_cfg, final_or_roi, final_or_p = old_cfg["oracle_params"], float(old_cfg["oracle_roi"]), old_cfg.get("oracle_paris", bpor)
                else:
                    final_or_cfg, final_or_roi, final_or_p = bor_cfg, round(float(broior), 1), int(bpor)
                    records += 1

                v5_list.append(final_v5_roi); v6_list.append(final_q_roi); v7_list.append(final_ax_roi); v8_list.append(final_or_roi)
                top_score, top_name = max([(final_v5_roi, "🦖 V5"), (final_q_roi, "⚛️ V6"), (final_ax_roi, "👑 V7"), (final_or_roi, "🌌 V8")])
                if top_score > best_league_roi:
                    best_league_roi = top_score
                    best_league_txt = f"{fd} ({top_name} {top_score:+.1f}%)"
                if tag == "Nouveau record":
                    details_ligues.append(f"{fd}: 🦖{final_v5_roi:+.1f}% / ⚛️{final_q_roi:+.1f}% / 👑{final_ax_roi:+.1f}% / 🌌{final_or_roi:+.1f}%")

                db["_v4_meta"][fd] = {
                    "C": float(bc), "alpha": round(float(ba), 2), "trained": True,
                    "roi_bt": round(float(broi), 1), "paris_bt": int(bp),
                    "darwin_genes": final_genes, "darwin_roi": final_v5_roi, "darwin_paris": final_v5_p,
                    "quant_params": final_q_cfg, "quant_roi": final_q_roi, "quant_paris": final_q_p,
                    "apex_params": final_ax_cfg, "apex_roi": final_ax_roi, "apex_paris": final_ax_p,
                    "oracle_params": final_or_cfg, "oracle_roi": final_or_roi, "oracle_paris": final_or_p
                }
                print(f"{fd}: V5={final_v5_roi}% | V6={final_q_roi}% | V7={final_ax_roi}% | V8_Oracle={final_or_roi}%")
        if not real:
            time.sleep(6.1)

    logs = db["_v4_meta"].get("_train_logs")
    if not isinstance(logs, list): logs = []
    now_utc = datetime.utcnow()
    logs.insert(0, {
        "date": now_utc.strftime("%d/%m/%Y"), "heure": now_utc.strftime("%H:%M UTC"),
        "duree": f"{round((time.time() - t0) / 60.0, 1)} min", "ligues": f"{ligues_ok}/{len(LIGUES)}",
        "records": int(records),
        

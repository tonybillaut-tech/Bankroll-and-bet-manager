import time, math
from datetime import datetime
from algo_v4 import calc_v4_meta
from algo_v5 import run_evolution, predict_with_genome, extract_features_row
from quant import evolve_quant
from apex import evolve_apex
from oracle import evolve_oracle
from genesis import evolve_genesis
from database import load_db
from cloud_io import LIGUES, fetch_data, push_sb

MIN_BETS_OOS = 12

def _kelly_sim(cap, ct, cr):
    edge = ((cr / ct) - 1.0) * 100.0
    if edge < 5.0 or cap <= 1.0 or cr <= 1.01:
        return 0.0
    p_win = min(0.99, max(0.01, 1.0 / ct))
    kelly_frac = max(0.0, ((p_win * cr) - 1.0) / max(0.05, cr - 1.0))
    kelly_base = min(cap * 0.05, cap * kelly_frac)
    mkt_ratio = min(1.0, float(ct) / max(1.01, float(cr)))
    eff = 0.5 if edge < 8.0 else 1.0
    return kelly_base * mkt_ratio * eff

def _reliable_score(roi, n_bets):
    if n_bets < MIN_BETS_OOS:
        return -999.0 + float(n_bets)
    return float(roi) * max(0.1, 1.0 - (1.0 / math.sqrt(float(n_bets))))

def _is_better(new_roi, new_p, old_roi, old_p, has_old):
    if not has_old or old_roi is None:
        return new_p >= MIN_BETS_OOS
    if new_p < MIN_BETS_OOS:
        return False
    return _reliable_score(new_roi, new_p) > _reliable_score(float(old_roi), int(old_p or MIN_BETS_OOS))

def simuler_v4(df, C_val, alpha, start_idx=60):
    cap, mise_tot, paris = 100.0, 0.0, 0
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df.columns)
    for i in range(max(60, start_idx), len(df)):
        row = df.iloc[i]
        t3v, t3n, t3d, _, _ = calc_v4_meta(df.iloc[:max(60, (i // 30) * 30)], row["HomeTeam"], row["AwayTeam"], C_val=C_val, alpha=alpha)
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        for side, ct, cr in [("H", 1 + t3d / t3v, c1_o * (cn_o - 1) / cn_o), ("A", 1 + t3v / t3d, c2_o * (cn_o - 1) / cn_o)]:
            m = _kelly_sim(cap, ct, cr)
            if m > 0.0:
                paris += 1; mise_tot += m
                cap += m * (cr - 1.0) if row["FTR"] == side else (0.0 if row["FTR"] == "D" else -m)
                break
    return paris, round(((cap - 100.0) / max(1.0, mise_tot)) * 100, 1)

def eval_darwin(df, genome, elo_dict, start_idx=60):
    cap, mise_tot, paris = 100.0, 0.0, 0
    has_odds = {'B365H', 'B365D', 'B365A'}.issubset(df.columns)
    for i in range(max(60, start_idx), len(df)):
        row = df.iloc[i]
        feat = extract_features_row(df.iloc[max(0, i - 40):i], row["HomeTeam"], row["AwayTeam"], elo_dict)
        t3v, t3n, t3d, _, _ = predict_with_genome(genome, feat)
        c1_o, cn_o, c2_o = (float(row["B365H"]), float(row["B365D"]), float(row["B365A"])) if has_odds else (2.25, 3.30, 3.10)
        for side, ct, cr in [("H", 1 + t3d / t3v, c1_o * (cn_o - 1) / cn_o), ("A", 1 + t3v / t3d, c2_o * (cn_o - 1) / cn_o)]:
            m = _kelly_sim(cap, ct, cr)
            if m > 0.0:
                paris += 1; mise_tot += m
                cap += m * (cr - 1.0) if row["FTR"] == side else (0.0 if row["FTR"] == "D" else -m)
                break
    return paris, round(((cap - 100.0) / max(1.0, mise_tot)) * 100, 1)

if __name__ == "__main__":
    t0, db = time.time(), load_db()
    if "_v4_meta" not in db or not isinstance(db["_v4_meta"], dict): db["_v4_meta"] = {}
    if not db["_v4_meta"].get("_oos_reset_done"):
        print("🔄 Remise à zéro unique des anciens records pour équité Out-of-Sample...", flush=True)
        for k_lig, val_lig in db["_v4_meta"].items():
            if isinstance(val_lig, dict) and not k_lig.startswith("_"):
                for rk in ("roi_bt", "paris_bt", "darwin_roi", "darwin_paris", "quant_roi", "quant_paris", "apex_roi", "apex_paris", "oracle_roi", "oracle_paris", "genesis_roi", "genesis_paris"):
                    val_lig.pop(rk, None)
        db["_v4_meta"].pop("_v9_migrants", None)
        db["_v4_meta"]["_oos_reset_done"] = True

    migrant_pool = db["_v4_meta"].get("_v9_migrants") if isinstance(db["_v4_meta"].get("_v9_migrants"), list) else []
    grille = [(0.2, 0.70), (0.5, 0.50), (0.5, 0.80), (1.0, 0.70), (1.0, 0.90), (2.0, 0.85)]
    records = ligues_ok = 0
    v5_l, v6_l, v7_l, v8_l, v9_l, det, v9_champs = [], [], [], [], [], [], []
    top_txt, top_roi = "—", -999.0

    for idx_l, (fd, csv) in enumerate(LIGUES.items(), 1):
        print(f"⏳ [{idx_l}/{len(LIGUES)}] {fd}...", flush=True)
        df, real = fetch_data(fd, csv)
        if len(df) >= 95:
            ligues_ok += 1
            old = db["_v4_meta"].get(fd, {})
            split_idx = max(65, int(len(df) * 0.70))
            df_train = df.iloc[:split_idx].reset_index(drop=True)

            best_sc, best_r = -9999.0, None
            for ct, at in grille:
                pt, rt = simuler_v4(df_train, ct, at, start_idx=45)
                sc = _reliable_score(rt, pt) if pt >= 8 else (rt - 50.0)
                if sc > best_sc: best_sc, best_r = sc, (ct, at)
            bc, ba = best_r
            bp, broi = simuler_v4(df, bc, ba, start_idx=split_idx)

            bg, elo = run_evolution(df_train, n_pop=45, n_gen=25, seed_genome=old.get("darwin_genes"))
            pv5, rv5 = eval_darwin(df, bg, elo, start_idx=split_idx)

            bqc, _, _ = evolve_quant(df_train, seed_params=old.get("quant_params"), n_iter=55)
            _, rqc, pqc = evolve_quant(df.iloc[max(0, split_idx - 60):].reset_index(drop=True), seed_params=bqc, n_iter=1)

            if not _is_better(broi, bp, old.get("roi_bt"), old.get("paris_bt"), old.get("trained")):
                bc, ba, bp, broi = old.get("C", bc), old.get("alpha", ba), old.get("paris_bt", bp), float(old.get("roi_bt", broi))
            if not _is_better(rv5, pv5, old.get("darwin_roi"), old.get("darwin_paris"), bool(old.get("darwin_genes"))):
                fg, fv5, fp5, tag = old["darwin_genes"], float(old.get("darwin_roi", rv5)), old.get("darwin_paris", pv5), "Keep"
            else:
                fg, fv5, fp5, tag = [round(float(g), 4) for g in bg], round(float(rv5), 1), int(pv5), "New"; records += 1
            if not _is_better(rqc, pqc, old.get("quant_roi"), old.get("quant_paris"), bool(old.get("quant_params"))):
                fq, fqr, fqp = old["quant_params"], float(old.get("quant_roi", rqc)), old.get("quant_paris", pqc)
            else:
                fq, fqr, fqp = bqc, round(float(rqc), 1), int(pqc); records += 1

            bax, _, _ = evolve_apex(df_train, darwin_genes=fg, quant_params=fq, seed_apex=old.get("apex_params"), n_iter=45)
            _, rax, pax = evolve_apex(df.iloc[max(0, split_idx - 60):].reset_index(drop=True), darwin_genes=fg, quant_params=fq, seed_apex=bax, n_iter=1)
            if not _is_better(rax, pax, old.get("apex_roi"), old.get("apex_paris"), bool(old.get("apex_params"))):
                fax, faxr, faxp = old["apex_params"], float(old.get("apex_roi", rax)), old.get("apex_paris", pax)
            else:
                fax, faxr, faxp = bax, round(float(rax), 1), int(pax); records += 1

            mt = {"C": float(bc), "alpha": round(float(ba), 2), "darwin_genes": fg, "quant_params": fq, "apex_params": fax}
            bor, _, _ = evolve_oracle(df_train, v4c=mt, seed_oracle=old.get("oracle_params"), n_iter=40)
            _, ror, por = evolve_oracle(df.iloc[max(0, split_idx - 60):].reset_index(drop=True), v4c=mt, seed_oracle=bor, n_iter=1)
            if not _is_better(ror, por, old.get("oracle_roi"), old.get("oracle_paris"), bool(old.get("oracle_params"))):
                for_, forr, forp = old["oracle_params"], float(old.get("oracle_roi", ror)), old.get("oracle_paris", por)
            else:
                for_, forr, forp = bor, round(float(ror), 1), int(por); records += 1

            bgn, _, _ = evolve_genesis(df_train, seed_genes=old.get("genesis_genes"), migrant_pool=migrant_pool, n_pop=45, n_gen=24)
            _, rgn, pgn = evolve_genesis(df.iloc[max(0, split_idx - 60):].reset_index(drop=True), seed_genes=bgn, migrant_pool=migrant_pool, n_pop=8, n_gen=1)
            if not _is_better(rgn, pgn, old.get("genesis_roi"), old.get("genesis_paris"), bool(old.get("genesis_genes"))):
                fgn, fgnr, fgnp = old["genesis_genes"], float(old.get("genesis_roi", rgn)), old.get("genesis_paris", pgn)
            else:
                fgn, fgnr, fgnp = [round(float(x), 4) for x in bgn], round(float(rgn), 1), int(pgn); records += 1
            if fgnp >= MIN_BETS_OOS: v9_champs.append((_reliable_score(fgnr, fgnp), fgn))

            v5_l.append(fv5); v6_l.append(fqr); v7_l.append(faxr); v8_l.append(forr); v9_l.append(fgnr)
            ts, tn = max([(fv5, "🦖 V5"), (fqr, "⚛️ V6"), (faxr, "👑 V7"), (forr, "🌌 V8"), (fgnr, "🧬 V9")])
            if ts > top_roi: top_roi, top_txt = ts, f"{fd} ({tn} {ts:+.1f}% OOS)"
            if tag == "New": det.append(f"{fd}: 🦖{fv5:+.1f}% / ⚛️{fqr:+.1f}% / 👑{faxr:+.1f}% / 🌌{forr:+.1f}% / 🧬{fgnr:+.1f}%")
            db["_v4_meta"][fd] = {"C": float(bc), "alpha": round(float(ba), 2), "trained": True, "roi_bt": round(float(broi), 1), "paris_bt": int(bp), "darwin_genes": fg, "darwin_roi": fv5, "darwin_paris": fp5, "quant_params": fq, "quant_roi": fqr, "quant_paris": fqp, "apex_params": fax, "apex_roi": faxr, "apex_paris": faxp, "oracle_params": for_, "oracle_roi": forr, "oracle_paris": forp, "genesis_genes": fgn, "genesis_roi": fgnr, "genesis_paris": fgnp}
            print(f"✅ [{idx_l}/{len(LIGUES)}] {fd} (OOS): V5={fv5}%({fp5}) | V6={fqr}%({fqp}) | V7={faxr}%({faxp}) | V8={forr}%({forp}) | V9={fgnr}%({fgnp})", flush=True)
            if idx_l % 4 == 0: push_sb(db["_v4_meta"])
        else: print(f"⚠️ [{idx_l}/{len(LIGUES)}] {fd}: {len(df)} matchs (< 95)", flush=True)
        if not real: time.sleep(6.1)

    v9_champs.sort(key=lambda x: x[0], reverse=True)
    if v9_champs: db["_v4_meta"]["_v9_migrants"] = [g for _, g in v9_champs[:6]]
    fm = (load_db() or {}).get("_v4_meta", {})
    if isinstance(fm, dict) and "_last_tournoi" in fm: db["_v4_meta"]["_last_tournoi"] = fm["_last_tournoi"]

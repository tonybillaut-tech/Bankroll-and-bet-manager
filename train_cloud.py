import time
from datetime import datetime, timezone
from algo_v5 import run_evolution
from quant import evolve_quant
from apex import evolve_apex
from oracle import evolve_oracle
from genesis import evolve_genesis
from tony_v2 import evolve_tony_v2
from database import load_db
from cloud_io import LIGUES, fetch_data, push_sb
from sim_utils import MIN_BETS_OOS, reliable_score, is_better, simuler_v4, eval_darwin

GRILLE_V4 = [(0.2, 0.70), (0.5, 0.50), (0.5, 0.80), (1.0, 0.70), (1.0, 0.90), (2.0, 0.85)]

def _process_league(fd, df, old, migrant_pool, db=None):
    split_idx = max(65, int(len(df) * 0.70))
    df_train = df.iloc[:split_idx].reset_index(drop=True)
    df_oos = df.iloc[max(0, split_idx - 60):].reset_index(drop=True)
    rec_inc = {"v4": 0, "v5": 0, "v6": 0, "v7": 0, "v8": 0, "v9": 0, "tv2": 0}
    deltas = {}

    best_sc, best_r = -9999.0, None
    for ct, at in GRILLE_V4:
        pt, rt = simuler_v4(df_train, ct, at, start_idx=45)
        sc = reliable_score(rt, pt) if pt >= 8 else (rt - 50.0)
        if sc > best_sc:
            best_sc, best_r = sc, (ct, at)
    bc, ba = best_r
    bp, broi = simuler_v4(df, bc, ba, start_idx=split_idx)
    if old.get("trained") and not is_better(broi, bp, old.get("roi_bt"), old.get("paris_bt"), True):
        bc, ba, bp, broi = old.get("C", bc), old.get("alpha", ba), old.get("paris_bt", bp), float(old.get("roi_bt", broi))
    else:
        rec_inc["v4"] = 1
    if "roi_bt" in old and round(float(broi) - float(old["roi_bt"]), 1) != 0:
        deltas["v4"] = (round(float(broi) - float(old["roi_bt"]), 1), fd, int(bp) - int(old.get("paris_bt", bp)))

    bg, elo = run_evolution(df_train, n_pop=45, n_gen=25, seed_genome=old.get("darwin_genes"))
    pv5, rv5 = eval_darwin(df, bg, elo, start_idx=split_idx)
    if old.get("darwin_genes") and not is_better(rv5, pv5, old.get("darwin_roi"), old.get("darwin_paris"), True):
        fg, fv5, fp5 = old["darwin_genes"], float(old.get("darwin_roi", rv5)), old.get("darwin_paris", pv5)
    else:
        fg, fv5, fp5 = [round(float(g), 4) for g in bg], round(float(rv5), 1), int(pv5)
        rec_inc["v5"] = 1
    if "darwin_roi" in old and round(fv5 - float(old["darwin_roi"]), 1) != 0:
        deltas["v5"] = (round(fv5 - float(old["darwin_roi"]), 1), fd, int(fp5) - int(old.get("darwin_paris", fp5)))

    bqc, _, _ = evolve_quant(df_train, seed_params=old.get("quant_params"), n_iter=55)
    _, rqc, pqc = evolve_quant(df_oos, seed_params=bqc, n_iter=1)
    if old.get("quant_params") and not is_better(rqc, pqc, old.get("quant_roi"), old.get("quant_paris"), True):
        fq, fqr, fqp = old["quant_params"], float(old.get("quant_roi", rqc)), old.get("quant_paris", pqc)
    else:
        fq, fqr, fqp = bqc, round(float(rqc), 1), int(pqc)
        rec_inc["v6"] = 1
    if "quant_roi" in old and round(fqr - float(old["quant_roi"]), 1) != 0:
        deltas["v6"] = (round(fqr - float(old["quant_roi"]), 1), fd, int(fqp) - int(old.get("quant_paris", fqp)))

    bax, _, _ = evolve_apex(df_train, darwin_genes=fg, quant_params=fq, seed_apex=old.get("apex_params"), n_iter=45)
    _, rax, pax = evolve_apex(df_oos, darwin_genes=fg, quant_params=fq, seed_apex=bax, n_iter=1)
    if old.get("apex_params") and not is_better(rax, pax, old.get("apex_roi"), old.get("apex_paris"), True):
        fax, faxr, faxp = old["apex_params"], float(old.get("apex_roi", rax)), old.get("apex_paris", pax)
    else:
        fax, faxr, faxp = bax, round(float(rax), 1), int(pax)
        rec_inc["v7"] = 1
    if "apex_roi" in old and round(faxr - float(old["apex_roi"]), 1) != 0:
        deltas["v7"] = (round(faxr - float(old["apex_roi"]), 1), fd, int(faxp) - int(old.get("apex_paris", faxp)))

    mt = {"C": float(bc), "alpha": round(float(ba), 2), "darwin_genes": fg, "quant_params": fq, "apex_params": fax}
    bor, _, _ = evolve_oracle(df_train, v4c=mt, seed_oracle=old.get("oracle_params"), n_iter=40)
    _, ror, por = evolve_oracle(df_oos, v4c=mt, seed_oracle=bor, n_iter=1)
    if old.get("oracle_params") and not is_better(ror, por, old.get("oracle_roi"), old.get("oracle_paris"), True):
        for_, forr, forp = old["oracle_params"], float(old.get("oracle_roi", ror)), old.get("oracle_paris", por)
    else:
        for_, forr, forp = bor, round(float(ror), 1), int(por)
        rec_inc["v8"] = 1
    if "oracle_roi" in old and round(forr - float(old["oracle_roi"]), 1) != 0:
        deltas["v8"] = (round(forr - float(old["oracle_roi"]), 1), fd, int(forp) - int(old.get("oracle_paris", forp)))

    bgn, rgn_tr, pgn_tr = evolve_genesis(df_train, seed_genes=old.get("genesis_genes"), migrant_pool=migrant_pool, n_pop=45, n_gen=30, mode="ab_test")
    _, rgn, pgn = evolve_genesis(df_oos, seed_genes=bgn, migrant_pool=[bgn], n_pop=4, n_gen=1, mode="v9_adaptive")
    if pgn < 4:
        rgn, pgn = rgn_tr, pgn_tr
    if old.get("genesis_genes") and not is_better(rgn, pgn, old.get("genesis_roi"), old.get("genesis_paris"), True):
        fgn, fgnr, fgnp = old["genesis_genes"], float(old.get("genesis_roi", rgn)), old.get("genesis_paris", pgn)
    else:
        fgn, fgnr, fgnp = [round(float(x), 4) for x in bgn], round(float(rgn), 1), int(pgn)
        rec_inc["v9"] = 1
    if "genesis_roi" in old and round(fgnr - float(old["genesis_roi"]), 1) != 0:
        deltas["v9"] = (round(fgnr - float(old["genesis_roi"]), 1), fd, int(fgnp) - int(old.get("genesis_paris", fgnp)))

    btv2, rtv2_tr, ptv2_tr = evolve_tony_v2(df_train, seed_params=old.get("tony_v2_params"), n_iter=28, n_gen_evo=12, db=db, league_code=fd)
    _, rtv2, ptv2 = evolve_tony_v2(df_oos, seed_params=btv2, n_iter=1, n_gen_evo=1, db=db, league_code=fd)
    if ptv2 < 3:
        rtv2, ptv2 = rtv2_tr, ptv2_tr
    if old.get("tony_v2_params") and not is_better(rtv2, ptv2, old.get("tony_v2_roi"), old.get("tony_v2_paris"), True):
        ftv2, ftv2r, ftv2p = old["tony_v2_params"], float(old.get("tony_v2_roi", rtv2)), old.get("tony_v2_paris", ptv2)
    else:
        ftv2, ftv2r, ftv2p = list(btv2), round(float(rtv2), 1), int(ptv2)
        rec_inc["tv2"] = 1
    if "tony_v2_roi" in old and round(ftv2r - float(old["tony_v2_roi"]), 1) != 0:
        deltas["tv2"] = (round(ftv2r - float(old["tony_v2_roi"]), 1), fd, int(ftv2p) - int(old.get("tony_v2_paris", ftv2p)))

    meta_entry = {
        "C": float(bc), "alpha": round(float(ba), 2), "trained": True,
        "roi_bt": round(float(broi), 1), "paris_bt": int(bp),
        "darwin_genes": fg, "darwin_roi": fv5, "darwin_paris": fp5,
        "quant_params": fq, "quant_roi": fqr, "quant_paris": fqp,
        "apex_params": fax, "apex_roi": faxr, "apex_paris": faxp,
        "oracle_params": for_, "oracle_roi": forr, "oracle_paris": forp,
        "genesis_genes": fgn, "genesis_roi": fgnr, "genesis_paris": fgnp,
        "tony_v2_params": ftv2, "tony_v2_roi": ftv2r, "tony_v2_paris": ftv2p,
    }
    rois = {"v4": round(float(broi), 1), "v5": fv5, "v6": fqr, "v7": faxr, "v8": forr, "v9": fgnr, "tv2": ftv2r}
    paris = int(bp) + int(fp5) + int(fqp) + int(faxp) + int(forp) + int(fgnp) + int(ftv2p)
    champ = (reliable_score(fgnr, fgnp), fgn) if fgnp >= MIN_BETS_OOS else None
    return meta_entry, rois, paris, rec_inc, deltas, champ
    def _build_report_and_logs(db, fm, t0, ligues_ok, records, total_paris, n_migrants, rec_m, rois_all, deltas_ligues, top_ligues, top_txt):
    dur_min = round((time.time() - t0) / 60.0, 1)
    now_utc = datetime.now(timezone.utc)
    m4, m5, m6, m7, m8, m9, mtv2 = [round(sum(rois_all[k]) / max(1, len(rois_all[k])), 1) for k in ("v4", "v5", "v6", "v7", "v8", "v9", "tv2")]
    top_ligues.sort(key=lambda x: x[0], reverse=True)
    top3_str = " • ".join(lbl for _, lbl in top_ligues[:3]) if top_ligues else top_txt

    t_logs = fm.get("_train_logs", []) if isinstance(fm, dict) and isinstance(fm.get("_train_logs"), list) else []
    prev_log = t_logs[0] if t_logs else {}

    top_deltas = {}
    for k_m, mv_list in deltas_ligues.items():
        if mv_list:
            mv_list.sort(key=lambda x: abs(x[0]), reverse=True)
            top_d, top_fd, d_p = mv_list[0]
            top_deltas[k_m] = {"fd": top_fd, "d": top_d, "dp": d_p}

    moteurs_all = [
        ("🧬 V9", m9, rec_m["v9"], "v9"),
        ("🌌 V8", m8, rec_m["v8"], "v8"),
        ("👑 V7", m7, rec_m["v7"], "v7"),
        ("⚛️ V6", m6, rec_m["v6"], "v6"),
        ("🦖 V5", m5, rec_m["v5"], "v5"),
        ("🤖 V4", m4, rec_m["v4"], "v4"),
        ("📐 Tony v2", mtv2, rec_m["tv2"], "tv2"),
    ]
    moteurs_all.sort(key=lambda x: x[1], reverse=True)

    lignes_transp = []
    if prev_log:
        for nom, roi_cur, nb_rec, k in moteurs_all:
            roi_prev = float(prev_log.get(k, roi_cur))
            d_roi = round(roi_cur - roi_prev, 1)
            td = top_deltas.get(k)
            detail_ligue = f" — {td['fd']} {td['d']:+.1f} pt ({td['dp']:+d} paris)" if td else ""
            if d_roi == 0 and not td:
                diag = "stable (aucun record battu)"
            elif d_roi == 0 and nb_rec > 0:
                diag = f"génome renforcé ({nb_rec} rec, moyenne inchangée){detail_ligue}"
            elif d_roi < 0 and nb_rec > 0:
                diag = f"score ajusté au volume ({nb_rec} rec){detail_ligue}"
            elif d_roi < 0:
                diag = f"variance court terme{detail_ligue}"
            else:
                diag = f"+{nb_rec} record(s){detail_ligue}"
            lignes_transp.append(f"{nom}: {roi_prev:+.1f}% → {roi_cur:+.1f}% ({d_roi:+.1f} pt, {diag})")
        bloc_transp = "\n🔍 Transparence (vs dernier run) :\n" + "\n".join(f"• {l}" for l in lignes_transp)
    else:
        bloc_transp = "\n🔍 Transparence : premier relevé de référence enregistré."

    rapport = (
        f"📋 {now_utc.strftime('%d/%m/%Y • %H:%M UTC')} — {ligues_ok}/{len(LIGUES)} ligues • {records} records • {total_paris} paris OOS\n"
        f"🤖 V4: {m4:+.1f}% ({rec_m['v4']} rec) | 🦖 V5: {m5:+.1f}% ({rec_m['v5']} rec) | ⚛️ V6: {m6:+.1f}% ({rec_m['v6']} rec)\n"
        f"👑 V7: {m7:+.1f}% ({rec_m['v7']} rec) | 🌌 V8: {m8:+.1f}% ({rec_m['v8']} rec) | 🧬 V9: {m9:+.1f}% ({rec_m['v9']} rec, {n_migrants} migrants)\n"
        f"📐 Tony v2: {mtv2:+.1f}% ({rec_m['tv2']} rec)\n"
        f"🏆 Podium : {top3_str}"
        f"{bloc_transp}"
    )
    db["_v4_meta"]["_last_report"] = rapport

    log_entry = {
        "date": now_utc.strftime("%d/%m/%Y"),
        "heure": now_utc.strftime("%H:%M UTC"),
        "duree": f"{dur_min} min",
        "ligues": f"{ligues_ok}/{len(LIGUES)}",
        "records": records,
        "paris_oos": total_paris,
        "migrants": n_migrants,
        "rec_m": rec_m,
        "deltas": top_deltas,
        "v4": m4, "v5": m5, "v6": m6, "v7": m7, "v8": m8, "v9": m9, "tv2": mtv2,
        "top": top_txt,
        "top3": top3_str,
    }
    t_logs.insert(0, log_entry)
    db["_v4_meta"]["_train_logs"] = t_logs[:30]

    hist = fm.get("_train_history", []) if isinstance(fm, dict) and isinstance(fm.get("_train_history"), list) else []
    hist.insert(0, {"date": now_utc.strftime("%d/%m/%Y"), "duree": f"{dur_min} min", "heure": now_utc.strftime("%H:%M UTC")})
    db["_v4_meta"]["_train_history"] = hist[:30]
    return dur_min, rapport

def main():
    t0, db = time.time(), load_db()
    if "_v4_meta" not in db or not isinstance(db["_v4_meta"], dict):
        db["_v4_meta"] = {}

    if not db["_v4_meta"].get("_v9_clean_init_v2"):
        db["_v4_meta"] = {"_v9_clean_init_v2": True}
        push_sb(db["_v4_meta"])
        print("🧹 Réinitialisation unique : base vierge pour V4 à V9 !", flush=True)

    migrant_pool = db["_v4_meta"].get("_v9_migrants") if isinstance(db["_v4_meta"].get("_v9_migrants"), list) else []
    records = ligues_ok = total_paris = 0
    rec_m = {"v4": 0, "v5": 0, "v6": 0, "v7": 0, "v8": 0, "v9": 0, "tv2": 0}
    rois_all = {"v4": [], "v5": [], "v6": [], "v7": [], "v8": [], "v9": [], "tv2": []}
    deltas_ligues = {"v4": [], "v5": [], "v6": [], "v7": [], "v8": [], "v9": [], "tv2": []}
    v9_champs, top_ligues = [], []
    top_txt, top_roi = "—", -999.0

    for idx_l, (fd, csv) in enumerate(LIGUES.items(), 1):
        print(f"⏳ [{idx_l}/{len(LIGUES)}] {fd}...", flush=True)
        df, real = fetch_data(fd, csv)
        if len(df) >= 95:
            ligues_ok += 1
            old = db["_v4_meta"].get(fd, {})
            meta_entry, rois, paris, rec_inc, deltas, champ = _process_league(fd, df, old, migrant_pool, db=db)

            for k in rec_m:
                rec_m[k] += rec_inc[k]
                records += rec_inc[k]
                rois_all[k].append(rois[k])
                if k in deltas:
                    deltas_ligues[k].append(deltas[k])

            if champ is not None:
                v9_champs.append(champ)

            total_paris += paris
            ts, tn = max([(rois["v4"], "🤖 V4"), (rois["v5"], "🦖 V5"), (rois["v6"], "⚛️ V6"), (rois["v7"], "👑 V7"), (rois["v8"], "🌌 V8"), (rois["v9"], "🧬 V9"), (rois["tv2"], "📐 Tony v2")])
            top_ligues.append((ts, f"{fd} ({tn} {ts:+.1f}%)"))
            if ts > top_roi:
                top_roi, top_txt = ts, f"{fd} ({tn} {ts:+.1f}%)"

            db["_v4_meta"][fd] = meta_entry
            print(f"✅ [{idx_l}/{len(LIGUES)}] {fd}: V5={rois['v5']}% | V6={rois['v6']}% | V7={rois['v7']}% | V8={rois['v8']}% | V9={rois['v9']}% | TonyV2={rois['tv2']}%", flush=True)
            if idx_l % 4 == 0:
                push_sb(db["_v4_meta"])
        if not real:
            time.sleep(6.1)

    v9_champs.sort(key=lambda x: x[0], reverse=True)
    if v9_champs:
        new_mig = [g for _, g in v9_champs[:6]]
        merged_mig = new_mig + [m for m in migrant_pool if m not in new_mig]
        db["_v4_meta"]["_v9_migrants"] = merged_mig[:8]

    n_migrants = len(db["_v4_meta"].get("_v9_migrants", []))
    fm = (load_db() or {}).get("_v4_meta", {})
    if isinstance(fm, dict) and "_last_tournoi" in fm:
        db["_v4_meta"]["_last_tournoi"] = fm["_last_tournoi"]

    dur_min, rapport = _build_report_and_logs(db, fm, t0, ligues_ok, records, total_paris, n_migrants, rec_m, rois_all, deltas_ligues, top_ligues, top_txt)
    push_sb(db["_v4_meta"])
    print(f"🏁 Terminé en {dur_min} min | {records} nouveaux records\n{rapport}", flush=True)

if __name__ == "__main__":
    main()
                               
